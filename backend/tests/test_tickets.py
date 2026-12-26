def test_ticket_lifecycle_and_rbac(client, employee_headers, admin_headers):
    # Invalid short description fails
    bad = client.post(
        "/api/tickets",
        headers=employee_headers,
        json={"category": "Leave", "priority": "Low", "description": "short"},
    )
    assert bad.status_code == 400

    # Employee creates ticket
    create_resp = client.post(
        "/api/tickets",
        headers=employee_headers,
        json={
            "category": "Payroll",
            "priority": "High",
            "subject": "Payslip missing",
            "description": "My monthly payslip is not visible in the HR portal since yesterday.",
        },
    )
    assert create_resp.status_code == 201
    ticket = create_resp.get_json()["ticket"]
    assert ticket["ticket_number"].startswith("HR-")
    assert ticket["status"] == "Open"
    ticket_id = ticket["id"]

    # Employee cannot update ticket status
    emp_update = client.put(
        f"/api/tickets/{ticket_id}/status",
        headers=employee_headers,
        json={"status": "Resolved"},
    )
    assert emp_update.status_code == 403

    # Admin updates ticket status
    adm_update = client.put(
        f"/api/tickets/{ticket_id}/status",
        headers=admin_headers,
        json={"status": "Resolved", "note": "Payslip regenerated and emailed."},
    )
    assert adm_update.status_code == 200
    updated = adm_update.get_json()["ticket"]
    assert updated["status"] == "Resolved"
    assert len(updated["history"]) == 2

    # Invalid status rejected
    bad_status = client.put(
        f"/api/tickets/{ticket_id}/status",
        headers=admin_headers,
        json={"status": "NonexistentStatus"},
    )
    assert bad_status.status_code == 400

    # Dashboard stats reflect ticket resolution
    dash = client.get("/api/dashboard/stats", headers=admin_headers)
    assert dash.status_code == 200
    assert dash.get_json()["admin_stats"]["resolved_tickets"] == 1
