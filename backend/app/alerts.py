"""Error alerts: email the team when the API hits an unexpected error (a 500).

Free and private: uses the existing Gmail sender (mailer.py), no outside error service.
  ALERT_EMAIL   where alerts go (default: Life Companion's own address)

What an alert contains: the error type, a short message with email addresses removed, the route,
and the code locations (file, line, function) where it happened. Never request bodies, journal
content, passwords, tokens or variable values.

The same error (same type, route and code location) sends at most one email per hour; repeats in
between are counted and the count is included in the next email. Reporting must never break the
app: every failure here is caught and logged.
"""
import asyncio
import hashlib
import os
import re
import traceback
from datetime import datetime, timedelta, timezone
from html import escape

from app.database import get_db
from app.mailer import GMAIL_ADDRESS, send_email

ALERT_EMAIL = os.getenv("ALERT_EMAIL", GMAIL_ADDRESS)
ALERT_EVERY = timedelta(hours=1)
SEND_TIMEOUT_SECONDS = 10
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


def scrub(text: str, limit: int = 300) -> str:
    """Remove email addresses and cut long messages, so no personal details reach the alert."""
    text = EMAIL_RE.sub("[email]", text or "")
    return text if len(text) <= limit else text[:limit] + "…"


def _frames(exc: BaseException) -> list[str]:
    """Code locations only (no variable values), innermost last, our own code preferred."""
    frames = traceback.extract_tb(exc.__traceback__)
    ours = [f for f in frames if "/app/" in f.filename.replace("\\", "/")] or frames
    return [f"{os.path.basename(f.filename)}:{f.lineno} in {f.name}" for f in ours[-6:]]


def signature(exc: BaseException, route: str) -> str:
    frames = _frames(exc)
    key = f"{type(exc).__name__}|{route}|{frames[-1] if frames else ''}"
    return hashlib.sha256(key.encode()).hexdigest()[:24]


async def _should_send(sig: str, now: datetime) -> tuple[bool, int]:
    """Record this error; returns (send now?, how many repeats were held back since the last email)."""
    alerts = get_db().error_alerts
    doc = await alerts.find_one({"_id": sig})
    last = doc and doc.get("last_sent")
    if last and last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    if last and now - last < ALERT_EVERY:
        await alerts.update_one({"_id": sig}, {"$inc": {"held": 1}})
        return False, 0
    held = (doc or {}).get("held", 0)
    await alerts.update_one({"_id": sig}, {"$set": {"last_sent": now, "held": 0}}, upsert=True)
    return True, held


def alert_email(exc: BaseException, route: str, held: int, when: datetime) -> tuple[str, str, str]:
    name = type(exc).__name__
    message = scrub(str(exc))
    frames = _frames(exc)
    subject = f"[Life Companion] Error: {name} on {route}"
    repeats = f"\nIt also happened {held} more time(s) since the last alert.\n" if held else ""
    text = (
        f"The API hit an unexpected error and the user saw a 500.\n\n"
        f"When:  {when:%Y-%m-%d %H:%M} UTC\nWhere: {route}\nError: {name}: {message}\n{repeats}\n"
        "Code path (innermost last):\n" + "\n".join(f"  {f}" for f in frames) + "\n\n"
        "Full logs: Vercel → life-companion-api → Logs.\n"
        "The same error won't email again for an hour.\n"
    )
    html = f"""\
<div style="font-family:system-ui,sans-serif;font-size:15px;line-height:1.5;color:#1d2b2a;max-width:560px">
  <p>The API hit an unexpected error and the user saw a 500.</p>
  <p><strong>When:</strong> {when:%Y-%m-%d %H:%M} UTC<br><strong>Where:</strong> {escape(route)}<br>
  <strong>Error:</strong> {escape(name)}: {escape(message)}</p>
  {f"<p>It also happened {held} more time(s) since the last alert.</p>" if held else ""}
  <pre style="background:#e3eeea;padding:10px;border-radius:6px;font-size:13px;white-space:pre-wrap">{escape(chr(10).join(frames))}</pre>
  <p style="color:#4f605d;font-size:13px">Full logs: Vercel → life-companion-api → Logs. The same error won't email again for an hour.</p>
</div>"""
    return subject, text, html


async def report_error(exc: BaseException, route: str) -> bool:
    """Email an alert for this error unless the same one was sent within the hour. Never raises."""
    try:
        now = datetime.now(timezone.utc)
        send, held = await _should_send(signature(exc, route), now)
        if not send:
            return False
        subject, text, html = alert_email(exc, route, held, now)
        return await asyncio.wait_for(send_email(ALERT_EMAIL, subject, text, html), SEND_TIMEOUT_SECONDS)
    except Exception as alert_exc:  # the database or email being down must not make things worse
        print(f"Error alert not sent: {alert_exc!r}")
        return False
