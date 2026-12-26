import logging
from flask import current_app
from src.ai.base_provider import AIProvider
from src.ai.mock_provider import MockAIProvider
from src.ai.watsonx_ai_provider import WatsonxAIProvider
from src.ai.watsonx_assistant_provider import WatsonxAssistantProvider

logger = logging.getLogger(__name__)


def _build_watsonx_assistant(cfg) -> WatsonxAssistantProvider:
    return WatsonxAssistantProvider(
        api_key=cfg.get("WATSONX_ASSISTANT_API_KEY", ""),
        service_url=cfg.get("WATSONX_ASSISTANT_URL", ""),
        assistant_id=cfg.get("WATSONX_ASSISTANT_ID", ""),
        api_version=cfg.get("WATSONX_ASSISTANT_VERSION", "2024-08-25"),
    )


def _build_watsonx_ai(cfg) -> WatsonxAIProvider:
    return WatsonxAIProvider(
        api_key=cfg.get("WATSONX_AI_API_KEY", ""),
        service_url=cfg.get("WATSONX_AI_URL", "https://us-south.ml.cloud.ibm.com"),
        project_id=cfg.get("WATSONX_AI_PROJECT_ID", ""),
        model_id=cfg.get("WATSONX_AI_MODEL_ID", "ibm/granite-3-3-8b-instruct"),
        api_version=cfg.get("WATSONX_AI_VERSION", "2025-02-11"),
        max_new_tokens=cfg.get("WATSONX_AI_MAX_NEW_TOKENS", 450),
        min_new_tokens=cfg.get("WATSONX_AI_MIN_NEW_TOKENS", 10),
        temperature=cfg.get("WATSONX_AI_TEMPERATURE", 0.2),
        top_p=cfg.get("WATSONX_AI_TOP_P", 0.9),
        repetition_penalty=cfg.get("WATSONX_AI_REPETITION_PENALTY", 1.05),
    )


def get_ai_provider() -> tuple[AIProvider, dict]:
    """Return the active AIProvider instance and honest status metadata."""
    cfg = current_app.config
    requested = (cfg.get("AI_PROVIDER") or "mock").strip().lower()
    fallback_enabled = bool(cfg.get("AI_FALLBACK_TO_MOCK", True))

    assistant_provider = _build_watsonx_assistant(cfg)
    ai_provider = _build_watsonx_ai(cfg)

    status = {
        "requested_provider": requested,
        "watsonx_assistant_configured": assistant_provider.is_configured(),
        "watsonx_ai_configured": ai_provider.is_configured(),
        "watsonx_ai_model": cfg.get("WATSONX_AI_MODEL_ID", "ibm/granite-3-3-8b-instruct"),
        "fallback_active": False,
        "status_note": "",
    }

    if requested == "watsonx_assistant":
        if assistant_provider.is_configured():
            status.update(
                {
                    "active_provider": assistant_provider.provider_name,
                    "provider_label": assistant_provider.provider_label,
                    "is_mock": False,
                    "ibm_connected": True,
                    "status_note": "Connected to IBM watsonx Assistant v2 API.",
                }
            )
            return assistant_provider, status
        if fallback_enabled:
            logger.warning(
                "AI_PROVIDER=watsonx_assistant requested, but credentials are missing. Falling back to MockAIProvider."
            )
            mock = MockAIProvider()
            status.update(
                {
                    "active_provider": mock.provider_name,
                    "provider_label": "Mock AI Provider (Fallback — IBM credentials missing)",
                    "is_mock": True,
                    "ibm_connected": False,
                    "fallback_active": True,
                    "status_note": (
                        "WATSONX_ASSISTANT_API_KEY, WATSONX_ASSISTANT_URL, or WATSONX_ASSISTANT_ID is missing. "
                        "Running local MockAIProvider transparently."
                    ),
                }
            )
            return mock, status
        status.update(
            {
                "active_provider": assistant_provider.provider_name,
                "provider_label": "IBM watsonx Assistant (Not Configured)",
                "is_mock": False,
                "ibm_connected": False,
                "status_note": "Missing IBM watsonx Assistant credentials.",
            }
        )
        return assistant_provider, status

    if requested == "watsonx_ai":
        if ai_provider.is_configured():
            status.update(
                {
                    "active_provider": ai_provider.provider_name,
                    "provider_label": ai_provider.provider_label,
                    "is_mock": False,
                    "ibm_connected": True,
                    "status_note": f"Connected to IBM watsonx.ai ({ai_provider.model_id}).",
                }
            )
            return ai_provider, status
        if fallback_enabled:
            logger.warning(
                "AI_PROVIDER=watsonx_ai requested, but credentials are missing. Falling back to MockAIProvider."
            )
            mock = MockAIProvider()
            status.update(
                {
                    "active_provider": mock.provider_name,
                    "provider_label": "Mock AI Provider (Fallback — IBM credentials missing)",
                    "is_mock": True,
                    "ibm_connected": False,
                    "fallback_active": True,
                    "status_note": (
                        "WATSONX_AI_API_KEY, WATSONX_AI_URL, or WATSONX_AI_PROJECT_ID is missing. "
                        "Running local MockAIProvider transparently."
                    ),
                }
            )
            return mock, status
        status.update(
            {
                "active_provider": ai_provider.provider_name,
                "provider_label": "IBM watsonx.ai (Not Configured)",
                "is_mock": False,
                "ibm_connected": False,
                "status_note": "Missing IBM watsonx.ai credentials.",
            }
        )
        return ai_provider, status

    # Default: explicit local mock provider
    mock = MockAIProvider()
    status.update(
        {
            "active_provider": mock.provider_name,
            "provider_label": mock.provider_label,
            "is_mock": True,
            "ibm_connected": False,
            "status_note": (
                "Local Demo Mode active (AI_PROVIDER=mock). Answers are strictly retrieved from "
                "uploaded HR documents. Configure IBM credentials in .env to enable live Watsonx."
            ),
        }
    )
    return mock, status
