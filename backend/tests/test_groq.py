"""Groq as the AI provider (used when there's no Claude key). Groq itself is faked here."""
import json

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.agent as agent
import app.database as database
import app.insights as insights
import app.limits as limits
import app.llm_groq as llm_groq
from app.main import app


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())
    monkeypatch.setattr(agent, "ANTHROPIC_API_KEY", None)
    monkeypatch.setattr(insights, "ANTHROPIC_API_KEY", None)
    monkeypatch.setattr(llm_groq, "GROQ_API_KEY", "gsk_test")


@pytest.fixture
def client():
    return TestClient(app)


def login(client, email="a@example.com"):
    r = client.post("/api/auth/signup", json={"email": email, "password": "Password1"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    for day, mood, sleep in [("2026-12-08", 5, 6), ("2026-12-09", 8, 8), ("2026-12-10", 7, 7.5)]:
        client.post("/api/entries", headers=h, json={"date": day, "mood_score": mood, "sleep_hours": sleep})
    return h


def test_tools_are_converted_to_openai_format():
    out = llm_groq.to_openai_tools(agent.TOOLS)
    assert out[0]["type"] == "function"
    assert out[0]["function"]["name"] == agent.TOOLS[0]["name"]
    assert out[0]["function"]["parameters"] == agent.TOOLS[0]["input_schema"]


def test_ask_uses_groq_tools_and_only_sees_own_data(client, monkeypatch):
    seen = []

    async def fake_chat(messages, tools=None, tool_choice=None, json_mode=False, max_tokens=1200):
        seen.append(messages)
        if not any(m["role"] == "tool" for m in messages):
            name = agent.TOOLS[0]["name"]
            return {"content": None, "tool_calls": [{"id": "c1", "type": "function",
                    "function": {"name": name, "arguments": "{}"}}]}
        return {"content": "Your mood is higher after 7+ hours of sleep."}
    monkeypatch.setattr(llm_groq, "chat", fake_chat)

    h = login(client)
    login(client, "other@example.com")  # someone else's data must never appear
    r = client.post("/api/ask", headers=h, json={"question": "Does sleep affect my mood?"}).json()
    assert r["source"] == "groq"
    assert r["answer"].startswith("Your mood is higher")
    assert r["steps"][0]["tool"] == agent.TOOLS[0]["name"]
    tool_msg = next(m for m in seen[-1] if m["role"] == "tool")
    assert "other@example.com" not in tool_msg["content"]


def test_insight_uses_groq_json(client, monkeypatch):
    async def fake_chat(messages, tools=None, tool_choice=None, json_mode=False, max_tokens=1200):
        assert json_mode
        return {"content": json.dumps({"summary": "A steady week.", "highlights": ["Mood rose."], "suggestion": "Walk."})}
    monkeypatch.setattr(llm_groq, "chat", fake_chat)
    h = login(client)
    r = client.post("/api/insights", headers=h).json()
    assert r == {"summary": "A steady week.", "highlights": ["Mood rose."], "suggestion": "Walk.", "source": "groq"}


def test_groq_failure_falls_back_to_built_in(client, monkeypatch):
    async def boom(*a, **k):
        raise RuntimeError("groq down")
    monkeypatch.setattr(llm_groq, "chat", boom)
    h = login(client)
    assert client.post("/api/insights", headers=h).json()["source"] == "built-in"
    assert client.post("/api/ask", headers=h, json={"question": "How did I sleep?"}).json()["source"] == "built-in"


def test_daily_limit_applies_to_groq(client, monkeypatch):
    monkeypatch.setattr(limits, "AI_DAILY_LIMIT", 1)

    async def fake_chat(*a, **k):
        return {"content": "ok"}
    monkeypatch.setattr(llm_groq, "chat", fake_chat)
    h = login(client)
    assert client.post("/api/ask", headers=h, json={"question": "hi"}).json()["source"] == "groq"
    second = client.post("/api/ask", headers=h, json={"question": "hi"}).json()
    assert second["source"] == "built-in" and second["limit_reached"] is True


def test_claude_is_preferred_when_both_keys_exist(client, monkeypatch):
    monkeypatch.setattr(agent, "ANTHROPIC_API_KEY", "sk-test")

    async def fake_claude(question, history, tools):
        return {"answer": "from claude", "steps": []}
    monkeypatch.setattr(agent, "claude_answer", fake_claude)
    h = login(client)
    assert client.post("/api/ask", headers=h, json={"question": "hi"}).json()["source"] == "claude"
