"""Forgot-password flow.

1. POST /api/auth/forgot-password {email}: if the account exists, email a one-time link.
   The response is the same either way, so nobody can use it to check which emails are registered.
2. POST /api/auth/reset-password {token, new_password}: set the new password.

Links expire after RESET_MINUTES, work once, and only a SHA-256 hash of the token is stored.
After a reset, refresh tokens issued earlier stop working (see the /api/auth/refresh route).
"""
import hashlib
import secrets
import time

from app.auth import hash_password
from app.database import count_recent_resets, get_user_by_email, save_password_reset, set_password, use_password_reset
from app.mailer import FRONTEND_URL, reset_email, send_email

RESET_MINUTES = 30
MAX_RESETS_PER_HOUR = 3


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def request_reset(email: str) -> None:
    user = await get_user_by_email(email)
    if not user:
        return
    now = time.time()
    if await count_recent_resets(email, now - 3600) >= MAX_RESETS_PER_HOUR:
        return  # quietly stop email floods; the response looks the same
    token = secrets.token_urlsafe(32)
    await save_password_reset({
        "user_email": email,
        "token_hash": _hash(token),
        "created_at": now,
        "expires_at": now + RESET_MINUTES * 60,
        "used": False,
    })
    link = f"{FRONTEND_URL}/reset-password?token={token}"
    await send_email(email, *reset_email(link, RESET_MINUTES))


async def complete_reset(token: str, new_password: str) -> bool:
    now = time.time()
    reset = await use_password_reset(_hash(token), now)
    if not reset:
        return False
    await set_password(reset["user_email"], hash_password(new_password), changed_at=int(now))
    return True
