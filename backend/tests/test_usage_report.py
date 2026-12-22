"""Weekly usage summary: totals only, sent once on Mondays from the daily cron."""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.database as database
import app.usage_report as usage_report
from app.main import app

MONDAY = datetime(2026, 12, 28, 14, 30, tzinfo=timezone.utc)
SECRET = "test-cron-secret"


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())
    monkeypatch.setenv("CRON_SECRET", SECRET)


@pytest.fixture
def sent(monkeypatch):
    emails = []

    async def fake_send(to, subject, text, html, headers=None):
        emails.append({"to": to, "subject": subject, "text": text, "html": html})
        return True

    monkeypatch.setattr(usage_report, "send_email", fake_send)
    return emails


def seed():
    db = database.get_db()

    async def go():
        old = ObjectId.from_datetime(MONDAY - timedelta(days=30))
        new = ObjectId.from_datetime(MONDAY - timedelta(days=2))
        await db.users.insert_many([
            {"_id": old, "email": "old@example.com", "reminders": {"enabled": True}},
            {"_id": new, "email": "new@example.com", "email_verified": False},
        ])
        await db.entries.insert_many([
            {"user_email": "old@example.com", "date": "2026-12-27"},
            {"user_email": "old@example.com", "date": "2026-12-28"},
            {"user_email": "new@example.com", "date": "2026-12-26"},
            {"user_email": "old@example.com", "date": "2026-12-10"},  # older than a week
        ])
    asyncio.run(go())


def test_counts_cover_the_last_seven_days():
    seed()
    c = asyncio.run(usage_report.weekly_counts(MONDAY))
    assert c == {"users": 2, "new_users": 1, "active_users": 2, "checkins": 3, "reminders_on": 1, "unconfirmed": 1}


def test_email_has_totals_and_names_nobody(sent):
    seed()
    assert asyncio.run(usage_report.send_weekly_report(MONDAY)) == "sent"
    mail = sent[0]
    assert mail["to"] == usage_report.ALERT_EMAIL
    assert "2 people checked in, 1 new" in mail["subject"]
    assert "@example.com" not in mail["text"] + mail["html"]


def test_only_on_mondays_and_once_per_week(sent):
    assert asyncio.run(usage_report.send_weekly_report(MONDAY - timedelta(days=1))) == "not_monday"
    assert asyncio.run(usage_report.send_weekly_report(MONDAY)) == "sent"
    assert asyncio.run(usage_report.send_weekly_report(MONDAY + timedelta(hours=1))) == "already_sent"
    assert asyncio.run(usage_report.send_weekly_report(MONDAY + timedelta(days=7))) == "sent"
    assert len(sent) == 2


def test_cron_still_runs_reminders_if_the_report_breaks(monkeypatch):
    async def broken(*_a, **_k):
        raise RuntimeError("db down")

    import app.main as main
    monkeypatch.setattr(main, "send_weekly_report", broken)
    r = TestClient(app).get("/api/cron/reminders", headers={"Authorization": f"Bearer {SECRET}"})
    assert r.status_code == 200
    assert r.json()["weekly_report"] == "failed" and "sent" in r.json()
