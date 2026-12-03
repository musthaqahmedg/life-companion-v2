# Life Companion

A personal wellbeing journal. Users log one daily check-in (mood 1–10, sleep hours, exercise minutes, notes) and get AI reflections, an "Ask" agent and an MCP server over their own data.

- Live web app: https://life-companion-web.vercel.app
- Live API: https://life-companion-api.vercel.app (docs at `/docs`)

## Working with the owner

- The owner often works from their phone, in Claude Code on the web, with their laptop off. Prefer steps that work in a phone browser (GitHub, Vercel and the app's website), and say clearly when something needs a computer.
- Explain in plain language with short examples; avoid unexplained jargon.
- Each session starts with no memory of earlier chats. This file, the README and the git history are the shared memory, so keep them current.
- Branch, commit and open PRs as the session instructions say; the owner reviews and merges PRs themselves.

## Company and email rule

- MAG Infosystems is the owner's parent company; Life Companion is one of its products.
- **Email rule:** `maginfosystems@gmail.com` is the parent-company address only. Every product gets its own email named after the product (for example a Life Companion address). Life Companion's own email isn't created yet, so the parent address is the interim contact. When the owner creates it, swap `CONTACT` in `PrivacyPage.jsx` and update this file.

## Layout

```
backend/            FastAPI app (deployed as Vercel project life-companion-api)
  app/main.py       routes, FastAPI lifespan (starts the MCP session manager)
  app/auth.py       bcrypt passwords, JWT access/refresh tokens, current_user dependency
  app/database.py   Motor/MongoDB queries; every entry query is scoped to the user's email
  app/insights.py   /api/insights reflection: Claude with a built-in fallback
  app/agent.py      /api/ask agent: Claude tool loop over read-only UserTools
  app/mcp_server.py MCP server at /mcp + personal access tokens (lc_...)
  app/limits.py     daily cap on Claude calls per user (AI_DAILY_LIMIT, default 20)
  app/models.py     Pydantic request models
  tests/            pytest with an in-memory MongoDB (mongomock-motor)
frontend/           React 19 + Vite (deployed as Vercel project life-companion-web)
  src/api.js        fetch wrapper with automatic token refresh
  src/components/   Dashboard, CheckInForm, MoodRibbon, Trends, InsightPanel, AskPanel, ConnectClaude, History, AccountPanel, PrivacyPage
  vite.config.js    vite-plugin-pwa: manifest + service worker (app shell only, never API responses)
.github/workflows/ci.yml  GitHub Actions: backend pytest + frontend lint/build on every PR and push to main
```

`requirements.txt` exists at the repo root and in `backend/`; keep them identical.

## Commands

```bash
# backend tests (no database or API key needed)
cd backend && pip install -r requirements-dev.txt && pytest -q

# run the backend locally
cd backend && uvicorn app.main:app --reload

# frontend
cd frontend && npm ci && npm run lint && npm run build
```

Run the backend tests and the frontend build before pushing.

## Conventions and gotchas

- **User isolation is the core security rule.** The user always comes from the login token (or MCP token), never from the request body. Every database query and every AI tool must be scoped to that user. Add a test for it when adding data access.
- **AI features must never break the app.** Claude calls are wrapped so that a missing key, network error or bad output falls back to a built-in answer (`source: "built-in"`).
- **Claude model** comes from the `CLAUDE_MODEL` env var (default `claude-haiku-5-5`). The `anthropic` SDK is 2.x.
- **MCP uses the `mcp` Python SDK 2.x**, where FastMCP was renamed `MCPServer` (`from mcp.server.mcpserver import MCPServer`). The HTTP transport only works inside `session_manager.run()`, which the FastAPI lifespan starts via `mcp_lifespan()`. The SDK's session manager can only run once, so the transport is rebuilt on each startup. Tests that call `/mcp` must use `with TestClient(app)` so the lifespan runs.
- **MCP tokens:** only a SHA-256 hash is stored; the token is shown once; at most 5 per user.
- **Daily AI limit:** `/api/insights` and `/api/ask` call `claim_ai_call` only when Claude would actually be used (`claude_ready()`); over the limit they return the built-in answer with `limit_reached: true` and a `note`. MCP tools don't call Claude, so they aren't limited.
- **Account deletion** (`DELETE /api/me`) needs the password and removes the user's `users`, `entries`, `mcp_tokens` and `ai_usage` records. A wrong password is 403, not 401, because the frontend treats 401 as "refresh the token". Any new per-user collection must be added to `delete_user_data`.
- **PWA:** the service worker caches the built app only (fonts are bundled via @fontsource, no Google Fonts). Don't add API routes to its cache; journal data is private.
- **Privacy policy** is `src/components/PrivacyPage.jsx`, served at `/privacy` (App.jsx checks the path; `frontend/vercel.json` rewrites routes to index.html). Operator: MAG Infosystems. Contact is set in one place, `CONTACT` at the top of PrivacyPage.jsx. **If you add a new kind of stored data or a new outside service, update the policy in the same PR.**
- **Frontend style:** plain CSS in `src/index.css` with the tokens in `:root` (pine green, sunrise yellow, dusk indigo). Keep the app keyboard accessible and usable at phone width. `oxlint` warns about setState in effects; the existing data-loading effects accept that warning.

## Deployment (Vercel)

- Merging to `main` deploys both Vercel projects automatically; other branches get preview deployments.
- `life-companion-api` env vars: `MONGO_URL` (production only), `SECRET_KEY`, and optionally `ANTHROPIC_API_KEY` and `CLAUDE_MODEL`. After changing env vars, redeploy for them to take effect.
- `life-companion-web` env var: `VITE_API_URL`.
- The cloud sandbox's network may block `*.vercel.app`. Use the Vercel connector (deployments, runtime logs, env var names, fetching URLs) to check the live site instead. Never decrypt or print env var values.

## Status and next steps

Keep this short and update it when a phase moves.

- Phases 1–4 done: API, MongoDB, auth, dashboard, Claude reflections, tests.
- Phase 6 (Agentic AI) in progress: the Ask agent and the MCP server are merged and live.
- Added 2026-12-03: GitHub Actions CI, installable PWA, trends charts, account deletion, daily AI limit, privacy policy, self-hosted fonts.
- Open item: `ANTHROPIC_API_KEY` was not yet set on `life-companion-api` as of 2026-12-01, so AI answers use the built-in fallback.
- Launch drafts (X thread, Reddit post, dev.to/Medium article) are in `docs/launch/`. They're progress posts; a public "sign up" launch still needs password reset (privacy policy, account deletion and the daily AI limit are done). Plan: Resend free tier for email; owner has no domain yet. Next step after merging PR #9: password reset.
- Ideas not started: OAuth for MCP (so claude.ai and Claude Desktop connectors can use it), phase 5 automation (reminders, scheduled jobs), phase 7 more testing, phase 8 production hardening.
