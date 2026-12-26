import logging
import time
import requests
from src.ai.base_provider import AIProvider, AIProviderError, AIResponse
from src.ai.mock_provider import detect_intent_and_category

logger = logging.getLogger(__name__)

IBM_IAM_TOKEN_URL = "https://iam.cloud.ibm.com/identity/token"


class WatsonxAIProvider(AIProvider):
    """IBM watsonx.ai Text Generation REST API provider (IBM Granite models).

    Official API specification:
      - IAM token exchange:
          POST https://iam.cloud.ibm.com/identity/token
          Content-Type: application/x-www-form-urlencoded
          Body: grant_type=urn:ibm:params:oauth:grant-type:apikey&apikey=<API_KEY>
      - Text generation:
          POST {url}/ml/v1/text/generation?version={version}
          Authorization: Bearer <IAM_ACCESS_TOKEN>
    """

    provider_name = "watsonx_ai"
    provider_label = "IBM watsonx.ai Granite (Live)"
    is_mock = False

    def __init__(
        self,
        api_key: str,
        service_url: str,
        project_id: str,
        model_id: str = "ibm/granite-3-3-8b-instruct",
        api_version: str = "2025-02-11",
        max_new_tokens: int = 450,
        min_new_tokens: int = 10,
        temperature: float = 0.2,
        top_p: float = 0.9,
        repetition_penalty: float = 1.05,
        timeout_seconds: int = 30,
    ):
        self.api_key = (api_key or "").strip()
        self.service_url = (service_url or "").strip().rstrip("/")
        self.project_id = (project_id or "").strip()
        self.model_id = (model_id or "ibm/granite-3-3-8b-instruct").strip()
        self.api_version = (api_version or "2025-02-11").strip()
        self.max_new_tokens = max_new_tokens
        self.min_new_tokens = min_new_tokens
        self.temperature = temperature
        self.top_p = top_p
        self.repetition_penalty = repetition_penalty
        self.timeout_seconds = timeout_seconds
        self._cached_token: str | None = None
        self._token_expires_at: float = 0.0
        self.provider_label = f"IBM watsonx.ai ({self.model_id})"

    def is_configured(self) -> bool:
        return bool(self.api_key and self.service_url and self.project_id and self.model_id)

    def _get_iam_token(self, force_refresh: bool = False) -> str:
        now = time.time()
        if not force_refresh and self._cached_token and now < self._token_expires_at:
            return self._cached_token

        try:
            resp = requests.post(
                IBM_IAM_TOKEN_URL,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data={
                    "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
                    "apikey": self.api_key,
                },
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            token_data = resp.json()
            access_token = token_data.get("access_token")
            expires_in = int(token_data.get("expires_in", 3600))
            if not access_token:
                raise AIProviderError("IBM IAM response did not include access_token.")
            # Refresh 60 seconds early to avoid boundary expiration errors
            self._cached_token = access_token
            self._token_expires_at = now + max(60, expires_in - 60)
            return access_token
        except requests.RequestException as exc:
            logger.error("IBM IAM token exchange failed: %s", exc)
            raise AIProviderError(f"Failed to obtain IBM IAM access token: {exc}") from exc

    def _build_prompt(
        self,
        message: str,
        retrieved_chunks: list[dict],
        conversation_history: list[dict] | None = None,
    ) -> str:
        context_blocks = []
        for idx, chunk in enumerate(retrieved_chunks[:4], start=1):
            filename = chunk.get("filename", "HR Document")
            snippet = chunk.get("content", "").strip()
            context_blocks.append(f"[Source {idx}: {filename}]\n{snippet}")
        context_text = "\n\n".join(context_blocks) if context_blocks else "No matching HR policy documents were found."

        history_lines = []
        if conversation_history:
            for item in conversation_history[-4:]:
                role = "Employee" if item.get("sender") == "user" else "Assistant"
                history_lines.append(f"{role}: {item.get('message', '').strip()[:300]}")
        history_text = "\n".join(history_lines)

        prompt_parts = [
            "You are a professional enterprise HR Support Assistant.",
            "Answer the employee's question clearly and concisely using ONLY the HR Knowledge Base excerpts below.",
            "Do NOT invent company policies, numbers, dates, or entitlements that are not explicitly stated in the excerpts.",
            "If the excerpts do not contain the answer, respond honestly that the policy is not found in the uploaded documents and suggest creating an HR support ticket.",
            "",
            "HR Knowledge Base Excerpts:",
            context_text,
        ]
        if history_text:
            prompt_parts.extend(["", "Recent Conversation Context:", history_text])
        prompt_parts.extend(["", f"Employee Question: {message}", "Assistant Answer:"])
        return "\n".join(prompt_parts)

    def _invoke_generation(self, token: str, prompt: str) -> requests.Response:
        endpoint = f"{self.service_url}/ml/v1/text/generation?version={self.api_version}"
        payload = {
            "model_id": self.model_id,
            "project_id": self.project_id,
            "input": prompt,
            "parameters": {
                "decoding_method": "greedy" if self.temperature == 0 else "sample",
                "max_new_tokens": self.max_new_tokens,
                "min_new_tokens": self.min_new_tokens,
                "temperature": self.temperature,
                "top_p": self.top_p,
                "repetition_penalty": self.repetition_penalty,
            },
        }
        return requests.post(
            endpoint,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json=payload,
            timeout=self.timeout_seconds,
        )

    def generate_response(
        self,
        message: str,
        retrieved_chunks: list[dict],
        conversation_history: list[dict] | None = None,
        session_id: str | None = None,
    ) -> AIResponse:
        if not self.is_configured():
            raise AIProviderError(
                "IBM watsonx.ai credentials are incomplete. "
                "Set WATSONX_AI_API_KEY, WATSONX_AI_URL, WATSONX_AI_PROJECT_ID, and WATSONX_AI_MODEL_ID."
            )

        intent, suggested_category = detect_intent_and_category(message)
        prompt = self._build_prompt(message, retrieved_chunks, conversation_history)

        try:
            token = self._get_iam_token(force_refresh=False)
            resp = self._invoke_generation(token, prompt)
            # Retry once if token expired unexpectedly on IBM's side
            if resp.status_code == 401:
                logger.info("IBM IAM token rejected with 401; refreshing and retrying.")
                token = self._get_iam_token(force_refresh=True)
                resp = self._invoke_generation(token, prompt)
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as exc:
            logger.error("watsonx.ai text generation failed: %s", exc)
            raise AIProviderError(f"watsonx.ai API error: {exc}") from exc

        results = data.get("results", [])
        generated_text = (results[0].get("generated_text", "") if results else "").strip()
        if not generated_text:
            raise AIProviderError("watsonx.ai returned an empty response.")

        sources = []
        seen_docs = set()
        for chunk in retrieved_chunks[:3]:
            if float(chunk.get("score", 0.0)) >= 0.14 and chunk["document_id"] not in seen_docs:
                seen_docs.add(chunk["document_id"])
                sources.append(
                    {
                        "document_id": chunk["document_id"],
                        "filename": chunk["filename"],
                        "category": chunk.get("category", "General"),
                        "is_demo": bool(chunk.get("is_demo", False)),
                        "score": round(float(chunk["score"]), 3),
                        "excerpt": chunk["content"][:220].strip(),
                    }
                )

        top_score = float(retrieved_chunks[0]["score"]) if retrieved_chunks else 0.0
        lowered_ans = generated_text.lower()
        needs_escalation = (
            not sources
            or "support ticket" in lowered_ans
            or "not found in the uploaded" in lowered_ans
            or "couldn't find" in lowered_ans
        )

        return AIResponse(
            answer=generated_text,
            intent=intent,
            confidence=min(0.98, round(max(0.55 if sources else 0.2, top_score * 1.25), 3)),
            sources=sources,
            needs_escalation=needs_escalation,
            suggested_category=suggested_category,
            provider_name=self.provider_name,
            provider_label=self.provider_label,
            is_mock=False,
            metadata={"model_id": self.model_id, "api_version": self.api_version},
        )
