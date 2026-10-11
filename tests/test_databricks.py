import pytest
from fastapi import HTTPException

from backend.app.databricks import _decrypt_secret, _encrypt_secret, _normalize_workspace_url


def test_workspace_url_normalization_accepts_supported_databricks_domains():
    assert _normalize_workspace_url("https://adb-123.4.azuredatabricks.net/") == "adb-123.4.azuredatabricks.net"
    assert _normalize_workspace_url("https://dbc-123.cloud.databricks.com") == "dbc-123.cloud.databricks.com"


@pytest.mark.parametrize("url", [
    "http://adb-123.azuredatabricks.net",
    "https://localhost",
    "https://127.0.0.1",
    "https://example.com",
    "https://user:pass@dbc-123.cloud.databricks.com",
    "https://dbc-123.cloud.databricks.com/path",
])
def test_workspace_url_validation_rejects_unsafe_urls(url):
    with pytest.raises(HTTPException):
        _normalize_workspace_url(url)


def test_oauth_secret_is_encrypted_at_rest_and_round_trips():
    secret = "sample-client-secret-value"
    encrypted = _encrypt_secret(secret)
    assert secret.encode() not in encrypted
    assert _decrypt_secret(encrypted) == secret


def test_databricks_connection_requires_authentication(client):
    assert client.get("/api/integrations/databricks").status_code == 401


def test_databricks_connection_is_private_and_never_returns_secret(client, auth):
    import os

    secret = "synthetic-oauth-secret-not-real"
    payload = {
        "workspace_url": "https://adb-123.4.azuredatabricks.net",
        "http_path": "/sql/1.0/warehouses/testwarehouse123",
        "catalog": "main",
        "schema_name": "default",
        "client_id": "service-principal-client-id",
        "client_secret": secret,
    }
    saved = client.put("/api/integrations/databricks", headers=auth, json=payload)
    assert saved.status_code == 200, saved.text
    assert secret not in saved.text
    own_connection = client.get("/api/integrations/databricks", headers=auth).json()
    assert own_connection["configured"] is True
    assert "client_secret" not in own_connection
    assert "encrypted_client_secret" not in own_connection

    other_login = client.post(
        "/api/auth/login",
        json={"email": "hr_manager@nexora.demo", "password": os.environ["SEED_PASSWORD"]},
    )
    assert other_login.status_code == 200
    other_headers = {"Authorization": "Bearer " + other_login.json()["access_token"]}
    assert client.get("/api/integrations/databricks", headers=other_headers).json() == {"configured": False}

    deleted = client.delete("/api/integrations/databricks", headers=auth)
    assert deleted.status_code == 200
    assert client.get("/api/integrations/databricks", headers=auth).json() == {"configured": False}
