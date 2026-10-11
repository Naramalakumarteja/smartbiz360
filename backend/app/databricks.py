"""Per-account Databricks SQL connections with encrypted credentials and constrained read-only previews."""
import base64
import hashlib
import hmac
import ipaddress
import re
from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import urlsplit

from cryptography.fernet import Fernet, InvalidToken
from databricks import sql
from databricks.sdk.core import Config, oauth_service_principal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import current_user
from .config import settings
from .db import get_db
from .models import DatabricksConnection, User

router = APIRouter(prefix="/api/integrations/databricks", tags=["integrations"])
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_HTTP_PATH = re.compile(r"^/sql/1\.0/(?:warehouses|endpoints)/[A-Za-z0-9_-]{1,160}$")
MAX_TABLES = 250
PREVIEW_ROWS = 50


class DatabricksConnectionInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    workspace_url: str = Field(min_length=12, max_length=500)
    http_path: str = Field(min_length=1, max_length=300)
    catalog: str = Field(default="main", min_length=1, max_length=128)
    schema_name: str = Field(default="default", min_length=1, max_length=128)
    client_id: str = Field(min_length=3, max_length=255)
    client_secret: str | None = Field(default=None, max_length=2048)


def _normalize_workspace_url(value: str) -> str:
    try:
        parsed = urlsplit(value.strip())
        host = (parsed.hostname or "").lower().rstrip(".")
        if (
            parsed.scheme.lower() != "https" or not host or parsed.username or parsed.password
            or parsed.port is not None or parsed.path not in ("", "/")
            or parsed.query or parsed.fragment
        ):
            raise ValueError
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError
        if not (host.endswith(".databricks.com") or host.endswith(".azuredatabricks.net")):
            raise ValueError
        return host
    except Exception:
        raise HTTPException(status_code=422, detail="Enter a valid HTTPS Databricks workspace URL.") from None


def _validate_config(body: DatabricksConnectionInput) -> str:
    host = _normalize_workspace_url(body.workspace_url)
    if not _HTTP_PATH.fullmatch(body.http_path):
        raise HTTPException(status_code=422, detail="Enter the SQL warehouse HTTP Path from Databricks.")
    if not _IDENTIFIER.fullmatch(body.catalog) or not _IDENTIFIER.fullmatch(body.schema_name):
        raise HTTPException(status_code=422, detail="Catalog and schema must use letters, numbers, and underscores.")
    return host


def _fernet() -> Fernet:
    # Purpose-separated key derivation using the server-only JWT secret keeps the credential key off the database.
    key = hmac.new(settings.jwt_secret.encode("utf-8"), b"smartbiz360:databricks-credential-encryption:v1", hashlib.sha256).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def _encrypt_secret(value: str) -> bytes:
    return _fernet().encrypt(value.encode("utf-8"))


def _decrypt_secret(value: bytes) -> str:
    try:
        return _fernet().decrypt(value).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError):
        raise HTTPException(status_code=503, detail="The saved Databricks credential cannot be decrypted. Remove and reconnect this workspace.") from None


def _public_connection(row: DatabricksConnection) -> dict:
    return {
        "configured": True,
        "workspace_url": f"https://{row.workspace_host}",
        "http_path": row.http_path,
        "catalog": row.catalog,
        "schema_name": row.schema_name,
        "client_id": row.client_id,
        "status": row.connection_status,
        "last_tested_at": row.last_tested_at.isoformat() if row.last_tested_at else None,
    }


def _owned_connection(db: Session, user: User) -> DatabricksConnection | None:
    return db.scalar(select(DatabricksConnection).where(DatabricksConnection.user_id == user.id))


def _open_connection(row: DatabricksConnection):
    secret = _decrypt_secret(row.encrypted_client_secret)

    def credential_provider():
        config = Config(host=f"https://{row.workspace_host}", client_id=row.client_id, client_secret=secret)
        return oauth_service_principal(config)

    return sql.connect(
        server_hostname=row.workspace_host,
        http_path=row.http_path,
        credentials_provider=credential_provider,
        user_agent_entry="NexoraRetailIntelligence",
    )


def _quote_identifier(value: str) -> str:
    return "`" + value.replace("`", "``") + "`"


def _require_connection(db: Session, user: User) -> DatabricksConnection:
    row = _owned_connection(db, user)
    if row is None:
        raise HTTPException(status_code=404, detail="No Databricks workspace is configured for this account.")
    return row


def _read_table_names(row: DatabricksConnection) -> list[str]:
    statement = f"SHOW TABLES IN {_quote_identifier(row.catalog)}.{_quote_identifier(row.schema_name)}"
    with _open_connection(row) as remote:
        cursor = remote.cursor()
        try:
            cursor.execute(statement)
            values = cursor.fetchmany(MAX_TABLES + 1)
        finally:
            cursor.close()
    return [str(value[1]) for value in values[:MAX_TABLES] if len(value) > 1]


def _safe_value(value):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            pass
    return str(value)


@router.get("")
def get_databricks_connection(db: Session = Depends(get_db), user: User = Depends(current_user)):
    row = _owned_connection(db, user)
    return _public_connection(row) if row else {"configured": False}


@router.put("")
def save_databricks_connection(
    body: DatabricksConnectionInput,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    host = _validate_config(body)
    row = _owned_connection(db, user)
    secret = body.client_secret.strip() if body.client_secret else None
    if row is None and not secret:
        raise HTTPException(status_code=422, detail="A service-principal OAuth secret is required for a new connection.")
    if secret and len(secret) < 8:
        raise HTTPException(status_code=422, detail="The OAuth secret is too short to be valid.")
    now = datetime.now(timezone.utc)
    if row is None:
        row = DatabricksConnection(
            user_id=user.id, workspace_host=host, http_path=body.http_path,
            catalog=body.catalog, schema_name=body.schema_name, client_id=body.client_id,
            encrypted_client_secret=_encrypt_secret(secret), connection_status="not_tested",
            created_at=now, updated_at=now,
        )
        db.add(row)
    else:
        row.workspace_host = host
        row.http_path = body.http_path
        row.catalog = body.catalog
        row.schema_name = body.schema_name
        row.client_id = body.client_id
        if secret:
            row.encrypted_client_secret = _encrypt_secret(secret)
        row.connection_status = "not_tested"
        row.last_tested_at = None
        row.updated_at = now
    db.commit()
    db.refresh(row)
    return _public_connection(row)


@router.delete("")
def delete_databricks_connection(db: Session = Depends(get_db), user: User = Depends(current_user)):
    row = _owned_connection(db, user)
    if row is not None:
        db.delete(row)
        db.commit()
    return {"configured": False}


@router.post("/test")
def test_databricks_connection(db: Session = Depends(get_db), user: User = Depends(current_user)):
    row = _require_connection(db, user)
    try:
        with _open_connection(row) as remote:
            cursor = remote.cursor()
            try:
                cursor.execute("SELECT 1")
                result = cursor.fetchone()
                if not result or result[0] != 1:
                    raise RuntimeError("Unexpected connection test result")
            finally:
                cursor.close()
    except Exception:
        row.connection_status = "failed"
        row.updated_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=502, detail="Databricks could not verify this connection. Check the workspace URL, warehouse HTTP Path, service-principal OAuth credentials, warehouse access, and SELECT permissions.") from None
    row.connection_status = "connected"
    row.last_tested_at = datetime.now(timezone.utc)
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return _public_connection(row)


@router.get("/tables")
def list_databricks_tables(db: Session = Depends(get_db), user: User = Depends(current_user)):
    row = _require_connection(db, user)
    if row.connection_status != "connected":
        raise HTTPException(status_code=409, detail="Test the Databricks connection before browsing tables.")
    try:
        names = _read_table_names(row)
    except Exception:
        raise HTTPException(status_code=502, detail="Could not list tables in the configured catalog and schema.") from None
    return {"tables": names, "limit": MAX_TABLES, "truncated": len(names) == MAX_TABLES}


@router.get("/tables/{table_name}/preview")
def preview_databricks_table(table_name: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    row = _require_connection(db, user)
    if row.connection_status != "connected":
        raise HTTPException(status_code=409, detail="Test the Databricks connection before previewing data.")
    try:
        allowed = _read_table_names(row)
        if table_name not in allowed:
            raise HTTPException(status_code=404, detail="Table not found in the configured schema.")
        statement = f"SELECT * FROM {_quote_identifier(row.catalog)}.{_quote_identifier(row.schema_name)}.{_quote_identifier(table_name)} LIMIT {PREVIEW_ROWS}"
        with _open_connection(row) as remote:
            cursor = remote.cursor()
            try:
                cursor.execute(statement)
                columns = [str(column[0]) for column in (cursor.description or [])]
                rows = [
                    {columns[i]: _safe_value(value) for i, value in enumerate(values)}
                    for values in cursor.fetchmany(PREVIEW_ROWS)
                ]
            finally:
                cursor.close()
        return {"table": table_name, "columns": columns, "rows": rows, "limit": PREVIEW_ROWS}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=502, detail="Could not preview this table. Check SELECT permissions and the table schema.") from None
