"""Groq: a free, fast AI provider (OpenAI-compatible API, open models like Llama).

Used when ANTHROPIC_API_KEY isn't set but GROQ_API_KEY is. Groq's services agreement
doesn't allow it to train on API inputs or outputs; turn on Zero Data Retention in
Groq's Data Controls settings for the strictest privacy.

  GROQ_API_KEY   from console.groq.com (free tier)
  GROQ_MODEL     default openai/gpt-oss-120b (self-serve production model with tool use;
                 Llama 3.3 became Enterprise-only on Groq by Dec 2026)
"""
import os

import httpx
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


def groq_ready() -> bool:
    return bool(GROQ_API_KEY)


def to_openai_tools(anthropic_tools: list[dict]) -> list[dict]:
    """Our tool definitions are written in Anthropic's format; Groq uses OpenAI's."""
    return [
        {"type": "function", "function": {
            "name": t["name"], "description": t["description"], "parameters": t["input_schema"],
        }}
        for t in anthropic_tools
    ]


async def chat(messages: list[dict], *, tools: list[dict] | None = None, tool_choice: str | None = None,
               json_mode: bool = False, max_tokens: int = 2000) -> dict:
    """One chat completion. Returns the assistant message dict (content and/or tool_calls)."""
    body = {"model": GROQ_MODEL, "messages": messages, "max_tokens": max_tokens, "temperature": 0.3}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = tool_choice or "auto"
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if GROQ_MODEL.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = "low"  # reasoning model: keep answers quick and within the token budget
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(GROQ_URL, json=body, headers={"Authorization": f"Bearer {GROQ_API_KEY}"})
        if r.is_error:
            # Groq explains problems (unknown model, rate limit) in the body; keep it for the logs.
            raise RuntimeError(f"Groq {r.status_code}: {r.text[:300]}")
        return r.json()["choices"][0]["message"]
