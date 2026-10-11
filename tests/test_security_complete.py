"""Acceptance checks for authentication, authorization and transactional auditing."""
import jwt
import pytest
from sqlalchemy import select
from backend.app.auth import AUDIENCE, ISSUER, passwords
from backend.app.config import settings
from backend.app.db import SessionLocal
from backend.app.models import SecurityEvent, User, Document


def headers(token):
    return {"Authorization": "Bearer " + token}


@pytest.mark.parametrize("change", [
    {"exp": 1}, {"aud": "other"}, {"iss": "other"}, {"ver": True},
    {"sub": "999999999999999999999999999999999"}, {"ver": -1},
])
def test_invalid_jwt_claims(client, auth, change):
    claims = jwt.decode(auth["Authorization"][7:], settings.jwt_secret,
                        algorithms=["HS256"], audience=AUDIENCE, issuer=ISSUER)
    claims.update(change)
    token = jwt.encode(claims, settings.jwt_secret, algorithm="HS256")
    assert client.get("/api/auth/me", headers=headers(token)).status_code == 401


def test_missing_claim_and_forged_signature(client, auth):
    claims = jwt.decode(auth["Authorization"][7:], settings.jwt_secret,
                        algorithms=["HS256"], audience=AUDIENCE, issuer=ISSUER)
    assert claims["exp"] - claims["iat"] == 1800
    assert client.get("/api/auth/me", headers=headers(jwt.encode(
        claims, "incorrect-signing-key-" * 3, algorithm="HS256"))).status_code == 401
    del claims["exp"]
    assert client.get("/api/auth/me", headers=headers(jwt.encode(
        claims, settings.jwt_secret, algorithm="HS256"))).status_code == 401


def test_role_change_revokes_and_hashes_password(client, auth):
    email, password = "role-change-test@nexora.demo", "Role-change-secure-123"
    r = client.post("/api/admin/users", headers=auth, json={
        "email": email.upper(), "password": password, "role": "ANALYST"})
    assert r.status_code == 201, r.text
    uid = r.json()["id"]
    with SessionLocal() as db:
        user = db.get(User, uid)
        assert user.email == email
        assert user.password_hash != password and passwords.verify(password, user.password_hash)
    token = client.post("/api/auth/login", json={"email": email, "password": password}).json()["access_token"]
    changed = client.put(f"/api/admin/users/{uid}", headers=auth, json={
        "email": email, "role": "HR_MANAGER", "active": True})
    assert changed.status_code == 200
    assert client.get("/api/auth/me", headers=headers(token)).status_code == 401
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    h = headers(login.json()["access_token"])
    assert "finance" not in login.json()["modules"]
    assert client.get("/api/modules/hr", headers=h).status_code == 200
    for path in ["/api/dashboard", "/api/executive", "/api/modules/finance", "/api/admin/audit"]:
        assert client.get(path, headers=h).status_code == 403
    for method, path, body in [
        ("post", "/api/admin/users", {"email": "forbidden@nexora.demo", "password": password, "role": "ADMIN"}),
        ("put", f"/api/admin/users/{uid}", {"email": email, "role": "ADMIN"}),
        ("post", f"/api/admin/users/{uid}/reset-password", {"password": password}),
    ]:
        assert getattr(client, method)(path, headers=h, json=body).status_code == 403


def test_validation_duplicates_and_cors(client, auth):
    password = "Sensitive-short"
    r = client.post("/api/admin/users", headers=auth, json={"email": "invalid", "role": "ADMIN", "password": password, "unexpected": password})
    assert r.status_code == 422 and password not in r.text and '"input"' not in r.text
    r = client.post("/api/admin/users", headers=auth, json={"email": "ADMIN@NEXORA.DEMO", "role": "ADMIN", "password": "Duplicate-test-123"})
    assert r.status_code == 409
    r = client.post("/api/auth/login", json={"email": "' OR 1=1 --", "password": "invalid"})
    assert r.status_code == 401
    for origin, allowed in [("http://127.0.0.1:5173", True), ("https://untrusted.example", False)]:
        r = client.options("/api/admin/users", headers={"Origin": origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"})
        assert (r.headers.get("access-control-allow-origin") == origin) is allowed


def event_for(response):
    with SessionLocal() as db:
        rows = db.scalars(select(SecurityEvent).where(SecurityEvent.request_id == response.headers["x-request-id"])).all()
        assert len(rows) == 1
        row = rows[0]
        assert row.timestamp and row.module and row.entity and row.action
        return row


def test_business_audit_coverage(client, auth):
    body = {"title": "Security acceptance document", "content": "An auditable business document.", "category": "Operations", "document_type": "Document", "updated_on": "2026-06-30"}
    r = client.post("/api/business/knowledge/records", headers=auth, json=body)
    assert r.status_code == 200, r.text
    assert event_for(r).action == "knowledge.create"
    uid = r.json()["id"]
    r = client.put(f"/api/business/knowledge/records/{uid}", headers=auth, json={**body, "title": "Updated security document"})
    assert r.status_code == 200
    assert event_for(r).action == "knowledge.update"
    r = client.post("/api/scenario-lab/preview", headers=auth, json={"kind": "price"})
    assert r.status_code == 200, r.text
    assert event_for(r).action == "simulations.execute"
    r = client.post("/api/reporting", headers=auth, json={"report_type": "sales"})
    assert r.status_code == 201, r.text
    assert event_for(r).action == "reports.generate"
    report_id = r.json()["id"]
    r = client.delete(f"/api/reporting/{report_id}", headers=auth)
    assert r.status_code == 204
    assert event_for(r).action == "reports.delete"
    r = client.post(f"/api/reporting/{report_id}/restore", headers=auth)
    assert r.status_code == 200
    assert event_for(r).action == "reports.restore"
    r = client.get("/api/admin/users")
    assert r.status_code == 401 and event_for(r).status == "denied"
    r = client.post("/api/auth/login", json={"email": "missing@nexora.demo", "password": "not-persisted-secret"})
    assert r.status_code == 401 and event_for(r).status == "failed"
    logs = client.get("/api/admin/audit?limit=100", headers=auth).json()
    assert "not-persisted-secret" not in str(logs)
    assert any(item["user_email"] for item in logs["items"])


def test_audit_failure_rolls_back_business_write(client, auth, monkeypatch):
    from backend.app import security_audit
    original = security_audit.add_security_event
    def fail(db, request, *args, **kwargs):
        if db.info.get("request") is not None:
            raise RuntimeError("simulated audit failure")
        return original(db, request, *args, **kwargs)
    monkeypatch.setattr(security_audit, "add_security_event", fail)
    # TestClient propagates server exceptions; transaction closure still rolls back.
    with pytest.raises(RuntimeError, match="simulated audit failure"):
        client.post("/api/knowledge", headers=auth, json={"title": "Must roll back", "content": "This document must never be committed."})
    with SessionLocal() as db:
        assert db.scalar(select(Document).where(Document.title == "Must roll back")) is None


def test_safe_unexpected_error(client, auth, monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.main import app
    import backend.app.admin as admin
    monkeypatch.setattr(admin, "public_user", lambda *args: (_ for _ in ()).throw(RuntimeError("private-database-password")))
    with TestClient(app, raise_server_exceptions=False) as safe_client:
        r = safe_client.get("/api/admin/users", headers=auth)
    assert r.status_code == 500
    assert r.json() == {"detail": "An unexpected server error occurred"}
    assert r.headers["cache-control"] == "no-store"
