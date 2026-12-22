"""Email verification: new accounts confirm their address; old accounts count as confirmed."""
import asyncio
import re
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.database as database
import app.reminders as reminders
import app.verification as verification
from app.main import app


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())


@pytest.fixture
def sent(monkeypatch):
    emails = []

    async def fake_send(to, subject, text, html, headers=None):
        emails.append({"to": to, "subject": subject, "text": text})
        return True

    monkeypatch.setattr(verification, "send_email", fake_send)
    monkeypatch.setattr(reminders, "send_email", fake_send)
    return emails


@pytest.fixture
def client():
    return TestClient(app)


def signup(client, email="new@example.com"):
    r = client.post("/api/auth/signup", json={"email": email, "password": "Password1"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def token_from(mail):
    return re.search(r"token=([\w.-]+)", mail["text"]).group(1)


def test_signup_sends_link_and_confirming_marks_verified(client, sent):
    auth = signup(client)
    assert len(sent) == 1 and sent[0]["to"] == "new@example.com"
    assert "/verify-email?token=" in sent[0]["text"]
    assert client.get("/api/me", headers=auth).json()["email_verified"] is False

    r = client.post("/api/auth/verify-email", json={"token": token_from(sent[0])})
    assert r.status_code == 200
    assert client.get("/api/me", headers=auth).json()["email_verified"] is True
    # the same link again is fine
    assert client.post("/api/auth/verify-email", json={"token": token_from(sent[0])}).status_code == 200


def test_bad_or_wrong_type_tokens_are_refused(client, sent):
    auth = signup(client)
    assert client.post("/api/auth/verify-email", json={"token": "x" * 40}).status_code == 400
    # a login token can't be used as a confirmation link
    access = auth["Authorization"].split()[1]
    assert client.post("/api/auth/verify-email", json={"token": access}).status_code == 400
    assert client.get("/api/me", headers=auth).json()["email_verified"] is False


def test_resend_is_limited_to_three_per_hour(client, sent):
    auth = signup(client)  # first email at sign-up
    assert client.post("/api/me/resend-verification", headers=auth).status_code == 200
    assert client.post("/api/me/resend-verification", headers=auth).status_code == 200
    assert client.post("/api/me/resend-verification", headers=auth).status_code == 429
    assert len(sent) == 3


def test_resend_after_confirming_sends_nothing(client, sent):
    auth = signup(client)
    client.post("/api/auth/verify-email", json={"token": token_from(sent[0])})
    r = client.post("/api/me/resend-verification", headers=auth)
    assert r.status_code == 200 and "already" in r.json()["message"]
    assert len(sent) == 1


def test_accounts_from_before_this_feature_count_as_confirmed(client):
    asyncio.run(database.get_db().users.insert_one({"email": "old@example.com", "password": "x"}))
    assert verification.is_verified(asyncio.run(database.get_user_by_email("old@example.com")))


def test_reminders_skip_unconfirmed_addresses(client, sent):
    auth = signup(client)
    client.put("/api/me/reminders", headers=auth, json={"enabled": True, "timezone": "Asia/Kolkata"})
    sent.clear()
    counts = asyncio.run(reminders.run_reminders(datetime(2026, 12, 22, 14, 30, tzinfo=timezone.utc)))
    assert counts["unverified"] == 1 and counts["sent"] == 0 and sent == []
