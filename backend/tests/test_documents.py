import io
import os
from tests.conftest import upload_sample_policy


def test_document_upload_search_view_delete(client, admin_headers, employee_headers):
    # Employee cannot upload documents
    emp_attempt = upload_sample_policy(client, employee_headers)
    assert emp_attempt.status_code == 403

    # Admin uploads TXT document
    upload_resp = upload_sample_policy(client, admin_headers)
    assert upload_resp.status_code == 201
    doc = upload_resp.get_json()["document"]
    assert doc["filename"] == "leave_policy.txt"
    assert doc["chunk_count"] >= 1
    doc_id = doc["id"]

    # Search works for employee
    search_resp = client.get(
        "/api/documents?search=Casual&category=Leave", headers=employee_headers
    )
    assert search_resp.status_code == 200
    assert search_resp.get_json()["total"] == 1

    # Detail endpoint includes extracted text
    detail_resp = client.get(f"/api/documents/{doc_id}", headers=employee_headers)
    assert detail_resp.status_code == 200
    assert "12 Casual Leave" in detail_resp.get_json()["document"]["extracted_text"]

    # Employee cannot delete
    assert client.delete(f"/api/documents/{doc_id}", headers=employee_headers).status_code == 403

    # Admin deletes successfully
    assert client.delete(f"/api/documents/{doc_id}", headers=admin_headers).status_code == 200
    assert client.get(f"/api/documents/{doc_id}", headers=admin_headers).status_code == 404


def test_pdf_upload_and_invalid_extension(client, admin_headers):
    # Invalid extension rejected
    bad_ext = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        data={"file": (io.BytesIO(b"hello world data"), "script.exe"), "category": "General"},
        content_type="multipart/form-data",
    )
    assert bad_ext.status_code == 400

    # Real sample PDF upload works
    pdf_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "sample_docs", "demo_hr_policy_summary.pdf")
    )
    with open(pdf_path, "rb") as fh:
        pdf_bytes = fh.read()
    pdf_resp = client.post(
        "/api/documents/upload",
        headers=admin_headers,
        data={
            "file": (io.BytesIO(pdf_bytes), "hr_summary.pdf"),
            "category": "Documentation",
        },
        content_type="multipart/form-data",
    )
    assert pdf_resp.status_code == 201
    doc = pdf_resp.get_json()["document"]
    assert doc["file_type"] == "pdf"
    assert "Experience Letters" in doc["extracted_text"]
