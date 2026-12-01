"""FR1: JWT authentication, refresh tokens, email verification and password reset."""
from app.services import email as email_service
from tests.conftest import auth_headers, register


def capture_emails(monkeypatch):
    sent = []
    monkeypatch.setattr(email_service, "send_email", lambda to, subject, body: sent.append((to, subject, body)))
    return sent


def token_from(body: str) -> str:
    return body.split("token=")[1].split()[0]


def test_register_returns_user_and_tokens(client):
    data = register(client, "bob")
    assert data["user"]["username"] == "bob" and data["user"]["is_verified"] is False
    assert data["tokens"]["token_type"] == "bearer" and data["tokens"]["expires_in"] == 24 * 3600


def test_register_duplicate_email_and_username(client):
    register(client, "bob")
    r = client.post("/api/auth/register", json={"email": "BOB@example.com", "username": "bob2", "display_name": "B", "password": "Password123"})
    assert r.status_code == 409 and r.json()["error"] == "conflict"
    r = client.post("/api/auth/register", json={"email": "x@example.com", "username": "BOB", "display_name": "B", "password": "Password123"})
    assert r.status_code == 409


def test_register_validation_errors(client):
    r = client.post("/api/auth/register", json={"email": "not-an-email", "username": "a!", "display_name": " ", "password": "short"})
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["details"]}
    assert {"email", "username", "display_name", "password"} <= fields


def test_login_with_email_or_username_and_wrong_password(client):
    register(client, "carol")
    assert client.post("/api/auth/login", json={"identifier": "carol", "password": "Password123"}).status_code == 200
    assert client.post("/api/auth/login", json={"identifier": "CAROL@example.com", "password": "Password123"}).status_code == 200
    r = client.post("/api/auth/login", json={"identifier": "carol", "password": "wrong-pass1"})
    assert r.status_code == 401 and "traceback" not in r.text.lower()
    assert client.post("/api/auth/login", json={"identifier": "nobody", "password": "Password123"}).status_code == 401


def test_protected_routes_require_valid_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/units").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_me_and_update_profile(client, user):
    assert client.get("/api/auth/me", headers=user["headers"]).json()["username"] == "alice"
    r = client.patch("/api/auth/me", headers=user["headers"], json={"display_name": "Alice A."})
    assert r.status_code == 200 and r.json()["display_name"] == "Alice A."


def test_refresh_rotation_and_reuse_detection(client, user):
    old = user["data"]["tokens"]["refresh_token"]
    r = client.post("/api/auth/refresh", json={"refresh_token": old})
    assert r.status_code == 200
    new = r.json()["tokens"]["refresh_token"]
    assert new != old
    # re-using the rotated token revokes every session, including the new one
    assert client.post("/api/auth/refresh", json={"refresh_token": old}).status_code == 401
    assert client.post("/api/auth/refresh", json={"refresh_token": new}).status_code == 401


def test_logout_revokes_refresh_token(client, user):
    rt = user["data"]["tokens"]["refresh_token"]
    assert client.post("/api/auth/logout", json={"refresh_token": rt}).status_code == 200
    assert client.post("/api/auth/refresh", json={"refresh_token": rt}).status_code == 401


def test_email_verification_flow(client, monkeypatch):
    sent = capture_emails(monkeypatch)
    data = register(client, "dave")
    assert sent and sent[-1][0] == "dave@example.com"
    token = token_from(sent[-1][2])
    r = client.post("/api/auth/verify-email/confirm", json={"token": token})
    assert r.status_code == 200 and r.json()["is_verified"] is True
    # one-time token
    assert client.post("/api/auth/verify-email/confirm", json={"token": token}).status_code == 400
    assert client.post("/api/auth/verify-email/request", headers=auth_headers(data["tokens"])).json()["message"].startswith("Email is already")


def test_password_reset_flow(client, monkeypatch):
    sent = capture_emails(monkeypatch)
    register(client, "erin")
    # unknown email gets the same response (no enumeration) and sends nothing
    n = len(sent)
    assert client.post("/api/auth/password/forgot", json={"email": "ghost@example.com"}).status_code == 200
    assert len(sent) == n
    client.post("/api/auth/password/forgot", json={"email": "erin@example.com"})
    token = token_from(sent[-1][2])
    assert client.post("/api/auth/password/reset", json={"token": token, "new_password": "weak"}).status_code == 422
    assert client.post("/api/auth/password/reset", json={"token": token, "new_password": "NewPassword9"}).status_code == 200
    assert client.post("/api/auth/login", json={"identifier": "erin", "password": "Password123"}).status_code == 401
    assert client.post("/api/auth/login", json={"identifier": "erin", "password": "NewPassword9"}).status_code == 200
    assert client.post("/api/auth/password/reset", json={"token": token, "new_password": "Another123"}).status_code == 400


def test_change_password_requires_current_and_revokes_sessions(client, user):
    rt = user["data"]["tokens"]["refresh_token"]
    r = client.post("/api/auth/change-password", headers=user["headers"], json={"current_password": "nope", "new_password": "Changed123"})
    assert r.status_code == 400
    r = client.post("/api/auth/change-password", headers=user["headers"], json={"current_password": "Password123", "new_password": "Changed123"})
    assert r.status_code == 200
    assert client.post("/api/auth/refresh", json={"refresh_token": rt}).status_code == 401
