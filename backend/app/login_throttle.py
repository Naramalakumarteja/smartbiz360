"""Login-failure throttling with optional shared Redis/Valkey storage."""
from __future__ import annotations

import hashlib
import hmac
import math
import threading
import time

from fastapi import HTTPException

from .config import settings


class LoginThrottle:
    def __init__(self, *, redis_url: str | None = None, max_failures: int = 8, window_seconds: int = 900):
        self.redis_url = settings.redis_url if redis_url is None else redis_url
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._local: dict[str, tuple[int, float]] = {}
        self._redis_client = None

    def key_for(self, email: str, client_host: str | None) -> str:
        identity = f"{(client_host or 'unknown').strip()}\0{email.strip().lower()}"
        digest = hmac.new(
            settings.jwt_secret.encode("utf-8"),
            identity.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return f"smartbiz360:login-failure:{digest}"

    def _redis(self):
        if not self.redis_url:
            return None
        if self._redis_client is None:
            from redis import Redis
            self._redis_client = Redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
                health_check_interval=30,
            )
        return self._redis_client

    @staticmethod
    def _unavailable() -> HTTPException:
        return HTTPException(
            status_code=503,
            detail="Login protection is temporarily unavailable. Please try again shortly.",
            headers={"Retry-After": "30"},
        )

    def enforce(self, key: str) -> None:
        client = self._redis()
        if client is not None:
            try:
                count = int(client.get(key) or 0)
                if count >= self.max_failures:
                    ttl = int(client.ttl(key))
                    retry_after = max(1, ttl if ttl > 0 else self.window_seconds)
                    raise HTTPException(
                        status_code=429,
                        detail="Too many failed login attempts. Try again later.",
                        headers={"Retry-After": str(retry_after)},
                    )
                return
            except HTTPException:
                raise
            except Exception:
                raise self._unavailable() from None

        now = time.monotonic()
        with self._lock:
            entry = self._local.get(key)
            if entry is None or entry[1] <= now:
                self._local.pop(key, None)
                return
            count, expires_at = entry
            if count >= self.max_failures:
                retry_after = max(1, math.ceil(expires_at - now))
                raise HTTPException(
                    status_code=429,
                    detail="Too many failed login attempts. Try again later.",
                    headers={"Retry-After": str(retry_after)},
                )

    def record_failure(self, key: str) -> None:
        client = self._redis()
        if client is not None:
            try:
                pipe = client.pipeline()
                pipe.incr(key)
                pipe.expire(key, self.window_seconds)
                pipe.execute()
                return
            except Exception:
                raise self._unavailable() from None

        now = time.monotonic()
        with self._lock:
            count, expires_at = self._local.get(key, (0, now + self.window_seconds))
            if expires_at <= now:
                count, expires_at = 0, now + self.window_seconds
            self._local[key] = (count + 1, expires_at)
            if len(self._local) > 10_000:
                self._local = {
                    item_key: item
                    for item_key, item in self._local.items()
                    if item[1] > now
                }

    def clear(self, key: str) -> None:
        client = self._redis()
        if client is not None:
            try:
                client.delete(key)
                return
            except Exception:
                raise self._unavailable() from None
        with self._lock:
            self._local.pop(key, None)


login_throttle = LoginThrottle()
