import os

import jwt
from sqlalchemy import select

from backend.app.auth import AUDIENCE, ISSUER
from backend.app.config import settings
from backend.app.db import SessionLocal
from backend.app.models import SecurityEvent, User


def _login(client, email: str, password: str):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def _headers(access_token: str):
    return {"Authorization": f"Bearer {access_token}"}


def test_admin_permissions_are_isolated():
    from backend.app.auth import PERMISSIONS

    assert "admin" in PERMISSIONS["ADMIN"]
    assert "admin" not in PERMISSIONS["EXECUTIVE"]
    assert "admin" not in PERMISSIONS["ANALYST"]


def test_jwt_has_expected_claims(client, auth):
    response = client.get("/api/auth/me", headers=auth)
    assert response.status_code == 200
    identity = response.json()
    assert identity["role"] == "ADMIN"
    assert "admin" in identity["modules"]

    access_token = auth["Authorization"].removeprefix("Bearer ")
    claims = jwt.decode(
        access_token,
        settings.jwt_secret,
        algorithms=["HS256"],
        issuer=ISSUER,
        audience=AUDIENCE,
    )
    assert {"sub", "iat", "exp", "iss", "aud", "jti", "ver"} <= set(claims)
    assert claims["iss"] == ISSUER
    assert claims["aud"] == AUDIENCE
    assert isinstance(claims["ver"], int)


def test_non_admin_cannot_access_admin_api(client):
    response = _login(client, "analyst@nexora.demo", os.environ["SEED_PASSWORD"])
    assert response.status_code == 200
    headers = _headers(response.json()["access_token"])
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.get("/api/admin/overview", headers=headers).status_code == 403


def test_admin_user_lifecycle_and_revocation(client, auth):
    email = "security-lifecycle@nexora.demo"
    first_password = "Test-password-360-A"
    next_password = "Test-password-360-B"

    created = client.post(
        "/api/admin/users",
        headers=auth,
        json={"email": email, "role": "ANALYST", "active": True, "password": first_password},
    )
    assert created.status_code == 201, created.text
    user_id = created.json()["id"]
    assert created.json()["active"] is True

    login = _login(client, email, first_password)
    assert login.status_code == 200, login.text
    old_headers = _headers(login.json()["access_token"])
    assert client.get("/api/admin/users", headers=old_headers).status_code == 403

    reset = client.post(
        f"/api/admin/users/{user_id}/reset-password",
        headers=auth,
        json={"password": next_password},
    )
    assert reset.status_code == 200, reset.text
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401
    assert _login(client, email, first_password).status_code == 401

    login = _login(client, email, next_password)
    assert login.status_code == 200
    current_headers = _headers(login.json()["access_token"])
    edited = client.put(
        f"/api/admin/users/{user_id}",
        headers=auth,
        json={"email": email, "role": "ANALYST", "active": False},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["active"] is False
    assert client.get("/api/auth/me", headers=current_headers).status_code == 401
    assert _login(client, email, next_password).status_code == 401


def test_logout_revokes_token(client, auth):
    email = "logout-security@nexora.demo"
    password = "Logout-test-password-360"
    created = client.post(
        "/api/admin/users",
        headers=auth,
        json={"email": email, "role": "ANALYST", "active": True, "password": password},
    )
    assert created.status_code == 201, created.text
    response = _login(client, email, password)
    assert response.status_code == 200
    headers = _headers(response.json()["access_token"])

    logged_out = client.post("/api/auth/logout", headers=headers)
    assert logged_out.status_code == 200, logged_out.text
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_last_active_admin_cannot_be_removed(client, auth):
    with SessionLocal() as db:
        admin_role = db.scalar(select(User).where(User.email == "admin@nexora.demo"))
        assert admin_role is not None
        admin_id = admin_role.id
        email = admin_role.email
    response = client.put(
        f"/api/admin/users/{admin_id}",
        headers=auth,
        json={"email": email, "role": "ANALYST", "active": True},
    )
    assert response.status_code == 409, response.text


def test_admin_audit_endpoint_has_structured_records(client, auth):
    response = client.get("/api/admin/audit?limit=100", headers=auth)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert "items" in payload and isinstance(payload["items"], list)
    if payload["items"]:
        assert {"timestamp", "user_id", "action", "module", "entity", "status", "request_id"} <= set(payload["items"][0])

    with SessionLocal() as db:
        events = db.scalars(select(SecurityEvent)).all()
        assert any(row.action == "auth.login" for row in events)
