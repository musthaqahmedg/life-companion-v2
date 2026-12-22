"""Daily check-in reminder emails.

Vercel Cron calls GET /api/cron/reminders once a day (see backend/vercel.json; 14:30 UTC,
about 8 PM in India). For each user who turned reminders on, we email them if they haven't
checked in yet *today in their own time zone*, at most once per day.
Every email has a one-click unsubscribe link (a signed token, no login needed).
"""
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import jwt

from app.auth import ALGORITHM, SECRET_KEY
from app.database import disable_reminders, has_entry_on, mark_reminded, users_with_reminders
from app.mailer import FRONTEND_URL, reminder_email, send_email

API_URL = os.getenv("API_URL", "https://life-companion-api.vercel.app").rstrip("/")


def valid_timezone(name: str) -> bool:
    try:
        ZoneInfo(name)
        return True
    except (ZoneInfoNotFoundError, ValueError):
        return False


def local_today(tz_name: str, now: datetime) -> str:
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        tz = timezone.utc
    return now.astimezone(tz).date().isoformat()


def unsubscribe_token(email: str) -> str:
    payload = {"sub": email, "type": "unsubscribe", "exp": datetime.now(timezone.utc) + timedelta(days=365)}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def email_from_unsubscribe_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    return payload["sub"] if payload.get("type") == "unsubscribe" and payload.get("sub") else None


async def run_reminders(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    counts = {"checked": 0, "sent": 0, "already_checked_in": 0, "already_reminded": 0, "failed": 0, "unverified": 0}
    for user in await users_with_reminders():
        counts["checked"] += 1
        email = user["email"]
        if user.get("email_verified") is False:  # only email confirmed addresses
            counts["unverified"] += 1
            continue
        today = local_today(user.get("reminders", {}).get("timezone", "UTC"), now)
        if user.get("last_reminded_on") == today:
            counts["already_reminded"] += 1
            continue
        if await has_entry_on(email, today):
            counts["already_checked_in"] += 1
            continue
        unsubscribe_link = f"{API_URL}/api/reminders/unsubscribe?token={unsubscribe_token(email)}"
        ok = await send_email(
            email,
            *reminder_email(FRONTEND_URL, unsubscribe_link),
            headers={"List-Unsubscribe": f"<{unsubscribe_link}>"},
        )
        if ok:
            await mark_reminded(email, today)
            counts["sent"] += 1
        else:
            counts["failed"] += 1
    return counts


async def unsubscribe(token: str) -> bool:
    email = email_from_unsubscribe_token(token)
    if not email:
        return False
    await disable_reminders(email)
    return True
