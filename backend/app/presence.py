"""Authenticated online presence and profile-avatar endpoints."""
import base64
import binascii
import re
from datetime import datetime, timedelta, timezone
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from PIL import Image, ImageOps, UnidentifiedImageError

from .auth import current_user
from .db import get_db
from .models import Role, User, UserPresence

router = APIRouter(prefix="/api/presence", tags=["presence"])

AVATAR_PRESETS = {
    "mint-fox", "violet-panda", "coral-cat", "blue-robot",
    "golden-tiger", "sky-axolotl", "rose-unicorn", "teal-octopus",
}
ONLINE_WINDOW_SECONDS = 75
MAX_UPLOAD_BYTES = 512 * 1024
MAX_IMAGE_PIXELS = 20_000_000
DATA_URL_RE = re.compile(r"^data:image/(png|jpeg|webp);base64,", re.IGNORECASE)


class AvatarUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    avatar_key: str = Field(default="mint-fox", min_length=1, max_length=40)
    image_data: str | None = Field(default=None, max_length=1_000_000)


@router.post("/heartbeat")
def heartbeat(
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """Record that this authenticated account is active in the workspace."""
    now = datetime.now(timezone.utc)
    row = db.get(UserPresence, user.id)
    if row is None:
        db.add(UserPresence(user_id=user.id, last_seen_at=now))
        try:
            db.commit()
        except IntegrityError:
            # Two tabs may send their first heartbeat simultaneously.
            db.rollback()
            row = db.get(UserPresence, user.id)
            if row is None:
                raise HTTPException(503, "Presence temporarily unavailable") from None
            row.last_seen_at = now
            db.commit()
    else:
        row.last_seen_at = now
        db.commit()
    return {"ok": True, "last_seen_at": now.isoformat()}


@router.get("/online")
def online_users(
    db: Session = Depends(get_db),
    _user: User = Depends(current_user),
):
    """List only active accounts that sent a heartbeat within the last 75 seconds."""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=ONLINE_WINDOW_SECONDS)
    rows = db.execute(
        select(User, Role.name, UserPresence.last_seen_at)
        .join(UserPresence, UserPresence.user_id == User.id)
        .join(Role, Role.id == User.role_id)
        .where(User.active.is_(True), UserPresence.last_seen_at >= cutoff)
        .order_by(User.email.asc())
    ).all()
    people = [
        {
            "id": person.id,
            "email": person.email,
            "role": assigned_role,
            "avatar_key": person.avatar_key if person.avatar_key in AVATAR_PRESETS else "mint-fox",
            "has_custom_avatar": person.avatar_data is not None,
            "avatar_updated_at": person.avatar_updated_at.isoformat() if person.avatar_updated_at else "",
        }
        for person, assigned_role, _last_seen in rows
    ]
    return {"count": len(people), "users": people}


@router.put("/avatar")
def update_avatar(
    body: AvatarUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if body.avatar_key not in AVATAR_PRESETS:
        raise HTTPException(422, "Choose one of the available avatar presets")

    now = datetime.now(timezone.utc)
    if body.image_data is None:
        user.avatar_key = body.avatar_key
        user.avatar_data = None
        user.avatar_mime_type = None
        user.avatar_updated_at = now
        db.commit()
        return {"avatar_key": user.avatar_key, "has_custom_avatar": False, "avatar_updated_at": now.isoformat()}

    match = DATA_URL_RE.match(body.image_data)
    if match is None:
        raise HTTPException(422, "Upload a PNG, JPEG, or WebP image")
    try:
        raw = base64.b64decode(body.image_data.split(",", 1)[1], validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(422, "The uploaded image could not be read") from None
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Please choose an image smaller than 512 KB after compression")

    try:
        with Image.open(BytesIO(raw)) as source:
            if source.format not in {"PNG", "JPEG", "WEBP"}:
                raise HTTPException(422, "Upload a PNG, JPEG, or WebP image")
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise HTTPException(413, "The image dimensions are too large")
            source.load()
            image = ImageOps.fit(
                source.convert("RGBA"),
                (160, 160),
                method=Image.Resampling.LANCZOS,
            )
            output = BytesIO()
            image.save(output, format="WEBP", quality=80, method=4)
            optimized = output.getvalue()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Upload a valid PNG, JPEG, or WebP image") from None

    user.avatar_key = body.avatar_key
    user.avatar_data = optimized
    user.avatar_mime_type = "image/webp"
    user.avatar_updated_at = now
    db.commit()
    return {"avatar_key": user.avatar_key, "has_custom_avatar": True, "avatar_updated_at": now.isoformat()}


@router.get("/avatar/{user_id}")
def read_avatar(
    user_id: int,
    db: Session = Depends(get_db),
    _actor: User = Depends(current_user),
):
    """Serve profile photos only to signed-in users."""
    person = db.get(User, user_id)
    if person is None or not person.active or person.avatar_data is None:
        raise HTTPException(404, "No custom profile photo")
    return Response(
        content=person.avatar_data,
        media_type=person.avatar_mime_type or "image/webp",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
