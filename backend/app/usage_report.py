"""Weekly usage summary: private visitor counts, emailed to the team every Monday.

Totals only (how many accounts, sign-ups, people who checked in, check-ins), counted from our own
database. No tracking script, no outside analytics service, no cookies, and the email never names
or identifies anyone.

Runs from the daily reminders cron (GET /api/cron/reminders, 14:30 UTC): on Mondays it also sends
this report, once per week (the `reports` collection remembers which weeks were sent).
"""
from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app.alerts import ALERT_EMAIL
from app.database import get_db
from app.mailer import send_email


async def weekly_counts(now: datetime) -> dict:
    """Counts for the 7 days up to `now`."""
    db = get_db()
    since = now - timedelta(days=7)
    first_day = (now.date() - timedelta(days=6)).isoformat()  # check-in dates are YYYY-MM-DD
    week = {"date": {"$gte": first_day, "$lte": now.date().isoformat()}}
    return {
        "users": await db.users.count_documents({}),
        # account creation time is inside each MongoDB id, so no extra field is needed
        "new_users": await db.users.count_documents({"_id": {"$gte": ObjectId.from_datetime(since)}}),
        "active_users": len(await db.entries.distinct("user_email", week)),
        "checkins": await db.entries.count_documents(week),
        "reminders_on": await db.users.count_documents({"reminders.enabled": True}),
        "unconfirmed": await db.users.count_documents({"email_verified": False}),
    }


def report_email(c: dict, now: datetime) -> tuple[str, str, str]:
    start = (now.date() - timedelta(days=6)).strftime("%d %b")
    end = now.date().strftime("%d %b %Y")
    rows = [
        ("People who checked in", c["active_users"]),
        ("Check-ins", c["checkins"]),
        ("New sign-ups", c["new_users"]),
        ("Total accounts", c["users"]),
        ("Reminders turned on", c["reminders_on"]),
        ("Email not confirmed yet", c["unconfirmed"]),
    ]
    subject = f"[Life Companion] This week: {c['active_users']} people checked in, {c['new_users']} new"
    text = f"Life Companion, {start} – {end}\n\n" + "\n".join(f"{label}: {n}" for label, n in rows) + (
        "\n\nTotals only, from our own database. Nobody is named or tracked.\n"
    )
    cells = "".join(
        f'<tr><td style="padding:6px 16px 6px 0">{label}</td><td style="padding:6px 0;font-weight:700;text-align:right">{n}</td></tr>'
        for label, n in rows
    )
    html = f"""\
<div style="font-family:system-ui,sans-serif;font-size:15px;line-height:1.5;color:#1d2b2a;max-width:480px">
  <p><strong>Life Companion</strong>, {start} – {end}</p>
  <table style="border-collapse:collapse">{cells}</table>
  <p style="color:#4f605d;font-size:13px">Totals only, from our own database. Nobody is named or tracked.</p>
</div>"""
    return subject, text, html


async def send_weekly_report(now: datetime | None = None) -> str:
    """On Mondays, email the report once. Returns "sent", "not_monday", "already_sent" or "failed"."""
    now = now or datetime.now(timezone.utc)
    if now.weekday() != 0:
        return "not_monday"
    year, week, _ = now.isocalendar()
    key = f"weekly:{year}-W{week:02d}"
    reports = get_db().reports
    if await reports.find_one({"_id": key}):
        return "already_sent"
    if not await send_email(ALERT_EMAIL, *report_email(await weekly_counts(now), now)):
        return "failed"  # tried again by the next cron run only if it's still Monday; that's fine
    await reports.insert_one({"_id": key, "sent_at": now})
    return "sent"
