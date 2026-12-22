"""Email verification: confirm that a new account's email address belongs to the person.

At sign-up we email a "Confirm my email" link (a signed token, valid 3 days, no database record).
The app works before confirming, but reminder emails only go to confirmed addresses, and the
dashboard shows a banner with a "Resend" button (at most 3 emails per hour per account).

Accounts created before this feature have no `email_verified` field and count as confirmed.
"""
from datetime import datetime, timedelta, timezone

import jwt

from app.auth import ALGORITHM, SECRET_KEY
from app.database import get_db, get_user_by_email
from app.mailer import FRONTEND_URL, send_email, verify_email

LINK_DAYS = 3
MAX_SENDS_PER_HOUR = 3


def is_verified(user: dict | None) -> bool:
    return bool(user) and user.get("email_verified", True) is not False


def verification_token(email: str) -> str:
    payload = {"sub": email, "type": "verify_email", "exp": datetime.now(timezone.utc) + timedelta(days=LINK_DAYS)}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def email_from_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    return payload["sub"] if payload.get("type") == "verify_email" and payload.get("sub") else None


async def send_verification(email: str) -> str:
    """Email a confirmation link. Returns "sent", "already", "limited" or "failed". Never raises."""
    user = await get_user_by_email(email)
    if not user:
        return "failed"
    if is_verified(user):
        return "already"
    now = datetime.now(timezone.utc).timestamp()
    recent = [t for t in user.get("verify_sent", []) if now - t < 3600]
    if len(recent) >= MAX_SENDS_PER_HOUR:
        return "limited"
    link = f"{FRONTEND_URL}/verify-email?token={verification_token(email)}"
    if not await send_email(email, *verify_email(link, LINK_DAYS)):
        return "failed"
    await get_db().users.update_one({"email": email}, {"$set": {"verify_sent": recent + [now]}})
    return "sent"


async def confirm_email(token: str) -> bool:
    """Mark the account confirmed. Using the same link again is fine."""
    email = email_from_token(token)
    if not email or not await get_user_by_email(email):
        return False
    await get_db().users.update_one(
        {"email": email},
        {"$set": {"email_verified": True, "email_verified_at": datetime.now(timezone.utc)}, "$unset": {"verify_sent": ""}},
    )
    return True
