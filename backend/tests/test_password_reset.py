"""Forgot-password / reset-password flow."""
import re
import time

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.database as database
import app.password_reset as password_reset
from app.main import app


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())


@pytest.fixture
def outbox(monkeypatch):
    """Capture emails instead of sending them."""
    sent = []

    async def fake_send(to, subject, text, html):
        sent.append({"to": to, "subject": subject, "text": text})
        return True
    monkeypatch.setattr(password_reset, "send_email", fake_send)
    return sent


@pytest.fixture
def client():
    return TestClient(app)


def signup(client, email="a@example.com", password="OldPassword1"):
    r = client.post("/api/auth/signup", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    return r.json()


def token_from(mail) -> str:
    return re.search(r"reset-password\?token=([\w-]+)", mail["text"]).group(1)


def forgot(client, email):
    r = client.post("/api/auth/forgot-password", json={"email": email})
    assert r.status_code == 200
    return r.json()["message"]


def test_same_answer_for_known_and_unknown_emails(client, outbox):
    signup(client)
    assert forgot(client, "a@example.com") == forgot(client, "nobody@example.com")
    assert [m["to"] for m in outbox] == ["a@example.com"]


def test_full_reset_flow(client, outbox):
    signup(client)
    forgot(client, "A@Example.com ")  # case and spaces are normalised
    token = token_from(outbox[0])

    r = client.post("/api/auth/reset-password", json={"token": token, "new_password": "NewPassword1"})
    assert r.status_code == 200
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "OldPassword1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "NewPassword1"}).status_code == 200

    # a link works only once
    again = client.post("/api/auth/reset-password", json={"token": token, "new_password": "Another123"})
    assert again.status_code == 400


def test_wrong_and_expired_links_fail(client, outbox, monkeypatch):
    signup(client)
    assert client.post("/api/auth/reset-password", json={"token": "x" * 43, "new_password": "NewPassword1"}).status_code == 400

    forgot(client, "a@example.com")
    token = token_from(outbox[0])
    real_time = time.time
    monkeypatch.setattr(password_reset.time, "time", lambda: real_time() + 31 * 60)
    assert client.post("/api/auth/reset-password", json={"token": token, "new_password": "NewPassword1"}).status_code == 400


def test_new_password_is_validated(client, outbox):
    signup(client)
    forgot(client, "a@example.com")
    r = client.post("/api/auth/reset-password", json={"token": token_from(outbox[0]), "new_password": "short"})
    assert r.status_code == 422


def test_a_new_link_cancels_older_ones_after_use(client, outbox):
    signup(client)
    forgot(client, "a@example.com")
    forgot(client, "a@example.com")
    first, second = token_from(outbox[0]), token_from(outbox[1])
    assert client.post("/api/auth/reset-password", json={"token": second, "new_password": "NewPassword1"}).status_code == 200
    assert client.post("/api/auth/reset-password", json={"token": first, "new_password": "Hijack12345"}).status_code == 400


def test_rate_limit(client, outbox):
    signup(client)
    for _ in range(5):
        forgot(client, "a@example.com")
    assert len(outbox) == password_reset.MAX_RESETS_PER_HOUR


def test_reset_signs_out_old_sessions(client, outbox):
    old = signup(client)
    time.sleep(1.1)  # token times are in whole seconds
    forgot(client, "a@example.com")
    client.post("/api/auth/reset-password", json={"token": token_from(outbox[0]), "new_password": "NewPassword1"})

    r = client.post("/api/auth/refresh", json={"refresh_token": old["refresh_token"]})
    assert r.status_code == 401

    time.sleep(1.1)
    fresh = client.post("/api/auth/login", json={"email": "a@example.com", "password": "NewPassword1"}).json()
    assert client.post("/api/auth/refresh", json={"refresh_token": fresh["refresh_token"]}).status_code == 200


def test_reset_only_touches_its_own_account(client, outbox):
    signup(client, "alice@example.com")
    signup(client, "bob@example.com", "BobPassword1")
    forgot(client, "alice@example.com")
    client.post("/api/auth/reset-password", json={"token": token_from(outbox[0]), "new_password": "NewPassword1"})
    assert client.post("/api/auth/login", json={"email": "bob@example.com", "password": "BobPassword1"}).status_code == 200


def test_account_deletion_removes_reset_links(client, outbox):
    tokens = signup(client)
    forgot(client, "a@example.com")
    h = {"Authorization": f"Bearer {tokens['access_token']}"}
    r = client.request("DELETE", "/api/me", headers=h, json={"password": "OldPassword1"})
    assert r.json()["removed"]["password_resets"] == 1


def test_email_failure_never_breaks_the_request(client, monkeypatch):
    import app.mailer as mailer
    monkeypatch.setattr(mailer, "GMAIL_APP_PASSWORD", "")
    monkeypatch.setattr(password_reset, "send_email", mailer.send_email)
    signup(client)
    assert client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).status_code == 200
