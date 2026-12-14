"""Pre-launch hardening: login attempt limits, browser origins, database rules, secret key."""
import asyncio
import importlib

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.database as database
from app.main import app


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())


@pytest.fixture
def client():
    return TestClient(app)


def signup(client, email, password="Password1"):
    assert client.post("/api/auth/signup", json={"email": email, "password": password}).status_code == 201


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password}).status_code


def test_login_locks_after_five_wrong_passwords(client):
    signup(client, "a@example.com")
    assert [login(client, "a@example.com", "WrongPass1") for _ in range(5)] == [401] * 5
    # even the right password is refused while locked
    assert login(client, "a@example.com", "Password1") == 429
    # other people aren't affected
    signup(client, "b@example.com")
    assert login(client, "b@example.com", "Password1") == 200


def test_lock_expires(client, monkeypatch):
    import app.main as main
    signup(client, "a@example.com")
    for _ in range(5):
        login(client, "a@example.com", "WrongPass1")
    real = main.time.time
    monkeypatch.setattr(main.time, "time", lambda: real() + 16 * 60)
    assert login(client, "a@example.com", "Password1") == 200


def test_successful_login_resets_the_count(client):
    signup(client, "a@example.com")
    for _ in range(4):
        login(client, "a@example.com", "WrongPass1")
    assert login(client, "a@example.com", "Password1") == 200
    for _ in range(4):
        login(client, "a@example.com", "WrongPass1")
    assert login(client, "a@example.com", "Password1") == 200


def test_unknown_emails_are_limited_the_same_way(client):
    # so the limit can't be used to tell which emails are registered
    assert [login(client, "ghost@example.com", "Whatever1") for _ in range(6)] == [401] * 5 + [429]


def test_only_our_web_app_may_call_from_a_browser(client):
    def allowed(origin):
        r = client.options("/api/entries", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
        return r.headers.get("access-control-allow-origin") == origin
    assert allowed("https://life-companion-web.vercel.app")
    assert allowed("https://life-companion-web-git-feature-x-team.vercel.app")
    assert allowed("http://localhost:5173")
    assert not allowed("https://evil.example.com")
    assert not allowed("https://life-companion-web.vercel.app.evil.com")


def test_database_rules_block_duplicate_accounts():
    asyncio.run(database.ensure_indexes())

    async def two_users():
        await database.save_user({"email": "a@example.com", "password": "x"})
        await database.save_user({"email": "a@example.com", "password": "y"})
    with pytest.raises(Exception):
        asyncio.run(two_users())


def test_deployed_app_refuses_to_start_without_secret_key(monkeypatch):
    import app.auth as auth
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    with pytest.raises(RuntimeError):
        importlib.reload(auth)
    monkeypatch.delenv("VERCEL")
    importlib.reload(auth)  # back to normal for other tests


def test_entry_rule_only_covers_owned_entries(monkeypatch):
    """Very early test entries have no owner; the one-per-day rule must skip them.
    (mongomock ignores partial indexes, so check what we ask MongoDB for.)"""
    calls = []

    async def scenario():
        db = database.get_db()
        real = type(db.entries).create_index

        async def spy(self, keys, **opts):
            calls.append((self.name, keys, opts))
            return await real(self, keys, **opts)
        monkeypatch.setattr(type(db.entries), "create_index", spy)
        await database.ensure_indexes()
    asyncio.run(scenario())
    entries = [c for c in calls if c[0] == "entries"][0]
    assert entries[2]["unique"] is True
    assert entries[2]["partialFilterExpression"] == {"user_email": {"$type": "string"}}
