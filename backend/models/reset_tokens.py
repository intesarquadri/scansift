"""
reset_tokens.py — Password reset token management.

Tokens are stored in-memory with a 1-hour TTL.
For multi-process deployments (multiple gunicorn workers), replace the
in-memory store with a Redis-backed or DB-backed implementation.
"""
import secrets
import threading
from datetime import datetime, timezone, timedelta

_lock   = threading.Lock()
_tokens: dict[str, dict] = {}   # token -> {email, store_id, expires_at}
TOKEN_TTL_HOURS = 1


def create_reset_token(email: str, store_id: str) -> str:
    """Generate a secure reset token and store it with a 1-hour TTL."""
    token = secrets.token_urlsafe(48)
    expires = datetime.now(timezone.utc) + timedelta(hours=TOKEN_TTL_HOURS)
    with _lock:
        # Invalidate any existing tokens for this email
        _tokens.clear()  # simple approach — one active token at a time globally
        _tokens[token] = {
            "email":      email,
            "store_id":   store_id,
            "expires_at": expires,
        }
    return token


def consume_reset_token(token: str) -> dict | None:
    """
    Validate and consume a reset token.
    Returns the associated {email, store_id} dict, or None if invalid/expired.
    """
    with _lock:
        entry = _tokens.get(token)
        if not entry:
            return None
        if datetime.now(timezone.utc) > entry["expires_at"]:
            del _tokens[token]
            return None
        del _tokens[token]
        return {"email": entry["email"], "store_id": entry["store_id"]}


def purge_expired():
    """Remove all expired tokens (call periodically if needed)."""
    now = datetime.now(timezone.utc)
    with _lock:
        expired = [t for t, v in _tokens.items() if now > v["expires_at"]]
        for t in expired:
            del _tokens[t]
