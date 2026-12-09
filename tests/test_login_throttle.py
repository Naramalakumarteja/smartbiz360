import pytest
from fastapi import HTTPException

from backend.app.login_throttle import LoginThrottle


def test_login_throttle_blocks_after_configured_failures():
    limiter = LoginThrottle(redis_url="", max_failures=2, window_seconds=60)
    key = limiter.key_for("Admin@Example.com", "203.0.113.10")

    limiter.enforce(key)
    limiter.record_failure(key)
    limiter.enforce(key)
    limiter.record_failure(key)

    with pytest.raises(HTTPException) as caught:
        limiter.enforce(key)

    assert caught.value.status_code == 429
    assert caught.value.headers["Retry-After"]


def test_login_throttle_is_scoped_to_email_and_client():
    limiter = LoginThrottle(redis_url="", max_failures=1, window_seconds=60)
    first = limiter.key_for("admin@example.com", "203.0.113.10")
    other_email = limiter.key_for("other@example.com", "203.0.113.10")
    other_client = limiter.key_for("admin@example.com", "203.0.113.11")

    limiter.record_failure(first)

    limiter.enforce(other_email)
    limiter.enforce(other_client)


def test_successful_login_clears_the_failure_counter():
    limiter = LoginThrottle(redis_url="", max_failures=1, window_seconds=60)
    key = limiter.key_for("admin@example.com", "203.0.113.10")

    limiter.record_failure(key)
    limiter.clear(key)
    limiter.enforce(key)
