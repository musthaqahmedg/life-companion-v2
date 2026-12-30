"""Weekly summary emails for users who opt in ("Email me a summary of my week").

Runs from the daily reminders cron (GET /api/cron/reminders, 14:30 UTC): on Mondays it emails
each opted-in, confirmed user a short summary of the past 7 days (Monday to Sunday) and how it
compares with the week before. No AI call, so it's free and works without any AI key.

At most once per ISO week per user (`last_weekly_sent` on the user document). Users with no
check-ins that week get nothing. Every email has a one-click unsubscribe link (a signed token).
"""
from datetime import date, datetime, timedelta, timezone

import jwt

from app.auth import ALGORITHM, SECRET_KEY
from app.database import get_db
from app.mailer import FRONTEND_URL, send_email
from app.reminders import API_URL

TOKEN_TYPE = "unsubscribe_weekly"


def week_key(day: date) -> str:
    year, week, _ = day.isocalendar()
    return f"{year}-W{week:02d}"


def last_week(now: datetime) -> tuple[date, date]:
    """The Monday-to-Sunday week before the week that `now` falls in."""
    this_monday = now.date() - timedelta(days=now.weekday())
    start = this_monday - timedelta(days=7)
    return start, start + timedelta(days=6)


def unsubscribe_token(email: str) -> str:
    payload = {"sub": email, "type": TOKEN_TYPE, "exp": datetime.now(timezone.utc) + timedelta(days=365)}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def email_from_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    return payload["sub"] if payload.get("type") == TOKEN_TYPE and payload.get("sub") else None


async def set_weekly_summary(email: str, enabled: bool) -> None:
    await get_db().users.update_one({"email": email}, {"$set": {"weekly_summary": enabled}})


async def unsubscribe(token: str) -> bool:
    email = email_from_token(token)
    if not email:
        return False
    await set_weekly_summary(email, False)
    return True


async def _entries_between(email: str, start: date, end: date) -> list[dict]:
    cursor = get_db().entries.find(
        {"user_email": email, "date": {"$gte": start.isoformat(), "$lte": end.isoformat()}},
        {"_id": 0, "date": 1, "mood_score": 1, "sleep_hours": 1, "exercise_minutes": 1},
    )
    return await cursor.to_list(length=None)


def summarize(entries: list[dict]) -> dict | None:
    if not entries:
        return None
    n = len(entries)
    best = max(entries, key=lambda e: (e.get("mood_score", 0), e["date"]))
    return {
        "count": n,
        "avg_mood": round(sum(e.get("mood_score", 0) for e in entries) / n, 1),
        "avg_sleep": round(sum(e.get("sleep_hours", 0) for e in entries) / n, 1),
        "exercise": sum(e.get("exercise_minutes", 0) or 0 for e in entries),
        "best_day": date.fromisoformat(best["date"]).strftime("%A"),
        "best_mood": best.get("mood_score", 0),
    }


def _change(now_value: float, before: float | None, unit: str = "") -> str:
    if before is None:
        return ""
    diff = round(now_value - before, 1)
    if diff == 0:
        return " (same as last week)"
    sign = "+" if diff > 0 else "−"
    return f" ({sign}{abs(diff):g}{unit} vs last week)"


def summary_email(week: dict, prev: dict | None, start: date, end: date, name: str,
                  app_link: str, unsubscribe_link: str) -> tuple[str, str, str]:
    span = f"{start.strftime('%d %b')} – {end.strftime('%d %b')}"
    hello = f"Hi {name}," if name else "Hi,"
    rows = [
        ("Check-ins", f"{week['count']} of 7 days"),
        ("Average mood", f"{week['avg_mood']:g}/10{_change(week['avg_mood'], prev and prev['avg_mood'])}"),
        ("Average sleep", f"{week['avg_sleep']:g} h{_change(week['avg_sleep'], prev and prev['avg_sleep'], ' h')}"),
        ("Exercise", f"{week['exercise']} min{_change(week['exercise'], prev and prev['exercise'], ' min')}"),
        ("Best day", f"{week['best_day']} (mood {week['best_mood']})"),
    ]
    subject = f"Your week on Life Companion: {week['count']} check-in{'s' if week['count'] != 1 else ''}, mood {week['avg_mood']:g}"
    text = (
        f"{hello}\n\nHere's your week, {span}:\n\n"
        + "\n".join(f"{label}: {value}" for label, value in rows)
        + f"\n\nSee your trends: {app_link}\n\n"
        f"Don't want these emails? Turn them off: {unsubscribe_link}\n"
    )
    def cell(value: str) -> str:
        main, _, change = value.partition(" (")
        extra = f' <span style="font-weight:400;color:#4f605d;font-size:14px">({change}</span>' if change else ""
        return f"{main}{extra}"

    cells = "".join(
        f'<tr><td style="padding:6px 16px 6px 0;color:#4f605d;vertical-align:top">{label}</td>'
        f'<td style="padding:6px 0;font-weight:700">{cell(value)}</td></tr>'
        for label, value in rows
    )
    html = f"""\
<div style="font-family:system-ui,sans-serif;font-size:16px;line-height:1.5;color:#1d2b2a;max-width:480px">
  <p>{hello}</p>
  <p>Here's your week on <strong>Life Companion</strong>, {span}:</p>
  <table style="border-collapse:collapse">{cells}</table>
  <p><a href="{app_link}" style="display:inline-block;background:#2f6f62;color:#fff;padding:12px 20px;border-radius:6px;text-decoration:none;font-weight:700">See your trends</a></p>
  <p style="color:#4f605d;font-size:13px">You're getting this because you turned on the weekly summary.
  <a href="{unsubscribe_link}" style="color:#4f605d">Turn it off</a>.</p>
</div>"""
    return subject, text, html


async def send_weekly_summaries(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    counts = {"checked": 0, "sent": 0, "no_checkins": 0, "already_sent": 0, "unverified": 0, "failed": 0}
    if now.weekday() != 0:  # Mondays only
        return {**counts, "skipped": "not Monday"}
    start, end = last_week(now)
    key = week_key(start)
    users = await get_db().users.find(
        {"weekly_summary": True},
        {"email": 1, "display_name": 1, "email_verified": 1, "last_weekly_sent": 1},
    ).to_list(length=None)
    for user in users:
        counts["checked"] += 1
        email = user["email"]
        if user.get("email_verified") is False:
            counts["unverified"] += 1
            continue
        if user.get("last_weekly_sent") == key:
            counts["already_sent"] += 1
            continue
        week = summarize(await _entries_between(email, start, end))
        if not week:
            counts["no_checkins"] += 1
            continue
        prev = summarize(await _entries_between(email, start - timedelta(days=7), start - timedelta(days=1)))
        link = f"{API_URL}/api/weekly/unsubscribe?token={unsubscribe_token(email)}"
        ok = await send_email(
            email,
            *summary_email(week, prev, start, end, user.get("display_name") or "", FRONTEND_URL, link),
            headers={"List-Unsubscribe": f"<{link}>"},
        )
        if ok:
            await get_db().users.update_one({"email": email}, {"$set": {"last_weekly_sent": key}})
            counts["sent"] += 1
        else:
            counts["failed"] += 1
    return counts
