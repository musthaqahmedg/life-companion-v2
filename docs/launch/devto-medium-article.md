# dev.to and Medium article

**How to publish:**

1. **dev.to first:** open dev.to → **Create Post** and paste everything between the two lines of `====` below, including the `---` header. The header has `published: false`, so dev.to saves it as a draft you can preview. Change it to `true` (or press **Publish**) when it looks right.
2. **Then Medium:** go to **medium.com/p/import** and paste your dev.to post's link. Medium copies the article and credits dev.to as the original, so search engines don't treat it as a duplicate. This also avoids pasting Markdown into Medium's editor, which doesn't format it well.

The example numbers in the article are illustrative; swap in real ones from your Ask box if you like.

====

````markdown
---
title: Giving an AI agent safe access to a mood journal: tools, not a data dump
published: false
tags: ai, python, mcp, buildinpublic
---

I'm building **Life Companion**, a one-minute daily check-in for mood (1–10), sleep, exercise and a short note. Once you have a few weeks of check-ins, the obvious next question is: *what actually affects my mood?*

So I added two AI features:

1. **Ask**: a chat box where an AI agent answers questions about *your own* check-ins.
2. **Connect Claude**: an MCP server, so Claude Code (or any MCP client) can read your journal.

Here's how I built both, and the one design rule that shaped everything.

## The rule: give the AI tools, not your data

The lazy approach is to dump every check-in into the prompt and ask "what patterns do you see?" It works, sort of, but the model does arithmetic in its head (badly), and you're sending far more data than the question needs.

Instead, the agent gets five small **read-only tools**:

| Tool | What it does |
|---|---|
| `get_checkins` | List check-ins in a date range |
| `summarize_period` | Averages, totals, best and worst day |
| `compare_by_threshold` | e.g. mood on nights with 7+ hours of sleep vs fewer |
| `correlate` | Correlation between two habits, same day and next day |
| `search_notes` | Find days whose notes mention a word |

The model decides *which* tool to call; Python does the maths. Answers come back with real numbers: "on the 4 nights with 7+ hours of sleep your mood averaged 7.3, versus 5.3 on shorter nights."

## Scoping: the model never chooses whose data to read

This is the part I care most about. The tools are bound to the logged-in user **on the server**, before the model is involved:

```python
class UserTools:
    """The tools, bound to one user's check-ins (loaded once per question)."""

    def __init__(self, entries: list[dict]):
        self.rows = sorted((_row(e) for e in entries), key=lambda r: r["date"])

    def compare_by_threshold(self, split_by, threshold, outcome):
        at_or_above = [r[outcome] for r in self.rows if r[split_by] >= threshold]
        below = [r[outcome] for r in self.rows if r[split_by] < threshold]
        ...
```

The user comes from the login token, never from the model's input. There is no `user_id` parameter for the AI to fill in, so it can't read anyone else's data even if a prompt tells it to. A test checks this: two users, and one user's numbers must never show up in the other's answer.

## The agent loop

The loop is plain Messages API tool use, with a hard cap so a request always finishes quickly on serverless hosting:

```python
for _ in range(MAX_TOOL_ROUNDS):  # 6
    response = await client.messages.create(
        model=CLAUDE_MODEL, max_tokens=8000,
        system=SYSTEM_PROMPT, tools=TOOLS, messages=messages,
    )
    if response.stop_reason != "tool_use":
        return final_text(response)

    messages.append({"role": "assistant", "content": response.content})
    results = [run_tool(block) for block in response.content if block.type == "tool_use"]
    messages.append({"role": "user", "content": results})
```

Two details that matter:

- **All tool results go back in one message**, and a bad input returns `is_error: true` so the model can fix its own mistake.
- **If Claude fails** (no API key, network error, quota), the endpoint falls back to a simple built-in answer. AI features should never take the app down.

## Turning it into an MCP server

Once the tools existed, exposing them over [MCP](https://modelcontextprotocol.io) was a small step. I used the official Python SDK, version 2, where `FastMCP` is now `MCPServer`:

```python
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

mcp = MCPServer(name="Life Companion", instructions="Read-only access to ...")

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
async def correlate(x: Metric, y: Metric) -> dict:
    """Pearson correlation between two metrics, same day and next day."""
    return await _run("correlate", x=x, y=y)
```

Users create a personal access token in the app (shown once, stored only as a SHA-256 hash, revocable), then run:

```bash
claude mcp add --transport http life-companion https://<api>/mcp \
  --header "Authorization: Bearer lc_..."
```

**Gotcha worth knowing:** the Streamable HTTP transport only works while the SDK's session manager is running, and that manager can only be started once. When you mount it inside FastAPI, start it from FastAPI's lifespan, and build a fresh transport on every startup, or your tests (and some hosts) will crash on the second start.

## What I learned

- **Tools beat context dumps** for personal data: more accurate, less data sent, easier to secure.
- **Scope on the server, not in the prompt.** "Only read this user's data" in a system prompt is a wish; a function that physically can't see other users is a guarantee.
- **Always have a fallback.** The app works fine with the AI switched off.

## Try it

Life Companion is live: **https://life-companion-web.vercel.app**. It's free, works on your phone (add it to your home screen), and has an optional evening reminder. Your data stays yours: the AI only reads your own check-ins, and deleting your account removes everything (encrypted backup copies clear within 14 days).

The agent runs on Claude when an API key is set, and otherwise on the open GPT-OSS model through Groq's free tier, whose terms don't allow training on inputs. Same tools, same rule.

I'd love feedback, especially on what would make you check in every day. If you've built something similar, I'd love to hear how you handled privacy.

*Stack: FastAPI, React, MongoDB, Claude API or Groq (GPT-OSS), MCP Python SDK v2, Vercel.*
````

====
