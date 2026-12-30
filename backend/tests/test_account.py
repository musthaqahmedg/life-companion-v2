"""Account deletion and the daily AI limit."""
import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.agent as agent
import app.database as database
import app.insights as insights
import app.limits as limits
from app.main import app


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())
    monkeypatch.setattr(insights, "ANTHROPIC_API_KEY", None)
    monkeypatch.setattr(agent, "ANTHROPIC_API_KEY", None)


@pytest.fixture
def client():
    return TestClient(app)


def signup(client, email, password="Password1"):
    r = client.post("/api/auth/signup", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def checkin(client, h, day="2026-12-01", mood=7):
    r = client.post("/api/entries", headers=h, json={"date": day, "mood_score": mood, "sleep_hours": 7})
    assert r.status_code == 200, r.text


# ---------- account deletion ----------

def test_delete_account_needs_login_and_correct_password(client):
    h = signup(client, "a@example.com")
    assert client.request("DELETE", "/api/me", json={"password": "Password1"}).status_code == 401
    assert client.request("DELETE", "/api/me", headers=h, json={"password": "wrong-pass"}).status_code == 403
    # nothing was deleted
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "Password1"}).status_code == 200


def test_delete_account_removes_everything_for_that_user_only(client):
    alice = signup(client, "alice@example.com")
    bob = signup(client, "bob@example.com")
    checkin(client, alice, "2026-12-01")
    checkin(client, alice, "2026-12-02")
    checkin(client, bob, "2026-12-01")
    assert client.post("/api/mcp/tokens", headers=alice, json={"name": "laptop"}).status_code == 201
    assert client.post("/api/mcp/tokens", headers=bob, json={"name": "phone"}).status_code == 201

    r = client.request("DELETE", "/api/me", headers=alice, json={"password": "Password1"})
    assert r.status_code == 200
    assert r.json()["removed"] == {"entries": 2, "mcp_tokens": 1, "ai_usage": 0, "password_resets": 0, "login_failures": 0, "users": 1}

    # Alice can't log in and her data is gone
    assert client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Password1"}).status_code == 401
    assert client.get("/api/entries", headers=alice).json()["entries"] == []

    # Bob is untouched
    assert len(client.get("/api/entries", headers=bob).json()["entries"]) == 1
    assert len(client.get("/api/mcp/tokens", headers=bob).json()["tokens"]) == 1

    # the email can be registered again from scratch
    signup(client, "alice@example.com")


# ---------- daily AI limit ----------

def test_no_api_key_means_nothing_is_counted(client):
    h = signup(client, "a@example.com")
    checkin(client, h)
    for _ in range(3):
        r = client.post("/api/insights", headers=h).json()
        assert r["source"] == "built-in" and "limit_reached" not in r
    assert client.get("/api/me", headers=h).json()["ai_usage"]["used"] == 0


def test_insights_fall_back_once_the_daily_limit_is_used(client, monkeypatch):
    monkeypatch.setattr(limits, "AI_DAILY_LIMIT", 2)
    monkeypatch.setattr(insights, "ANTHROPIC_API_KEY", "test-key")
    calls = []

    async def fake_claude(entries):
        calls.append(1)
        return {"summary": "from claude", "highlights": [], "suggestion": ""}
    monkeypatch.setattr(insights, "claude_insight", fake_claude)

    alice = signup(client, "alice@example.com")
    bob = signup(client, "bob@example.com")
    checkin(client, alice)
    checkin(client, bob)

    assert [client.post("/api/insights", headers=alice).json()["source"] for _ in range(2)] == ["claude", "claude"]
    third = client.post("/api/insights", headers=alice).json()
    assert third["source"] == "built-in" and third["limit_reached"] is True and "limit" in third["note"]
    assert len(calls) == 2
    assert client.get("/api/me", headers=alice).json()["ai_usage"] == {"used": 2, "limit": 2}

    # the limit is per user
    assert client.post("/api/insights", headers=bob).json()["source"] == "claude"


def test_ask_respects_the_daily_limit(client, monkeypatch):
    monkeypatch.setattr(limits, "AI_DAILY_LIMIT", 1)
    monkeypatch.setattr(agent, "ANTHROPIC_API_KEY", "test-key")

    async def fake_claude(question, history, tools):
        return {"answer": "from claude", "steps": []}
    monkeypatch.setattr(agent, "claude_answer", fake_claude)

    h = signup(client, "a@example.com")
    checkin(client, h)
    first = client.post("/api/ask", headers=h, json={"question": "How did I sleep?"}).json()
    second = client.post("/api/ask", headers=h, json={"question": "How did I sleep?"}).json()
    assert first["source"] == "claude"
    assert second["source"] == "built-in" and second["limit_reached"] is True and second["answer"]


def test_display_name_set_trimmed_cleared_and_private_to_the_user():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)

    def auth(email):
        r = client.post("/api/auth/signup", json={"email": email, "password": "Password1"})
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    a, b = auth("name-a@example.com"), auth("name-b@example.com")
    assert client.get("/api/me", headers=a).json()["name"] == ""
    assert client.put("/api/me/name", headers=a, json={"name": "  Musthaq   Ahmed "}).json() == {"name": "Musthaq Ahmed"}
    assert client.get("/api/me", headers=a).json()["name"] == "Musthaq Ahmed"
    assert client.get("/api/me", headers=b).json()["name"] == ""  # only your own account changes
    assert client.put("/api/me/name", headers=a, json={"name": "x" * 41}).status_code == 422
    client.put("/api/me/name", headers=a, json={"name": ""})
    assert client.get("/api/me", headers=a).json()["name"] == ""


# ---------- download my data ----------

def test_export_needs_login(client):
    assert client.get("/api/me/export").status_code == 401


def test_export_has_only_my_data_and_no_secrets(client):
    alice = signup(client, "alice@example.com")
    bob = signup(client, "bob@example.com")
    client.put("/api/me/name", headers=alice, json={"name": "Alice"})
    checkin(client, alice, "2026-12-02", mood=8)
    checkin(client, alice, "2026-12-01", mood=6)
    checkin(client, bob, "2026-12-01", mood=3)

    r = client.get("/api/me/export", headers=alice)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["account"]["email"] == "alice@example.com"
    assert data["account"]["name"] == "Alice"
    assert data["entry_count"] == 2
    assert [e["date"] for e in data["entries"]] == ["2026-12-01", "2026-12-02"]  # oldest first
    assert [e["mood_score"] for e in data["entries"]] == [6, 8]
    text = r.text
    assert "bob@example.com" not in text
    for secret in ("password", "user_email", "_id", "token"):
        assert secret not in text
