"""Tests for the Ask agent: the tools, the loop (with a scripted fake Claude) and the endpoint."""
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import app.agent as agent
import app.database as database
import app.insights as insights
from app.agent import ToolError, UserTools
from app.main import app

ENTRIES = [
    {"date": "2026-11-20", "mood_score": 4, "sleep_hours": 5.5, "exercise_minutes": 0, "notes": "deadline stress"},
    {"date": "2026-11-21", "mood_score": 5, "sleep_hours": 6, "exercise_minutes": 10, "notes": ""},
    {"date": "2026-11-22", "mood_score": 8, "sleep_hours": 8, "exercise_minutes": 40, "notes": "Long walk by the canal"},
    {"date": "2026-11-23", "mood_score": 7, "sleep_hours": 7.5, "exercise_minutes": 25, "notes": "walk with Sam"},
    {"date": "2026-11-25", "mood_score": 6, "sleep_hours": 7, "exercise_minutes": 0, "notes": "work stress"},
]


# ---------- tools ----------

def test_get_checkins_filters_by_date_and_sorts():
    t = UserTools(list(reversed(ENTRIES)))
    out = t.get_checkins(start_date="2026-11-21", end_date="2026-11-23")
    assert [r["date"] for r in out["checkins"]] == ["2026-11-21", "2026-11-22", "2026-11-23"]
    with pytest.raises(ToolError):
        t.get_checkins(start_date="last tuesday")


def test_summarize_and_compare():
    t = UserTools(ENTRIES)
    s = t.summarize_period()
    assert s["count"] == 5 and s["avg_mood"] == 6.0
    assert s["best_day"] == {"date": "2026-11-22", "mood_score": 8}

    c = t.compare_by_threshold("sleep_hours", 7, "mood_score")
    assert c["at_or_above"] == {"days": 3, "avg_mood_score": 7.0}
    assert c["below"] == {"days": 2, "avg_mood_score": 4.5}
    with pytest.raises(ToolError):
        t.compare_by_threshold("happiness", 7, "mood_score")


def test_correlate_only_pairs_consecutive_days():
    out = UserTools(ENTRIES).correlate("sleep_hours", "mood_score")
    assert out["same_day_r"] > 0.8
    assert out["next_day_pairs"] == 3  # 11-23 -> 11-25 is skipped
    assert UserTools(ENTRIES[:2]).correlate("sleep_hours", "mood_score")["same_day_r"] is None


def test_search_notes():
    out = UserTools(ENTRIES).search_notes(["WALK"])
    assert out["matches"] == 2 and out["avg_mood_on_matches"] == 7.5
    assert out["avg_mood_other_days"] == 5.0


def test_run_rejects_unknown_tools_and_bad_args():
    t = UserTools(ENTRIES)
    with pytest.raises(ToolError):
        t.run("run", {})
    with pytest.raises(ToolError):
        t.run("correlate", {"x": "mood_score"})


# ---------- the loop, with a fake Claude ----------

def _tool_use(id_, name, input_):
    return SimpleNamespace(type="tool_use", id=id_, name=name, input=input_)


def _text(t):
    return SimpleNamespace(type="text", text=t)


class FakeClaude:
    """Returns scripted responses and records each request."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.messages = self

    async def create(self, **kwargs):
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.responses.pop(0)


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    monkeypatch.setattr(database, "_client", AsyncMongoMockClient())
    monkeypatch.setattr(insights, "ANTHROPIC_API_KEY", None)
    monkeypatch.setattr(agent, "ANTHROPIC_API_KEY", None)


@pytest.fixture
def client():
    return TestClient(app)


def _login(client, email):
    r = client.post("/api/auth/signup", json={"email": email, "password": "Password1"})
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return h


def _seed(client, h):
    for e in ENTRIES:
        assert client.post("/api/entries", headers=h, json=e).status_code == 200


def test_ask_requires_login_and_validates(client):
    assert client.post("/api/ask", json={"question": "hi there"}).status_code == 401
    h = _login(client, "a@example.com")
    assert client.post("/api/ask", headers=h, json={"question": ""}).status_code == 422
    assert client.post("/api/ask", headers=h, json={"question": "x" * 501}).status_code == 422


def test_ask_builtin_fallback(client):
    h = _login(client, "a@example.com")
    r = client.post("/api/ask", headers=h, json={"question": "Does sleep help my mood?"}).json()
    assert r["source"] == "built-in" and "no check-ins" in r["answer"]
    _seed(client, h)
    r = client.post("/api/ask", headers=h, json={"question": "Does sleep help my mood?"}).json()
    assert "averaged 7/10" in r["answer"] and "4.5/10" in r["answer"]


def test_ask_runs_tool_loop_on_the_callers_data_only(client, monkeypatch):
    alice = _login(client, "alice@example.com")
    bob = _login(client, "bob@example.com")
    _seed(client, alice)
    client.post("/api/entries", headers=bob, json={"date": "2026-11-22", "mood_score": 1, "sleep_hours": 3})

    fake = FakeClaude([
        SimpleNamespace(stop_reason="tool_use", content=[
            _tool_use("t1", "compare_by_threshold", {"split_by": "sleep_hours", "threshold": 7, "outcome": "mood_score"}),
            _tool_use("t2", "correlate", {"x": "nope", "y": "mood_score"}),
        ]),
        SimpleNamespace(stop_reason="end_turn", content=[_text("With 7+ hours your mood averages 7.0.")]),
    ])
    monkeypatch.setattr(agent, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(agent, "_make_client", lambda: fake)

    r = client.post("/api/ask", headers=alice, json={
        "question": "Does sleep help?",
        "history": [{"role": "assistant", "content": "hello"}, {"role": "user", "content": "earlier q"},
                    {"role": "assistant", "content": "earlier a"}],
    }).json()

    assert r["source"] == "claude"
    assert r["answer"] == "With 7+ hours your mood averages 7.0."
    assert [s["tool"] for s in r["steps"]] == ["compare_by_threshold", "correlate"]

    first, second = fake.requests
    # leading assistant turn dropped; history kept; question last
    assert [m["role"] for m in first["messages"]] == ["user", "assistant", "user"]
    assert "Does sleep help?" in first["messages"][-1]["content"]
    # both tool results go back in one user message; the bad one is flagged as an error
    results = second["messages"][-1]["content"]
    assert [x["tool_use_id"] for x in results] == ["t1", "t2"]
    assert json.loads(results[0]["content"])["at_or_above"] == {"days": 3, "avg_mood_score": 7}  # Alice's, not Bob's
    assert results[1]["is_error"] is True


def test_ask_falls_back_when_claude_fails(client, monkeypatch):
    h = _login(client, "a@example.com")
    _seed(client, h)

    class Broken:
        @property
        def messages(self):
            raise RuntimeError("network down")

    monkeypatch.setattr(agent, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(agent, "_make_client", lambda: Broken())
    r = client.post("/api/ask", headers=h, json={"question": "how am I doing?"}).json()
    assert r["source"] == "built-in" and "5 check-ins" in r["answer"]


def test_ask_stops_after_max_rounds(client, monkeypatch):
    h = _login(client, "a@example.com")
    _seed(client, h)
    looping = SimpleNamespace(stop_reason="tool_use", content=[_tool_use("t", "summarize_period", {})])
    final = SimpleNamespace(stop_reason="end_turn", content=[_text("Here is what I found.")])
    fake = FakeClaude([looping] * agent.MAX_TOOL_ROUNDS + [final])
    monkeypatch.setattr(agent, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(agent, "_make_client", lambda: fake)

    r = client.post("/api/ask", headers=h, json={"question": "tell me everything"}).json()
    assert r["answer"] == "Here is what I found."
    assert len(r["steps"]) == agent.MAX_TOOL_ROUNDS
    assert fake.requests[-1]["tool_choice"] == {"type": "none"}
