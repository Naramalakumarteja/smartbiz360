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
