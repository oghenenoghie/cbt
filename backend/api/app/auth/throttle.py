"""Failed-login throttling.

After `login_max_failures` failures within `login_throttle_window_minutes`, that login
identifier is blocked for the rest of the window, even with the right password. A successful
login clears the counter.

Each failure is counted twice: against the identifier from that client address (the block that
matters day to day) and against the identifier from all addresses together, at a much higher
limit. So someone who only knows a school code and username can block their own address, not the
real user's, and guessing spread over many addresses still stops. This changes the trade-off in
ADR 0001, where anyone could block anyone for the window.
"""

import hashlib
from datetime import timedelta

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import LoginThrottle
from app.models.tenant import as_utc, utc_now


def throttle_key(*parts: str) -> str:
    """Hash a login identifier (already normalized), so no usernames are stored."""
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def client_address(request: Request) -> str:
    """The address the request came from, counting only the proxies we trust to report it."""
    proxies = get_settings().trusted_proxy_count
    if proxies > 0:
        hops = [h.strip() for h in request.headers.get("x-forwarded-for", "").split(",") if h.strip()]
        if len(hops) >= proxies:
            return hops[-proxies][:64]
    return request.client.host if request.client else "unknown"


def throttle_keys(request: Request, *parts: str) -> tuple[str, str]:
    """(this identifier from this address, this identifier from any address)."""
    return throttle_key(*parts, client_address(request)), throttle_key(*parts)


def _get(db: Session, key: str) -> LoginThrottle | None:
    return db.scalar(select(LoginThrottle).where(LoginThrottle.key_hash == key))


def blocked_any(db: Session, keys: tuple[str, ...]) -> bool:
    return any(is_blocked(db, key) for key in keys)


def record_failures(db: Session, keys: tuple[str, str]) -> None:
    """Count one failure against the per-address key and the any-address key."""
    settings = get_settings()
    record_failure(db, keys[0], identifier=keys[1])
    record_failure(db, keys[1], limit=settings.login_max_failures_any_address)


def clear_identifier(db: Session, identifier_key: str) -> None:
    """Lift every block on one identifier: the any-address row and each address's row."""
    clear_failures(db, identifier_key)
    for row in db.scalars(select(LoginThrottle).where(LoginThrottle.identifier_hash == identifier_key)):
        db.delete(row)


def clear_all(db: Session, keys: tuple[str, str]) -> None:
    """A successful sign-in clears this address's count and the any-address count."""
    clear_failures(db, keys[0])
    clear_failures(db, keys[1])


def is_blocked(db: Session, key: str) -> bool:
    throttle = _get(db, key)
    return (
        throttle is not None
        and throttle.blocked_until is not None
        and as_utc(throttle.blocked_until) > utc_now()
    )


def record_failure(
    db: Session, key: str, limit: int | None = None, identifier: str | None = None
) -> None:
    """Stage one failed attempt (the caller commits)."""
    settings = get_settings()
    now = utc_now()
    window = timedelta(minutes=settings.login_throttle_window_minutes)
    throttle = _get(db, key)
    if throttle is None:
        throttle = LoginThrottle(
            key_hash=key, identifier_hash=identifier, failure_count=0, window_started_at=now
        )
        db.add(throttle)
    elif as_utc(throttle.window_started_at) + window <= now:
        throttle.failure_count = 0
        throttle.window_started_at = now
        throttle.blocked_until = None
    throttle.failure_count += 1
    if throttle.failure_count >= (limit or settings.login_max_failures):
        throttle.blocked_until = now + window


def clear_failures(db: Session, key: str) -> None:
    throttle = _get(db, key)
    if throttle is not None:
        db.delete(throttle)
