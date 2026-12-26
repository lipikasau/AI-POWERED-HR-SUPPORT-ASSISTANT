from unittest.mock import MagicMock, patch
from src.services.orchestrate_service import WatsonxOrchestrateAdapter
from tests.conftest import upload_sample_policy


def test_duplicate_document_detection_and_embeddings(client, admin_headers):
    first = upload_sample_policy(client, admin_headers, filename="leave_v1.txt")
    assert first.status_code == 201
    doc = first.get_json()["document"]
    assert doc["has_embeddings"] is True
    assert doc["content_hash"]

    # Same content under a different filename is caught as duplicate (409)
    dup = upload_sample_policy(client, admin_headers, filename="leave_copy.txt")
    assert dup.status_code == 409
    assert "leave_v1.txt" in dup.get_json()["error"]


def test_chat_feedback_summary_and_followups(client, admin_headers, employee_headers):
    upload_sample_policy(client, admin_headers)
    chat = client.post(
        "/api/chat/message",
        headers=employee_headers,
        json={"message": "How many casual leaves can I take?"},
    )
    assert chat.status_code == 200
    body = chat.get_json()
    assert len(body["follow_up_questions"]) >= 1
    msg_id = body["assistant_message"]["id"]
    conv_id = body["conversation"]["id"]

    fb = client.post(
        f"/api/chat/messages/{msg_id}/feedback",
        headers=employee_headers,
        json={"feedback": "helpful", "comment": "Very clear answer"},
    )
    assert fb.status_code == 200
    assert fb.get_json()["assistant_message"]["feedback"] == "helpful"

    summary = client.post(
        f"/api/chat/conversations/{conv_id}/summary",
        headers=employee_headers,
    )
    assert summary.status_code == 200
    assert "leave" in summary.get_json()["summary"].lower()

    # Regenerate assistant response re-runs retrieval and resets stale feedback
    regen = client.post(
        f"/api/chat/messages/{msg_id}/regenerate",
        headers=employee_headers,
    )
    assert regen.status_code == 200
    regen_msg = regen.get_json()["assistant_message"]
    assert regen_msg["id"] == msg_id
    assert regen_msg["is_mock"] is True
    assert regen_msg["feedback"] is None
    assert len(regen_msg["sources"]) >= 1


def test_agent_assist_workflow_and_rbac(client, admin_headers, employee_headers):
    upload_sample_policy(client, admin_headers)

    # Employee is blocked from internal Agent Assist
    blocked = client.post(
        "/api/agent-assist/analyze",
        headers=employee_headers,
        json={"query": "How many casual leaves?"},
    )
    assert blocked.status_code == 403

    # Admin analyzes employee inquiry
    res = client.post(
        "/api/agent-assist/analyze",
        headers=admin_headers,
        json={"query": "How many casual leaves can I take?"},
    )
    assert res.status_code == 200
    data = res.get_json()
    suggestion = data["suggestion"]
    assert suggestion["detected_intent"] == "leave_policy"
    assert len(suggestion["next_best_actions"]) >= 1
    assert len(data["retrieved_chunks"]) >= 1

    # Edit & approve decision persists
    dec = client.post(
        f"/api/agent-assist/suggestions/{suggestion['id']}/decision",
        headers=admin_headers,
        json={"action": "edited", "final_response": "Hi! You have 12 casual leaves per year."},
    )
    assert dec.status_code == 200
    assert dec.get_json()["suggestion"]["action_taken"] == "edited"

    logs = client.get("/api/agent-assist/logs", headers=admin_headers)
    assert logs.status_code == 200
    assert logs.get_json()["stats"]["edited"] == 1


def test_orchestrate_workflow_and_live_adapter_mock(client, admin_headers, employee_headers):
    upload_sample_policy(client, admin_headers)

    # Uncovered query triggers auto-ticket + auto-assign + HR notification
    wf = client.post(
        "/api/workflows/hr-query",
        headers=employee_headers,
        json={
            "query": "Urgent question about private helicopter parking allowance",
            "auto_create_ticket": True,
        },
    )
    assert wf.status_code == 200
    data = wf.get_json()
    assert data["orchestrate_status"]["is_mock"] is True
    assert data["execution"]["outcome"] == "ticket_created"
    assert data["ticket"]["assigned_to_name"] == "Test Admin"
    assert data["notification"]["delivery_status"] == "delivered"

    # Admin sees notification & marks read
    notifs = client.get("/api/workflows/notifications", headers=admin_headers)
    assert notifs.status_code == 200
    assert notifs.get_json()["unread_count"] == 1
    nid = notifs.get_json()["notifications"][0]["id"]
    mark = client.put(f"/api/workflows/notifications/{nid}/read", headers=admin_headers)
    assert mark.status_code == 200
    assert mark.get_json()["notification"]["is_read"] is True

    # Mocked HTTP test for live WatsonxOrchestrateAdapter
    adapter = WatsonxOrchestrateAdapter(
        api_key="test-key",
        service_url="https://api.us-south.watson-orchestrate.ibm.com/instances/inst1",
        flow_id="flow-hr-1",
        deployment_type="ibm_cloud",
    )
    tok_resp = MagicMock()
    tok_resp.status_code = 200
    tok_resp.json.return_value = {"access_token": "orc-tok", "expires_in": 3600}
    tok_resp.raise_for_status.return_value = None

    run_resp = MagicMock()
    run_resp.status_code = 200
    run_resp.json.return_value = {
        "choices": [{"message": {"content": "Orchestrate triaged leave inquiry."}}]
    }
    run_resp.raise_for_status.return_value = None

    with patch("src.services.orchestrate_service.requests.post") as mock_post:
        mock_post.side_effect = [tok_resp, run_resp]
        result = adapter.execute_hr_flow("Need leave help", {})
    assert result["is_mock"] is False
    assert "Orchestrate triaged" in result["orchestrate_note"]


def test_admin_analytics_employee_mgmt_and_assignment(client, admin_headers, employee_headers):
    # Employee cannot access admin analytics
    assert client.get("/api/admin/analytics", headers=employee_headers).status_code == 403

    # Create a ticket, assign to admin, and resolve it
    tkt_resp = client.post(
        "/api/tickets",
        headers=employee_headers,
        json={
            "category": "Payroll",
            "priority": "High",
            "subject": "Tax certificate check",
            "description": "Please confirm when my annual tax certificate will be uploaded.",
        },
    )
    tid = tkt_resp.get_json()["ticket"]["id"]

    emps = client.get("/api/admin/employees", headers=admin_headers)
    assert emps.status_code == 200
    admin_user = next(e for e in emps.get_json()["employees"] if e["role"] == "admin")

    assign = client.put(
        f"/api/tickets/{tid}/assign",
        headers=admin_headers,
        json={"assigned_to_id": admin_user["id"]},
    )
    assert assign.status_code == 200
    assert assign.get_json()["ticket"]["assigned_to_id"] == admin_user["id"]

    resolve = client.put(
        f"/api/tickets/{tid}/status",
        headers=admin_headers,
        json={"status": "Resolved", "note": "Certificate shared."},
    )
    assert resolve.status_code == 200
    assert resolve.get_json()["ticket"]["resolved_at"] is not None

    # Analytics endpoint uses real database values
    analytics = client.get("/api/admin/analytics", headers=admin_headers)
    assert analytics.status_code == 200
    a = analytics.get_json()
    assert len(a["daily_queries"]) == 14
    assert len(a["monthly_usage"]) == 6
    assert a["avg_resolution_hours"] is not None
    assert a["resolved_sample_size"] == 1
