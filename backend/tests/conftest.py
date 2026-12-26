import io
import os
import sys
import tempfile
import pytest

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app import create_app
from config import TestConfig
from src.database import db
from src.models.user import User


@pytest.fixture()
def app():
    temp_uploads = tempfile.mkdtemp(prefix="hr_test_uploads_")

    class IsolatedTestConfig(TestConfig):
        UPLOAD_FOLDER = temp_uploads

    test_app = create_app(IsolatedTestConfig)
    with test_app.app_context():
        db.create_all()
        emp = User(
            name="Test Employee",
            email="emp@test.com",
            role="employee",
            department="Engineering",
        )
        emp.set_password("Password1")
        adm = User(
            name="Test Admin",
            email="admin@test.com",
            role="admin",
            department="HR",
        )
        adm.set_password("AdminPass1")
        db.session.add_all([emp, adm])
        db.session.commit()
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _login_headers(client, email: str, password: str) -> dict:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    token = resp.get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def employee_headers(client):
    return _login_headers(client, "emp@test.com", "Password1")


@pytest.fixture()
def admin_headers(client):
    return _login_headers(client, "admin@test.com", "AdminPass1")


def upload_sample_policy(client, admin_headers, filename="leave_policy.txt", category="Leave"):
    content = (
        "Casual Leave Policy\n\n"
        "Full-time employees are entitled to 12 Casual Leave (CL) days per calendar year. "
        "To apply for leave, log in to the employee portal and submit a request at least 2 days ahead.\n\n"
        "Sick Leave Policy\n\n"
        "Employees receive 10 paid Sick Leave days per year. A medical certificate is required "
        "for more than 2 consecutive days."
    ).encode("utf-8")
    return client.post(
        "/api/documents/upload",
        headers=admin_headers,
        data={"file": (io.BytesIO(content), filename), "category": category},
        content_type="multipart/form-data",
    )
