"""Error alerts: an unexpected error emails the team once per hour, with no personal details."""
import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.alerts as alerts
import app.database as database
from app.main import app


@app.get("/api/_test/boom/{day}")
async def _boom(day: str):
    raise RuntimeError(f"lookup failed for someone@example.com on {day}")


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())


@pytest.fixture
def sent(monkeypatch):
    emails = []

    async def fake_send(to, subject, text, html, headers=None):
        emails.append({"to": to, "subject": subject, "text": text, "html": html})
        return True

    monkeypatch.setattr(alerts, "send_email", fake_send)
    return emails


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


def test_unexpected_error_returns_plain_500_and_emails_once(client, sent):
    r = client.get("/api/_test/boom/2026-12-20")
    assert r.status_code == 500
    assert r.json() == {"detail": "Something went wrong on our side. Please try again."}
    assert len(sent) == 1
    mail = sent[0]
    assert mail["to"] == alerts.ALERT_EMAIL
    assert "RuntimeError" in mail["subject"] and "/api/_test/boom/{day}" in mail["subject"]
    # no personal details: the email address is scrubbed and the route pattern is used, not the value
    assert "someone@example.com" not in mail["text"] + mail["html"]
    assert "[email]" in mail["text"]
    assert "test_alerts.py" in mail["text"]  # the code location is included

    # the same error again within the hour: no second email, but it's counted
    client.get("/api/_test/boom/2026-12-21")
    assert len(sent) == 1


def test_repeat_after_an_hour_reports_held_count(client, sent, monkeypatch):
    client.get("/api/_test/boom/a")
    client.get("/api/_test/boom/b")
    monkeypatch.setattr(alerts, "ALERT_EVERY", alerts.timedelta(0))
    client.get("/api/_test/boom/c")
    assert len(sent) == 2
    assert "1 more time(s)" in sent[1]["text"]


def test_alert_failure_never_breaks_the_response(client, monkeypatch):
    async def broken_send(*_args, **_kwargs):
        raise OSError("smtp down")

    monkeypatch.setattr(alerts, "send_email", broken_send)
    assert client.get("/api/_test/boom/x").status_code == 500


def test_planned_errors_do_not_alert(client, sent):
    assert client.get("/api/entries").status_code == 401  # not logged in: expected, not an alert
    assert sent == []
