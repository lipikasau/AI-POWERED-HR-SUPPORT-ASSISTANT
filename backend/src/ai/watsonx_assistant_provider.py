import logging
import requests
from src.ai.base_provider import AIProvider, AIProviderError, AIResponse
from src.ai.mock_provider import detect_intent_and_category

logger = logging.getLogger(__name__)


class WatsonxAssistantProvider(AIProvider):
    """IBM watsonx Assistant v2 REST API provider.

    Official API specification:
      - Create session:
          POST {url}/v2/assistants/{assistant_id}/sessions?version={version}
      - Send message:
          POST {url}/v2/assistants/{assistant_id}/sessions/{session_id}/message?version={version}
      - Delete session:
          DELETE {url}/v2/assistants/{assistant_id}/sessions/{session_id}?version={version}
      - Authentication: HTTP Basic auth with username "apikey" and password WATSONX_ASSISTANT_API_KEY
    """

    provider_name = "watsonx_assistant"
    provider_label = "IBM watsonx Assistant (Live)"
    is_mock = False

    def __init__(
        self,
        api_key: str,
        service_url: str,
        assistant_id: str,
        api_version: str = "2024-08-25",
        timeout_seconds: int = 20,
    ):
        self.api_key = (api_key or "").strip()
        self.service_url = (service_url or "").strip().rstrip("/")
        self.assistant_id = (assistant_id or "").strip()
        self.api_version = (api_version or "2024-08-25").strip()
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.api_key and self.service_url and self.assistant_id)

    def _auth(self) -> tuple[str, str]:
        return ("apikey", self.api_key)

    def create_session(self) -> str:
        endpoint = (
            f"{self.service_url}/v2/assistants/{self.assistant_id}/sessions"
            f"?version={self.api_version}"
        )
        try:
            resp = requests.post(
                endpoint,
                auth=self._auth(),
                headers={"Content-Type": "application/json"},
                timeout=self.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()
            session_id = data.get("session_id")
            if not session_id:
                raise AIProviderError("watsonx Assistant did not return a session_id.")
            return session_id
        except requests.RequestException as exc:
            logger.error("watsonx Assistant session creation failed: %s", exc)
            raise AIProviderError(f"Failed to create watsonx Assistant session: {exc}") from exc

    def close_session(self, session_id: str | None) -> None:
        if not session_id or not self.is_configured():
            return
        endpoint = (
            f"{self.service_url}/v2/assistants/{self.assistant_id}/sessions/{session_id}"
            f"?version={self.api_version}"
        )
        try:
            requests.delete(endpoint, auth=self._auth(), timeout=10)
        except requests.RequestException as exc:
            logger.warning("Failed to delete watsonx Assistant session %s: %s", session_id, exc)

    def _send_message(self, session_id: str, text: str) -> dict:
        endpoint = (
            f"{self.service_url}/v2/assistants/{self.assistant_id}/sessions/{session_id}/message"
            f"?version={self.api_version}"
        )
        payload = {
            "input": {
                "message_type": "text",
                "text": text,
                "options": {
                    "return_context": False,
                },
            }
        }
        return requests.post(
            endpoint,
            auth=self._auth(),
            headers={"Content-Type": "application/json"},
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
                "IBM watsonx Assistant credentials are incomplete. "
                "Set WATSONX_ASSISTANT_API_KEY, WATSONX_ASSISTANT_URL, and WATSONX_ASSISTANT_ID."
            )

        active_session_id = session_id or self.create_session()

        try:
            resp = self._send_message(active_session_id, message)
            # Expired session returns 404 -> create fresh session once and retry
            if resp.status_code == 404 and session_id:
                logger.info("watsonx Assistant session expired; creating a new session.")
                active_session_id = self.create_session()
                resp = self._send_message(active_session_id, message)
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as exc:
            logger.error("watsonx Assistant message request failed: %s", exc)
            raise AIProviderError(f"watsonx Assistant API error: {exc}") from exc

        output = data.get("output", {})
        generic_responses = output.get("generic", [])
        text_parts = []
        for item in generic_responses:
            resp_type = item.get("response_type")
            if resp_type == "text" and item.get("text"):
                text_parts.append(item["text"])
            elif resp_type == "option" and item.get("title"):
                options = [
                    opt.get("label", "") for opt in item.get("options", []) if opt.get("label")
                ]
                if options:
                    text_parts.append(f"{item['title']}\n" + "\n".join(f"- {o}" for o in options))

        answer_text = "\n\n".join(text_parts).strip()

        intents = output.get("intents", [])
        if intents:
            top_intent = intents[0].get("intent", "general_hr_query")
            confidence = float(intents[0].get("confidence", 0.0))
        else:
            top_intent, _ = detect_intent_and_category(message)
            confidence = 0.0

        _, suggested_category = detect_intent_and_category(message)
        needs_escalation = not answer_text or (confidence < 0.25 and not retrieved_chunks)

        if not answer_text:
            answer_text = (
                "I couldn't get a clear answer from watsonx Assistant for that question. "
                "Would you like to create an HR support ticket?"
            )
            needs_escalation = True

        # Attach matching KB sources as references when available
        sources = []
        seen_docs = set()
        for chunk in retrieved_chunks[:3]:
            if float(chunk.get("score", 0.0)) >= 0.16 and chunk["document_id"] not in seen_docs:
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

        return AIResponse(
            answer=answer_text,
            intent=top_intent,
            confidence=confidence,
            sources=sources,
            needs_escalation=needs_escalation,
            suggested_category=suggested_category,
            provider_name=self.provider_name,
            provider_label=self.provider_label,
            is_mock=False,
            session_id=active_session_id,
            metadata={"api_version": self.api_version},
        )
