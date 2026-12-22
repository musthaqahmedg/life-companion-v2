"""Daily reminder settings, the cron job, and one-click unsubscribe."""
import asyncio
import re
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.database as database
import app.reminders as reminders
from app.main import app

SECRET = "test-cron-secret"
# 14:30 UTC on 9 Dec 2026 = 20:00 in India (still 9 Dec), 09:30 in New York (9 Dec), 03:30 on 10 Dec in Auckland
NOW = datetime(2026, 12, 9, 14, 30, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())
    monkeypatch.setenv("CRON_SECRET", SECRET)


@pytest.fixture
def outbox(monkeypatch):
    sent = []

    async def fake_send(to, subject, text, html, headers=None):
        sent.append({"to": to, "text": text, "headers": headers or {}})
        return True
    monkeypatch.setattr(reminders, "send_email", fake_send)
    return sent


@pytest.fixture
def client():
    return TestClient(app)


def signup(client, email):
    r = client.post("/api/auth/signup", json={"email": email, "password": "Password1"})
    # these tests are about reminders, so the address counts as confirmed (see test_verification.py)
    asyncio.run(database.get_db().users.update_one({"email": email}, {"$set": {"email_verified": True}}))
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def run(now=NOW):
    return asyncio.run(reminders.run_reminders(now))


def test_settings_default_off_and_can_be_changed(client):
    h = signup(client, "a@example.com")
    assert client.get("/api/me", headers=h).json()["reminders"]["enabled"] is False
    r = client.put("/api/me/reminders", headers=h, json={"enabled": True, "timezone": "Asia/Kolkata"})
    assert r.status_code == 200
    assert client.get("/api/me", headers=h).json()["reminders"] == {"enabled": True, "timezone": "Asia/Kolkata"}
    assert client.put("/api/me/reminders", headers=h, json={"enabled": True, "timezone": "Mars/Base"}).status_code == 422
    assert client.put("/api/me/reminders", json={"enabled": True, "timezone": "UTC"}).status_code == 401


def test_cron_needs_the_secret(client, outbox):
    assert client.get("/api/cron/reminders").status_code == 401
    assert client.get("/api/cron/reminders", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/api/cron/reminders", headers={"Authorization": f"Bearer {SECRET}"}).status_code == 200


def test_only_opted_in_users_without_todays_checkin_get_one_email(client, outbox):
    on = signup(client, "on@example.com")
    done = signup(client, "done@example.com")
    signup(client, "off@example.com")  # never turns reminders on
    for h in (on, done):
        client.put("/api/me/reminders", headers=h, json={"enabled": True, "timezone": "Asia/Kolkata"})
    client.post("/api/entries", headers=done, json={"date": "2026-12-09", "mood_score": 7, "sleep_hours": 7})

    counts = run()
    assert [m["to"] for m in outbox] == ["on@example.com"]
    assert counts["sent"] == 1 and counts["already_checked_in"] == 1 and counts["checked"] == 2

    # running again the same day sends nothing new
    run()
    assert len(outbox) == 1


def test_today_means_today_in_the_users_time_zone(client, outbox):
    h = signup(client, "nz@example.com")
    client.put("/api/me/reminders", headers=h, json={"enabled": True, "timezone": "Pacific/Auckland"})
    # They checked in on 9 Dec, but in Auckland it's already 10 Dec, so they're reminded
    client.post("/api/entries", headers=h, json={"date": "2026-12-09", "mood_score": 7, "sleep_hours": 7})
    run()
    assert len(outbox) == 1


def test_unsubscribe_link_turns_reminders_off(client, outbox):
    h = signup(client, "a@example.com")
    client.put("/api/me/reminders", headers=h, json={"enabled": True, "timezone": "Asia/Kolkata"})
    run()
    link = re.search(r"/api/reminders/unsubscribe\?token=[\w.-]+", outbox[0]["text"]).group(0)
    assert outbox[0]["headers"]["List-Unsubscribe"].startswith("<http")

    r = client.get(link)
    assert r.status_code == 200 and "reminders are off" in r.text
    assert client.get("/api/me", headers=h).json()["reminders"] == {"enabled": False, "timezone": "Asia/Kolkata"}

    assert client.get("/api/reminders/unsubscribe?token=junk").status_code == 400
    # a login token is not an unsubscribe token
    assert client.get(f"/api/reminders/unsubscribe?token={h['Authorization'][7:]}").status_code == 400


def test_failed_email_is_retried_next_run(client, monkeypatch):
    h = signup(client, "a@example.com")
    client.put("/api/me/reminders", headers=h, json={"enabled": True, "timezone": "UTC"})

    async def failing(*args, **kwargs):
        return False
    monkeypatch.setattr(reminders, "send_email", failing)
    assert run()["failed"] == 1
    assert run()["failed"] == 1  # not marked as reminded, so it tries again
