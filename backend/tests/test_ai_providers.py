from unittest.mock import MagicMock, patch
import pytest
from src.ai.base_provider import AIProviderError
from src.ai.provider_factory import get_ai_provider
from src.ai.watsonx_ai_provider import WatsonxAIProvider
from src.ai.watsonx_assistant_provider import WatsonxAssistantProvider


def test_provider_factory_honest_fallback(app):
    with app.app_context():
        app.config["AI_PROVIDER"] = "watsonx_assistant"
        app.config["WATSONX_ASSISTANT_API_KEY"] = ""
        app.config["WATSONX_ASSISTANT_URL"] = ""
        app.config["WATSONX_ASSISTANT_ID"] = ""
        app.config["AI_FALLBACK_TO_MOCK"] = True

        provider, status = get_ai_provider()
        assert provider.is_mock is True
        assert status["is_mock"] is True
        assert status["ibm_connected"] is False
        assert status["fallback_active"] is True


def test_watsonx_assistant_provider_session_and_message():
    provider = WatsonxAssistantProvider(
        api_key="test-key",
        service_url="https://api.us-south.assistant.watson.cloud.ibm.com/instances/abc",
        assistant_id="asst-123",
        api_version="2024-08-25",
    )
    assert provider.is_configured() is True

    mock_session_resp = MagicMock()
    mock_session_resp.status_code = 201
    mock_session_resp.json.return_value = {"session_id": "sess-999"}
    mock_session_resp.raise_for_status.return_value = None

    mock_msg_resp = MagicMock()
    mock_msg_resp.status_code = 200
    mock_msg_resp.json.return_value = {
        "output": {
            "generic": [{"response_type": "text", "text": "You get 12 casual leaves."}],
            "intents": [{"intent": "leave_policy", "confidence": 0.94}],
        }
    }
    mock_msg_resp.raise_for_status.return_value = None

    with patch("src.ai.watsonx_assistant_provider.requests.post") as mock_post:
        mock_post.side_effect = [mock_session_resp, mock_msg_resp]
        result = provider.generate_response(
            message="How many casual leaves?",
            retrieved_chunks=[
                {
                    "document_id": 1,
                    "filename": "leave.txt",
                    "category": "Leave",
                    "is_demo": True,
                    "content": "12 casual leaves per year",
                    "score": 0.72,
                }
            ],
        )

    assert result.is_mock is False
    assert result.session_id == "sess-999"
    assert result.intent == "leave_policy"
    assert "12 casual leaves" in result.answer
    assert mock_post.call_count == 2


def test_watsonx_ai_provider_iam_caching_and_generation():
    provider = WatsonxAIProvider(
        api_key="test-iam-key",
        service_url="https://us-south.ml.cloud.ibm.com",
        project_id="proj-123",
        model_id="ibm/granite-3-3-8b-instruct",
        api_version="2025-02-11",
    )
    assert provider.is_configured() is True

    iam_resp = MagicMock()
    iam_resp.status_code = 200
    iam_resp.json.return_value = {"access_token": "tok-abc", "expires_in": 3600}
    iam_resp.raise_for_status.return_value = None

    gen_resp = MagicMock()
    gen_resp.status_code = 200
    gen_resp.json.return_value = {
        "results": [{"generated_text": "Employees receive 12 casual leave days per year."}]
    }
    gen_resp.raise_for_status.return_value = None

    with patch("src.ai.watsonx_ai_provider.requests.post") as mock_post:
        mock_post.side_effect = [iam_resp, gen_resp, gen_resp]
        first = provider.generate_response("Casual leaves?", [])
        second = provider.generate_response("Follow-up?", [])

    # IAM token endpoint called only once due to caching
    assert mock_post.call_count == 3
    assert first.is_mock is False
    assert "12 casual leave" in first.answer
    assert second.answer == first.answer


def test_unconfigured_providers_raise_error():
    asst = WatsonxAssistantProvider("", "", "")
    with pytest.raises(AIProviderError):
        asst.generate_response("Hi", [])

    ai = WatsonxAIProvider("", "", "")
    with pytest.raises(AIProviderError):
        ai.generate_response("Hi", [])
