def test_register_and_login_flow(client):
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "New Hire",
            "email": "newhire@test.com",
            "password": "StrongPassword1",
            "department": "QA",
            "role": "admin",  # Should be ignored; self-signup is always employee
        },
    )
    assert reg.status_code == 201
    data = reg.get_json()
    assert data["user"]["email"] == "newhire@test.com"
    assert data["user"]["role"] == "employee"
    assert data["token"]

    # Duplicate email returns 409
    dup = client.post(
        "/api/auth/register",
        json={
            "name": "Duplicate",
            "email": "newhire@test.com",
            "password": "StrongPassword1",
        },
    )
    assert dup.status_code == 409

    # Login succeeds
    login = client.post(
        "/api/auth/login",
        json={"email": "newhire@test.com", "password": "StrongPassword1"},
    )
    assert login.status_code == 200
    token = login.get_json()["token"]

    # Profile endpoint succeeds with bearer token
    profile = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 200
    assert profile.get_json()["user"]["email"] == "newhire@test.com"


def test_register_validation_errors(client):
    bad_email = client.post(
        "/api/auth/register",
        json={"name": "Bad", "email": "not-an-email", "password": "Password1"},
    )
    assert bad_email.status_code == 400

    weak_pw = client.post(
        "/api/auth/register",
        json={"name": "Weak", "email": "weak@test.com", "password": "short"},
    )
    assert weak_pw.status_code == 400


def test_auth_protection_and_invalid_credentials(client):
    assert client.get("/api/auth/profile").status_code == 401
    assert (
        client.get(
            "/api/auth/profile", headers={"Authorization": "Bearer invalid.jwt.token"}
        ).status_code
        == 401
    )

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "emp@test.com", "password": "WrongPassword9"},
    )
    assert bad_login.status_code == 401
