"""Daily cap on Claude calls per user, so one account can't run up the API bill.

Only calls that would actually reach Claude are counted. When the cap is hit,
the AI features keep working with their built-in answers.
"""
import os
from datetime import datetime, timezone

from app.database import get_ai_usage, increment_ai_usage

AI_DAILY_LIMIT = int(os.getenv("AI_DAILY_LIMIT", "20"))


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


async def claim_ai_call(user_email: str) -> bool:
    """Count one Claude call for today. False means the user is over today's limit."""
    return await increment_ai_usage(user_email, _today()) <= AI_DAILY_LIMIT


async def usage_today(user_email: str) -> dict:
    used = await get_ai_usage(user_email, _today())
    return {"used": min(used, AI_DAILY_LIMIT), "limit": AI_DAILY_LIMIT}
