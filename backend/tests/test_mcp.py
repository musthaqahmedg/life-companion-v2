"""Tests for the MCP server at /mcp and the access-token endpoints."""
import json

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.database as database
from app.main import MAX_MCP_TOKENS, app

MCP_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
    "MCP-Protocol-Version": "2025-06-18",
}


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())


@pytest.fixture
def client():
    with TestClient(app) as c:  # `with` runs the lifespan, which starts the MCP session manager
        yield c


def login(client, email):
    r = client.post("/api/auth/signup", json={"email": email, "password": "Password1"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def make_token(client, auth, name="Laptop"):
    r = client.post("/api/mcp/tokens", headers=auth, json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def rpc(client, token, method, params=None, id_=1):
    headers = {**MCP_HEADERS, "Authorization": f"Bearer {token}"}
    body = {"jsonrpc": "2.0", "id": id_, "method": method, "params": params or {}}
    return client.post("/mcp", headers=headers, json=body)


def call_tool(client, token, name, arguments):
    r = rpc(client, token, "tools/call", {"name": name, "arguments": arguments})
    assert r.status_code == 200, r.text
    return r.json()["result"]


def test_token_lifecycle(client):
    auth = login(client, "a@example.com")
    assert client.post("/api/mcp/tokens", json={"name": "x"}).status_code == 401

    created = make_token(client, auth, "Laptop")
    assert created["token"].startswith("lc_") and created["hint"] == created["token"][-4:]

    listed = client.get("/api/mcp/tokens", headers=auth).json()["tokens"]
    assert [t["name"] for t in listed] == ["Laptop"]
    assert "token" not in listed[0] and "token_hash" not in listed[0]

    # Only a hash is stored
    stored = client.portal.call(lambda: database.get_db().mcp_tokens.find_one({}))
    assert created["token"] not in json.dumps(stored, default=str)

    for _ in range(MAX_MCP_TOKENS - 1):
        make_token(client, auth)
    assert client.post("/api/mcp/tokens", headers=auth, json={"name": "one too many"}).status_code == 409

    other = login(client, "b@example.com")
    assert client.delete(f"/api/mcp/tokens/{created['id']}", headers=other).status_code == 404
    assert client.delete("/api/mcp/tokens/not-an-id", headers=auth).status_code == 404
    assert client.delete(f"/api/mcp/tokens/{created['id']}", headers=auth).status_code == 200


def test_mcp_rejects_missing_bad_and_app_tokens(client):
    auth = login(client, "a@example.com")
    r = client.post("/mcp", headers=MCP_HEADERS, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 401 and "Bearer" in r.headers["www-authenticate"]
    assert rpc(client, "lc_made_up", "tools/list").status_code == 401
    # a normal login token is not an MCP token
    assert rpc(client, auth["Authorization"].split()[1], "tools/list").status_code == 401


def test_mcp_initialize_and_list_tools(client):
    token = make_token(client, login(client, "a@example.com"))["token"]
    r = rpc(client, token, "initialize", {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    })
    assert r.status_code == 200
    assert r.json()["result"]["serverInfo"]["name"] == "Life Companion"

    tools = rpc(client, token, "tools/list").json()["result"]["tools"]
    assert {t["name"] for t in tools} == {
        "get_checkins", "summarize_period", "compare_by_threshold", "correlate", "search_notes",
    }
    assert all(t["annotations"]["readOnlyHint"] for t in tools)


def test_mcp_tools_only_see_the_token_owners_data(client):
    alice = login(client, "alice@example.com")
    bob = login(client, "bob@example.com")
    for d, mood, sleep in [("2026-11-20", 4, 5.5), ("2026-11-21", 8, 8), ("2026-11-22", 7, 7.5)]:
        client.post("/api/entries", headers=alice, json={"date": d, "mood_score": mood, "sleep_hours": sleep, "notes": "walk" if mood > 6 else ""})
    client.post("/api/entries", headers=bob, json={"date": "2026-11-21", "mood_score": 1, "sleep_hours": 2})

    alice_token = make_token(client, alice)["token"]
    bob_token = make_token(client, bob)["token"]

    res = call_tool(client, alice_token, "compare_by_threshold",
                    {"split_by": "sleep_hours", "threshold": 7, "outcome": "mood_score"})
    assert res["isError"] is False
    data = json.loads(res["content"][0]["text"])
    assert data["at_or_above"] == {"days": 2, "avg_mood_score": 7.5}

    res = call_tool(client, alice_token, "search_notes", {"words": ["walk"]})
    assert json.loads(res["content"][0]["text"])["matches"] == 2

    res = call_tool(client, bob_token, "get_checkins", {})
    rows = json.loads(res["content"][0]["text"])["checkins"]
    assert [r["mood_score"] for r in rows] == [1]


def test_mcp_tool_errors_reach_the_model(client):
    token = make_token(client, login(client, "a@example.com"))["token"]
    res = call_tool(client, token, "get_checkins", {"start_date": "last week"})
    assert res["isError"] is True and "YYYY-MM-DD" in res["content"][0]["text"]
    res = call_tool(client, token, "correlate", {"x": "happiness", "y": "mood_score"})
    assert res["isError"] is True


def test_revoked_token_stops_working(client):
    auth = login(client, "a@example.com")
    created = make_token(client, auth)
    assert rpc(client, created["token"], "tools/list").status_code == 200
    client.delete(f"/api/mcp/tokens/{created['id']}", headers=auth)
    assert rpc(client, created["token"], "tools/list").status_code == 401
    last_used = client.get("/api/mcp/tokens", headers=auth).json()["tokens"]
    assert last_used == []
