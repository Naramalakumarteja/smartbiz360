from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from pwdlib import PasswordHash
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import User, Role

passwords = PasswordHash.recommended()
# Use the same password verification path for unknown accounts to reduce
# account-enumeration timing differences. This is not a valid user password.
DUMMY_PASSWORD_HASH = passwords.hash("smartbiz360-invalid-login-sentinel")
bearer = HTTPBearer(auto_error=False)

MODULES = [
    "dashboard",
    "sales",
    "customers",
    "finance",
    "hr",
    "marketing",
    "digital-marketing",
    "operations",
    "supply-chain",
    "strategy",
    "leadership",
    "knowledge",
    "compliance",
    "forecasting",
    "simulations",
    "copilot",
    "reports",
]
PERMISSIONS = {r: MODULES for r in ["ADMIN", "EXECUTIVE", "ANALYST"]}
# Copy the list: do not modify the list shared with EXECUTIVE/ANALYST.
PERMISSIONS["ADMIN"] = [*PERMISSIONS["ADMIN"], "admin"]
for role, modules in {
    "FINANCE_MANAGER": ["finance", "compliance"],
    "HR_MANAGER": ["hr", "leadership"],
    "MARKETING_MANAGER": ["marketing", "digital-marketing", "customers"],
    "OPERATIONS_MANAGER": ["operations", "sales"],
    "SUPPLY_CHAIN_MANAGER": ["supply-chain", "operations"],
}.items():
    PERMISSIONS[role] = ["dashboard", "knowledge", *modules]

ISSUER = "smartbiz360"
AUDIENCE = "smartbiz360-web"
ACCESS_TOKEN_MINUTES = 30


def token(user):
    """Create a short-lived JWT bound to this application and user session version."""
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user.id),
            "iat": now,
            "exp": now + timedelta(minutes=ACCESS_TOKEN_MINUTES),
            "iss": ISSUER,
            "aud": AUDIENCE,
            "jti": str(uuid4()),
            "ver": int(user.token_version),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )


def current_user(
    request: Request,
    cred: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    """Validate signature, expiry, issuer, audience, active status, and revocation version."""
    if cred is None or not cred.credentials:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = jwt.decode(
            cred.credentials,
            settings.jwt_secret,
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={
                "require": ["sub", "iat", "exp", "iss", "aud", "jti", "ver"]
            },
        )
        user_id = int(payload["sub"])
        if not 0 < user_id <= 2147483647:
            raise ValueError("Invalid user identifier")
        token_version = payload["ver"]
        if isinstance(token_version, bool) or not isinstance(token_version, int):
            raise ValueError("Invalid session version")
        user = db.get(User, user_id)
        if (
            user is None
            or not user.active
            or token_version != user.token_version
        ):
            raise ValueError("Inactive or revoked session")
        request.state.actor_id = user.id
        return user
    except (jwt.PyJWTError, ValueError, TypeError, KeyError, OverflowError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired session",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


def role_name(db, user):
    role = db.get(Role, user.role_id)
    if role is None:
        raise HTTPException(status_code=403, detail="User role is not configured")
    return role.name


def require(db, user, module):
    """Enforce module permissions server-side for every protected endpoint."""
    allowed = PERMISSIONS.get(role_name(db, user), [])
    if not user.active or module not in allowed:
        raise HTTPException(status_code=403, detail="Your role cannot access this module")
