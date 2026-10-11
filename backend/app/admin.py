"""Administrator-only user management, system overview, and audit history."""

import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import PERMISSIONS, current_user, passwords, require
from .db import get_db
from .models import Customer, GeneratedReport, Order, Role, SecurityEvent, User
from .security_audit import add_security_event

router = APIRouter(prefix="/api/admin", tags=["Administration"])


def admin_user(db: Session = Depends(get_db), user: User = Depends(current_user)) -> User:
    require(db, user, "admin")
    return user


class UserInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=150)
    role: str = Field(min_length=1, max_length=40)
    active: bool = True

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address")
        return value


class CreateUser(UserInput):
    password: str = Field(min_length=12, max_length=128)


class ResetPassword(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=12, max_length=128)


def get_role(db: Session, name: str) -> Role:
    if name not in PERMISSIONS:
        raise HTTPException(status_code=422, detail="Unknown role")
    role = db.scalar(select(Role).where(Role.name == name))
    if role is None:
        raise HTTPException(status_code=422, detail="Role is not configured in the database")
    return role


def public_user(db: Session, user: User) -> dict:
    role = db.get(Role, user.role_id)
    return {
        "id": user.id,
        "email": user.email,
        "role": role.name if role else "UNKNOWN",
        "active": bool(user.active),
    }


def commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email address already exists") from None


@router.get("/overview")
def overview(db: Session = Depends(get_db), actor: User = Depends(admin_user)):
    db.execute(text("SELECT 1"))
    recent = select(func.count(SecurityEvent.id)).where(
        SecurityEvent.timestamp >= datetime.now(timezone.utc) - timedelta(hours=24)
    )
    return {
        "health": "Database reachable",
        "database": db.bind.dialect.name,
        "users": db.scalar(select(func.count(User.id))) or 0,
        "active_users": db.scalar(
            select(func.count(User.id)).where(User.active.is_(True))
        ) or 0,
        "roles": db.scalar(select(func.count(Role.id))) or 0,
        "orders": db.scalar(select(func.count(Order.id))) or 0,
        "customers": db.scalar(select(func.count(Customer.id))) or 0,
        "reports": db.scalar(select(func.count(GeneratedReport.id))) or 0,
        "audit_events": db.scalar(select(func.count(SecurityEvent.id))) or 0,
        "activity_last_24h": db.scalar(recent) or 0,
        "failed_last_24h": db.scalar(recent.where(SecurityEvent.status == "failed")) or 0,
        "denied_last_24h": db.scalar(recent.where(SecurityEvent.status == "denied")) or 0,
    }


@router.get("/roles")
def roles(actor: User = Depends(admin_user)):
    return [{"name": name, "modules": list(modules)} for name, modules in PERMISSIONS.items()]


@router.get("/users")
def list_users(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: User = Depends(admin_user),
):
    total = db.scalar(select(func.count(User.id))) or 0
    users = db.scalars(select(User).order_by(User.id).offset(offset).limit(limit)).all()
    return {"total": total, "items": [public_user(db, item) for item in users]}


@router.post("/users", status_code=201)
def create_user(
    body: CreateUser,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(admin_user),
):
    role = get_role(db, body.role)
    user = User(
        email=body.email,
        role_id=role.id,
        password_hash=passwords.hash(body.password),
        active=body.active,
        token_version=0,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email address already exists") from None
    add_security_event(db, request, "admin.user.create", "admin", f"user:{user.id}")
    commit_or_conflict(db)
    return public_user(db, user)


@router.put("/users/{user_id}")
def update_user(
    user_id: int,
    body: UserInput,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(admin_user),
):
    role = get_role(db, body.role)
    admin_role = get_role(db, "ADMIN")

    # Lock active administrator rows on PostgreSQL while checking the last-admin rule.
    active_admins = db.scalars(
        select(User)
        .where(User.role_id == admin_role.id, User.active.is_(True))
        .order_by(User.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    user = db.scalar(select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    removes_active_admin = (
        user.active
        and user.role_id == admin_role.id
        and (role.id != admin_role.id or not body.active)
    )
    if removes_active_admin and len(active_admins) <= 1:
        raise HTTPException(
            status_code=409,
            detail="Cannot deactivate or demote the last active administrator",
        )

    security_changed = (
        user.email != body.email or user.role_id != role.id or user.active != body.active
    )
    user.email = body.email
    user.role_id = role.id
    user.active = body.active
    if security_changed:
        user.token_version += 1

    add_security_event(db, request, "admin.user.update", "admin", f"user:{user_id}")
    commit_or_conflict(db)
    return public_user(db, user)


@router.post("/users/{user_id}/reset-password")
def reset_password(
    user_id: int,
    body: ResetPassword,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(admin_user),
):
    user = db.scalar(select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.password_hash = passwords.hash(body.password)
    user.token_version += 1
    add_security_event(
        db, request, "admin.user.password_reset", "admin", f"user:{user_id}"
    )
    db.commit()
    return {"message": "Password reset; existing sessions revoked"}


@router.get("/audit")
def audit_events(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: str | None = Query(None, pattern="^(success|failed|denied)$"),
    db: Session = Depends(get_db),
    actor: User = Depends(admin_user),
):
    query = select(SecurityEvent)
    if status:
        query = query.where(SecurityEvent.status == status)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(
        query.order_by(SecurityEvent.timestamp.desc(), SecurityEvent.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    actors = dict(db.execute(select(User.id, User.email).where(
        User.id.in_([item.user_id for item in rows if item.user_id is not None])
    )).all())
    return {
        "total": total,
        "items": [
            {
                "id": item.id,
                "timestamp": item.timestamp,
                "user_id": item.user_id,
                "user_email": actors.get(item.user_id),
                "action": item.action,
                "module": item.module,
                "entity": item.entity,
                "status": item.status,
                "request_id": item.request_id,
            }
            for item in rows
        ],
    }
