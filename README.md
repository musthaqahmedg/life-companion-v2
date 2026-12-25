# Life Companion

A private, one-minute daily check-in for mood, sleep and movement, with an AI that answers questions about *your own* data. FastAPI + MongoDB backend, React (Vite) frontend, free hosting on Vercel.

The long-term idea is a personal life operating system: one calm place to capture your days and understand what shapes them.

## 🚀 Live App

- **Web app:** https://life-companion-web.vercel.app
- **API:** https://life-companion-api.vercel.app
- **API Docs:** https://life-companion-api.vercel.app/docs
- **Hosting:** Vercel (frontend and backend), MongoDB Atlas (database)

## What It Does

Captures daily life data and provides AI insights through REST API endpoints. Data is **permanently stored** in MongoDB Atlas cloud database.

## Features

✅ Daily check-in: mood (1–10), sleep, exercise and notes, one per day (editable)  
✅ Mood ribbon: the last four weeks at a glance, coloured from low to high mood  
✅ **AI reflection**: runs on Claude when a key is set, otherwise free on Groq (open GPT-OSS model, no training on inputs), with a built-in fallback so it never breaks  
✅ **Ask about your check-ins**: an AI agent that answers questions like "does sleep affect my mood?" by querying your own data with read-only tools  
✅ **MCP server**: connect Claude Code (or any MCP client) to your journal with a revocable, read-only access token  
✅ Signup and login with JWT access and refresh tokens (auto-refresh in the browser)  
✅ Every entry is private to the logged-in user  
✅ Passwords hashed with bcrypt; login locks for 15 minutes after 5 wrong passwords  
✅ Responsive React UI, keyboard accessible, no pop-ups  
✅ **Trends**: mood, sleep and exercise charts over 30 or 90 days  
✅ **Installable app (PWA)**: add it to your phone's home screen; the app shell loads offline  
✅ **Delete my account**: removes the account and all its data, after re-entering the password  
✅ **Forgot password**: one-time reset link by email (30 minutes), sent through Gmail  
✅ **Dark mode**: follows your phone or computer setting  
✅ **Voice check-in**: say "slept 7 hours, walked 20 minutes, feeling good" and the form fills itself (browser speech-to-text, free)  
✅ **Daily reminders**: optional evening email if you haven't checked in (Vercel Cron), one-click unsubscribe  
✅ **Daily AI limit**: each user gets a set number of AI answers per day (default 20), then built-in answers  
✅ **Nightly encrypted backups** of the database (GitHub Actions, kept 14 days; see [docs/backups.md](docs/backups.md))  
✅ **Welcome card** for first-time users, and an optional display name for the greeting  
✅ **Email confirmation** at sign-up (signed link; reminders only go to confirmed addresses)  
✅ **"New version available"** banner, so installed apps never run stale code  
✅ **Error alerts by email** with no personal data, at most one per error per hour  
✅ **Weekly private usage summary**: totals only, no tracking scripts or analytics cookies  
✅ Backend test suite (pytest, in-memory MongoDB) run automatically by **GitHub Actions** on every pull request

## Endpoints

All `/api/entries`, `/api/insights` and `/api/ask` routes need `Authorization: Bearer <access_token>`.

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/api/auth/signup` | Create an account, returns access and refresh tokens |
| POST | `/api/auth/login` | Log in, returns access and refresh tokens |
| POST | `/api/auth/refresh` | Swap a refresh token for a new access token |
| POST | `/api/auth/forgot-password` | Email a password reset link (same reply whether or not the email exists) |
| POST | `/api/auth/reset-password` | Set a new password with the link's token |
| GET | `/api/me` | The logged-in user's email and today's AI usage |
| PUT | `/api/me/reminders` | Turn daily reminder emails on or off (body: `{"enabled": true, "timezone": "Asia/Kolkata"}`) |
| DELETE | `/api/me` | Delete the account and all its data (body: `{"password": "..."}`) |
| GET | `/api/entries` | Your check-ins (newest first) plus summary stats |
| POST | `/api/entries` | Save a check-in; the same date again updates it |
| DELETE | `/api/entries/{date}` | Delete the check-in for a date (`YYYY-MM-DD`) |
| POST | `/api/insights` | AI reflection on your last 14 check-ins |
| POST | `/api/ask` | Ask a question about your check-ins; Claude answers using read-only tools |
| GET | `/api/mcp/tokens` | Your MCP access tokens (name, last 4 characters, last used) |
| POST | `/api/mcp/tokens` | Create an MCP access token (`{"name": "Work laptop"}`); the token is returned once |
| DELETE | `/api/mcp/tokens/{id}` | Revoke an MCP access token |
| POST | `/mcp` | MCP server (Streamable HTTP); needs `Authorization: Bearer lc_...` |

Example check-in:
```json
{ "date": "2026-11-28", "mood_score": 7, "sleep_hours": 7.5, "exercise_minutes": 25, "notes": "Walk by the canal" }
```

Example question (send earlier turns in `history` for follow-ups):
```json
{ "question": "Does exercise help me the next day?", "history": [] }
```
The reply has `answer`, `steps` (the tools Claude used) and `source` (`claude` or `built-in`).

## How the Ask agent works

`backend/app/agent.py` runs a tool-use loop with Claude on the server:

1. Your last 365 check-ins are loaded for the logged-in user only.
2. Claude gets five read-only tools: `get_checkins`, `summarize_period`, `compare_by_threshold`, `correlate` (same-day and next-day) and `search_notes`.
3. Claude calls tools, the server runs them on your data and sends results back, up to 6 rounds, then Claude writes a short answer.

The tools are bound to your account on the server, so Claude can't see anyone else's data or change anything. Without `ANTHROPIC_API_KEY`, or if Claude fails, a built-in answer covers common questions about sleep, exercise and averages.

## Connect Claude with MCP

Life Companion is also an [MCP](https://modelcontextprotocol.io) server, so Claude can read your journal from outside the app.

1. In the app, scroll to the bottom, open **Developer tools: connect Claude to your journal**, name a token and click **Create token**. Copy it: it's shown once.
2. In Claude Code, run:
   ```bash
   claude mcp add --transport http life-companion https://life-companion-api.vercel.app/mcp \
     --header "Authorization: Bearer lc_YOUR_TOKEN"
   ```
3. Ask Claude things like "use life-companion to tell me how my sleep affected my mood this month".

The server exposes the same five read-only tools as the Ask agent. A token only sees its owner's check-ins, only a SHA-256 hash of it is stored, and you can revoke it in the app at any time (up to 5 per account). The server runs in stateless JSON mode so it works on serverless hosting.

Full interactive docs: https://life-companion-api.vercel.app/docs

## Running the tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest -q
```

The tests use an in-memory MongoDB, so they need no database or API key.

## Tech Stack

**Frontend:** React 19, Vite, plain CSS (Bricolage Grotesque + Atkinson Hyperlegible)

**Backend:** FastAPI, Pydantic v2, Uvicorn, Motor (async MongoDB driver)

**AI:** GPT-OSS 120B (OpenAI's open model) on Groq (free tier, no training on inputs) for reflections and the Ask agent; Anthropic Claude supported if a key is set; built-in answers as a fallback and the Ask agent

**Auth:** PyJWT (access + refresh tokens), bcrypt

**Database:** MongoDB Atlas

**Hosting:** Vercel (frontend and backend as separate projects)

**MCP:** official `mcp` Python SDK (v2), Streamable HTTP transport

**Testing:** pytest, mongomock-motor, GitHub Actions CI

**PWA:** vite-plugin-pwa (Workbox service worker, web app manifest)

## Architecture

```
React (Vercel) ──HTTPS + Bearer token──▶ FastAPI (Vercel Functions)
                                            ├── MongoDB Atlas (users, entries)
                                            └── Claude API (reflections, optional)
```

## Phase Progress

**Phase 1: FastAPI Setup** ✅
- Created FastAPI app
- Added Pydantic models
- Built basic endpoints
- Deployed to Codespaces

**Phase 2: MongoDB Integration** ✅
- Set up MongoDB Atlas
- Connected with Motor
- Implemented save endpoint
- Implemented retrieve endpoint
- Data persistence working!

**Phase 3: JWT Auth + React Frontend** ✅
- Signup and login endpoints with JWT access and refresh tokens ✅
- Passwords hashed with bcrypt ✅
- CORS enabled so the browser can call the API ✅
- React (Vite) frontend with Login and Signup pages ✅
- Signup and login tested end to end ✅
- Token saved in the browser after login ✅
- Frontend and backend deployed on Vercel ✅

**Phase 4: Dashboard + AI** ✅
- Daily check-in form, mood ribbon, stats and history
- Entries secured per user with JWT
- AI reflections (Claude or free Groq) with a built-in fallback
- Backend test suite

**Phase 5: N8N Automation** (Coming)
- Workflow automation
- Scheduled tasks
- Data enrichment

**Phase 6: Agentic AI** (in progress)
- Ask agent: the AI answers questions using read-only tools over your check-ins ✅
- Follow-up questions keep the conversation context ✅
- MCP server so Claude Code and other MCP clients can read your journal ✅

**Phase 7: More testing** (in progress)
- GitHub Actions runs the backend tests and frontend build on every pull request ✅
- Unit tests with Pytest
- Integration tests
- API testing

**Phase 8: Production hardening** (in progress)
- Account deletion and a daily AI limit ✅
- Privacy policy at `/privacy` ✅
- Password reset by email ✅
- Login lockout, restricted browser origins, encrypted nightly backups ✅
- Email confirmation, error alerts, update banner, private weekly usage counts ✅
- Docker containerization
- Cloud deployment (GCP/Azure)
- Production setup

## Getting Started (Local Development)

```bash
# Install dependencies
pip install -r requirements.txt

# Start server
cd backend
uvicorn app.main:app --reload

# Server runs at http://127.0.0.1:8000
# Docs at http://127.0.0.1:8000/docs
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

The frontend reads the backend address from `VITE_API_URL`. For local development, create `frontend/.env` with `VITE_API_URL=http://localhost:8000` (this is also the default).

## Environment Variables

Backend (`backend/.env` locally, or Vercel project settings):

```
MONGO_URL=mongodb+srv://username:password@cluster.mongodb.net/
SECRET_KEY=a-long-random-string-for-signing-jwts
GROQ_API_KEY=gsk_...                 # free AI (console.groq.com)
ANTHROPIC_API_KEY=sk-ant-...        # optional: use Claude instead of Groq
CLAUDE_MODEL=claude-haiku-5-5        # optional
AI_DAILY_LIMIT=20                    # optional: Claude answers per user per day
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx  # App Password of the sending Gmail (password reset emails)
GMAIL_ADDRESS=lifecompanion.maginfosystems@gmail.com  # optional
FRONTEND_URL=https://life-companion-web.vercel.app    # optional: where email links point
CRON_SECRET=a-long-random-string     # protects the daily reminder job
```

Frontend (`frontend/.env` locally, or Vercel project settings):

```
VITE_API_URL=http://localhost:8000
```

## File Structure

```
backend/
├── app/
│   ├── main.py       (routes)
│   ├── auth.py       (passwords, JWT, current_user dependency)
│   ├── database.py   (MongoDB queries, scoped per user)
│   ├── insights.py   (Claude reflections + built-in fallback)
│   ├── agent.py      (Ask agent: Claude tool loop over your check-ins)
│   ├── mcp_server.py (MCP server at /mcp + token auth)
│   └── models.py     (request validation)
└── tests/            (test_api.py, test_agent.py, test_mcp.py)
frontend/src/
├── api.js            (fetch wrapper, token refresh)
├── mood.js           (mood colours and date helpers)
├── App.jsx
└── components/       (AuthScreen, Dashboard, CheckInForm, MoodRibbon, InsightPanel, AskPanel, ConnectClaude, History)
```

## Privacy and terms

See the [privacy policy](https://life-companion-web.vercel.app/privacy) and [terms of use](https://life-companion-web.vercel.app/terms). Life Companion is not medical advice; in India, Tele-MANAS (14416) offers free 24/7 mental health support. Life Companion is run by MAG Infosystems.

## Author

Musthaq Ahmed Gaffoor

- GitHub: github.com/musthaqahmedg/life-companion-v2
- LinkedIn: linkedin.com/in/musthaq-ahmed-gaffoor-a24929236
- Twitter: @musthaqahmed20

## License

MIT

---

**Building in public. Live and launched in December 2026: try it at https://life-companion-web.vercel.app**

