"""Users' weekly summary emails: setting, Monday sending, contents, once a week, unsubscribe."""
import asyncio
import re
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.database as database
import app.weekly_summary as weekly
from app.main import app

MONDAY = datetime(2026, 12, 28, 14, 30, tzinfo=timezone.utc)  # summarises Mon 21 – Sun 27 Dec


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())


@pytest.fixture
def outbox(monkeypatch):
    sent = []

    async def fake_send(to, subject, text, html, headers=None):
        sent.append({"to": to, "subject": subject, "text": text, "html": html, "headers": headers or {}})
        return True
    monkeypatch.setattr(weekly, "send_email", fake_send)
    return sent


@pytest.fixture
def client():
    return TestClient(app)


def signup(client, email, verified=True):
    r = client.post("/api/auth/signup", json={"email": email, "password": "Password1"})
    asyncio.run(database.get_db().users.update_one({"email": email}, {"$set": {"email_verified": verified}}))
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def checkin(client, h, day, mood=7, sleep=7, exercise=20):
    r = client.post("/api/entries", headers=h, json={
        "date": day, "mood_score": mood, "sleep_hours": sleep, "exercise_minutes": exercise})
    assert r.status_code == 200, r.text


def run(now=MONDAY):
    return asyncio.run(weekly.send_weekly_summaries(now))


def test_setting_defaults_off_and_needs_login(client):
    h = signup(client, "a@example.com")
    assert client.get("/api/me", headers=h).json()["weekly_summary"] is False
    assert client.put("/api/me/weekly-summary", json={"enabled": True}).status_code == 401
    assert client.put("/api/me/weekly-summary", headers=h, json={"enabled": True}).json() == {"weekly_summary": True}
    assert client.get("/api/me", headers=h).json()["weekly_summary"] is True
    assert client.get("/api/me/export", headers=h).json()["account"]["weekly_summary"] is True


def test_only_mondays(client, outbox):
    h = signup(client, "a@example.com")
    client.put("/api/me/weekly-summary", headers=h, json={"enabled": True})
    checkin(client, h, "2026-12-22")
    assert run(datetime(2026, 12, 29, 14, 30, tzinfo=timezone.utc))["skipped"] == "not Monday"
    assert outbox == []


def test_sends_summary_with_comparison_once_per_week(client, outbox):
    h = signup(client, "a@example.com")
    client.put("/api/me/name", headers=h, json={"name": "Asha"})
    client.put("/api/me/weekly-summary", headers=h, json={"enabled": True})
    checkin(client, h, "2026-12-15", mood=5, sleep=6, exercise=10)   # week before
    checkin(client, h, "2026-12-22", mood=6, sleep=7, exercise=20)   # Tuesday
    checkin(client, h, "2026-12-26", mood=8, sleep=8, exercise=40)   # Saturday
    checkin(client, h, "2026-12-28", mood=1, sleep=1, exercise=0)    # this week: not counted

    counts = run()
    assert counts["sent"] == 1
    [mail] = outbox
    assert mail["to"] == "a@example.com"
    assert mail["subject"] == "Your week on Life Companion: 2 check-ins, mood 7"
    text = mail["text"]
    assert "Hi Asha," in text and "21 Dec – 27 Dec" in text
    assert "2 of 7 days" in text
    assert "7/10 (+2 vs last week)" in text
    assert "7.5 h (+1.5 h vs last week)" in text
    assert "60 min (+50 min vs last week)" in text
    assert "Saturday (mood 8)" in text
    assert "/api/weekly/unsubscribe?token=" in text and "List-Unsubscribe" in mail["headers"]

    assert run()["already_sent"] == 1  # same week again: nothing new
    assert len(outbox) == 1


def test_skips_off_unverified_and_empty_weeks(client, outbox):
    off = signup(client, "off@example.com")
    checkin(client, off, "2026-12-22")
    unverified = signup(client, "new@example.com", verified=False)
    client.put("/api/me/weekly-summary", headers=unverified, json={"enabled": True})
    checkin(client, unverified, "2026-12-22")
    quiet = signup(client, "quiet@example.com")
    client.put("/api/me/weekly-summary", headers=quiet, json={"enabled": True})

    counts = run()
    assert counts["sent"] == 0 and counts["unverified"] == 1 and counts["no_checkins"] == 1
    assert outbox == []


def test_summary_only_uses_my_own_entries(client, outbox):
    a = signup(client, "a@example.com")
    b = signup(client, "b@example.com")
    client.put("/api/me/weekly-summary", headers=a, json={"enabled": True})
    checkin(client, a, "2026-12-22", mood=9)
    checkin(client, b, "2026-12-23", mood=2)
    run()
    [mail] = outbox
    assert "1 of 7 days" in mail["text"] and "9/10" in mail["text"]


def test_one_click_unsubscribe(client, outbox):
    h = signup(client, "a@example.com")
    client.put("/api/me/weekly-summary", headers=h, json={"enabled": True})
    checkin(client, h, "2026-12-22")
    run()
    token = re.search(r"token=([\w.\-]+)", outbox[0]["text"]).group(1)
    r = client.get(f"/api/weekly/unsubscribe?token={token}")
    assert r.status_code == 200 and "weekly summary is off" in r.text
    assert client.get("/api/me", headers=h).json()["weekly_summary"] is False
    assert client.get("/api/weekly/unsubscribe?token=nonsense").status_code == 400


def test_reminder_unsubscribe_token_cannot_turn_off_weekly(client):
    import app.reminders as reminders
    h = signup(client, "a@example.com")
    client.put("/api/me/weekly-summary", headers=h, json={"enabled": True})
    token = reminders.unsubscribe_token("a@example.com")
    assert client.get(f"/api/weekly/unsubscribe?token={token}").status_code == 400
    assert client.get("/api/me", headers=h).json()["weekly_summary"] is True
