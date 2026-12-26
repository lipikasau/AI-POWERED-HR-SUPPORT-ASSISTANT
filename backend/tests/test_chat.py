from tests.conftest import upload_sample_policy


def test_chatbot_grounded_answer_and_history(client, admin_headers, employee_headers):
    upload_sample_policy(client, admin_headers)

    # Greeting works cleanly without escalation
    greet = client.post(
        "/api/chat/message",
        headers=employee_headers,
        json={"message": "Hello"},
    )
    assert greet.status_code == 200
    greet_data = greet.get_json()
    assert greet_data["assistant_message"]["intent"] == "greeting"
    assert greet_data["assistant_message"]["is_mock"] is True
    conv_id = greet_data["conversation"]["id"]

    # Grounded KB query returns matching answer and source citation
    qa = client.post(
        "/api/chat/message",
        headers=employee_headers,
        json={"message": "How many casual leaves can I take?", "conversation_id": conv_id},
    )
    assert qa.status_code == 200
    qa_data = qa.get_json()
    assistant = qa_data["assistant_message"]
    assert "12 Casual Leave" in assistant["message"]
    assert assistant["is_mock"] is True
    assert len(assistant["sources"]) >= 1
    assert assistant["sources"][0]["filename"] == "leave_policy.txt"

    # Unknown query triggers honest escalation offer
    unknown = client.post(
        "/api/chat/message",
        headers=employee_headers,
        json={"message": "What is the corporate lunar shuttle allowance?", "conversation_id": conv_id},
    )
    assert unknown.status_code == 200
    assert unknown.get_json()["assistant_message"]["needs_escalation"] is True

    # History retrieves all turns
    hist = client.get("/api/chat/history", headers=employee_headers)
    assert hist.status_code == 200
    assert len(hist.get_json()["conversations"]) == 1
    assert hist.get_json()["conversations"][0]["message_count"] == 6

    # Clear history removes conversations
    cleared = client.delete("/api/chat/history", headers=employee_headers)
    assert cleared.status_code == 200
    assert cleared.get_json()["deleted_conversations"] == 1
    assert len(client.get("/api/chat/history", headers=employee_headers).get_json()["conversations"]) == 0


def test_chatbot_validation_errors(client, employee_headers):
    empty = client.post("/api/chat/message", headers=employee_headers, json={"message": "   "})
    assert empty.status_code == 400

    bad_conv = client.post(
        "/api/chat/message",
        headers=employee_headers,
        json={"message": "Hi", "conversation_id": 99999},
    )
    assert bad_conv.status_code == 404
