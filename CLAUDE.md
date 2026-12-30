# Life Companion

A personal wellbeing journal. Users log one daily check-in (mood 1–10, sleep hours, exercise minutes, notes) and get AI reflections, an "Ask" agent and an MCP server over their own data.

- Live web app: https://life-companion-web.vercel.app
- Live API: https://life-companion-api.vercel.app (docs at `/docs`)

## Working with the owner

- The owner often works from their phone, in Claude Code on the web, with their laptop off. Prefer steps that work in a phone browser (GitHub, Vercel and the app's website), and say clearly when something needs a computer.
- Explain in plain language with short examples; avoid unexplained jargon.
- **Give one step per message** when the owner has to click or type something (one link, one action, then wait for "done"). Give exact links and button names; several steps at once confuses them.
- Each session starts with no memory of earlier chats. This file, the README and the git history are the shared memory, so keep them current.
- Branch, commit and open PRs as the session instructions say. Since 2026-12-25 the owner may say "merge it" (or similar) for a PR: then Claude merges it once all checks are green. Without that yes, the owner merges PRs themselves. Merging deploys to real users.

## Company and email rule

- MAG Infosystems is the owner's parent company; Life Companion is one of its products.
- **Email rule:** `maginfosystems@gmail.com` is the parent-company address only. Every product gets its own email named after the product. Life Companion's address is **`lifecompanion.maginfosystems@gmail.com`** (set as `CONTACT` in `PrivacyPage.jsx`).

## Layout

```
backend/            FastAPI app (deployed as Vercel project life-companion-api)
  app/main.py       routes, FastAPI lifespan (starts the MCP session manager)
  app/auth.py       bcrypt passwords, JWT access/refresh tokens, current_user dependency
  app/database.py   Motor/MongoDB queries; every entry query is scoped to the user's email
  app/insights.py   /api/insights reflection: Claude with a built-in fallback
  app/agent.py      /api/ask agent: Claude tool loop over read-only UserTools
  app/mcp_server.py MCP server at /mcp + personal access tokens (lc_...)
  app/llm_groq.py   Groq (free, OpenAI-compatible) used for AI when there's no Claude key
  app/limits.py     daily cap on Claude calls per user (AI_DAILY_LIMIT, default 20)
  app/password_reset.py  forgot/reset password: one-time hashed links, 30 min, max 3 per hour
  app/mailer.py     sends email via Gmail SMTP + App Password (no domain needed)
  app/verification.py  email confirmation at sign-up: signed 3-day link, resend max 3/hour
  app/alerts.py     error alerts: unexpected 500s email ALERT_EMAIL (default our address), once per hour per error
  app/usage_report.py  weekly usage summary (totals only) emailed on Mondays from the reminders cron
  app/reminders.py  daily check-in reminder emails, run by Vercel Cron (backend/vercel.json)
  app/weekly_summary.py  users' opt-in Monday email summarising their past week (no AI)
  app/models.py     Pydantic request models
  tests/            pytest with an in-memory MongoDB (mongomock-motor)
frontend/           React 19 + Vite (deployed as Vercel project life-companion-web)
  src/api.js        fetch wrapper with automatic token refresh
  src/voiceParse.js turns a spoken check-in into form values (tests: src/voiceParse.test.js, `npm test`)
  src/exportCsv.js  check-ins to CSV for "Download my data" (tests: src/exportCsv.test.js)
  src/components/   Dashboard, CheckInForm, MoodRibbon, Trends, InsightPanel, AskPanel, ConnectClaude, History, WelcomeCard, UpdateBanner, VerifyBanner, VerifyEmailPage, AccountPanel, PrivacyPage, BetaPage, ForgotPasswordForm, ResetPasswordPage, VoiceCheckIn, TermsPage
  vite.config.js    vite-plugin-pwa: manifest + service worker (app shell only, never API responses)
.github/workflows/ci.yml  GitHub Actions: backend pytest + frontend lint/build + e2e smoke test on every PR and push to main
e2e/launch_screenshots.py  phone-size launch screenshots with 4 weeks of sample data → docs/launch/screenshots/
e2e/smoke_test.py   real-browser test at phone size: sign up, welcome, name, check-in, reload, Developer tools, delete
backend/scripts/dev_server.py  local API with a throwaway in-memory DB (no Mongo, email or AI keys)
.github/workflows/backup.yml  nightly encrypted DB backup (backend/scripts/backup_db.py), 14-day artifacts; guide: docs/backups.md
```

`requirements.txt` exists at the repo root and in `backend/`; keep them identical.

## Commands

```bash
# backend tests (no database or API key needed)
cd backend && pip install -r requirements-dev.txt && pytest -q

# run the backend locally
cd backend && uvicorn app.main:app --reload

# frontend
cd frontend && npm ci && npm run lint && npm test && npm run build
```

```bash
# end-to-end smoke test (starts its own API + website; needs Chrome or Playwright's Chromium)
pip install playwright && python e2e/smoke_test.py   # screenshots in e2e/screenshots/
```

Run the backend tests and the frontend build before pushing; run the e2e test when you change screens or flows. If you rename a label or button it uses, update `e2e/smoke_test.py` too.

## Conventions and gotchas

- **User isolation is the core security rule.** The user always comes from the login token (or MCP token), never from the request body. Every database query and every AI tool must be scoped to that user. Add a test for it when adding data access.
- **AI features must never break the app.** Claude calls are wrapped so that a missing key, network error or bad output falls back to a built-in answer (`source: "built-in"`).
- **AI provider order:** Claude if `ANTHROPIC_API_KEY` is set, else Groq if `GROQ_API_KEY` is set (`GROQ_MODEL`, default `openai/gpt-oss-120b`; Llama 3.3 is Enterprise-only on Groq now, which gave 404s), else built-in answers. Responses carry `source: "claude" | "groq" | "built-in"`. `claude_ready()` keeps its old name but means "an AI provider is configured". Groq was chosen 2026-12-12 because it's free and its terms bar training on inputs (Gemini's free tier trains on data; Cloudflare's free tier is too small).
- **Claude model** comes from the `CLAUDE_MODEL` env var (default `claude-haiku-5-5`). The `anthropic` SDK is 2.x.
- **MCP uses the `mcp` Python SDK 2.x**, where FastMCP was renamed `MCPServer` (`from mcp.server.mcpserver import MCPServer`). The HTTP transport only works inside `session_manager.run()`, which the FastAPI lifespan starts via `mcp_lifespan()`. The SDK's session manager can only run once, so the transport is rebuilt on each startup. Tests that call `/mcp` must use `with TestClient(app)` so the lifespan runs.
- **MCP tokens:** only a SHA-256 hash is stored; the token is shown once; at most 5 per user.
- **Daily AI limit:** `/api/insights` and `/api/ask` call `claim_ai_call` only when Claude would actually be used (`claude_ready()`); over the limit they return the built-in answer with `limit_reached: true` and a `note`. MCP tools don't call Claude, so they aren't limited.
- **Account deletion** (`DELETE /api/me`) needs the password and removes the user's `users`, `entries`, `mcp_tokens` and `ai_usage` records. A wrong password is 403, not 401, because the frontend treats 401 as "refresh the token". Any new per-user collection must be added to `delete_user_data` (currently users, entries, mcp_tokens, ai_usage, password_resets, login_failures).
- **Download my data:** `GET /api/me/export` returns the account (email, name, verified, created_at, reminders) and all entries oldest first, never passwords, ids or token hashes. Account shows two buttons: check-ins as CSV (`src/exportCsv.js`, formula-safe; tests in `exportCsv.test.js`) and everything as JSON. If you add new per-user data, add it to the export too. The e2e test downloads both.
- **Password reset:** `/api/auth/forgot-password` always returns the same message (no "this email exists" leak). Only a SHA-256 hash of the link token is stored; links expire in 30 min, work once, and a successful reset invalidates other links. Tokens carry `iat`; `/api/auth/refresh` rejects refresh tokens issued before `users.password_changed_at` (access tokens still last up to 30 min). Emails send via Gmail because Resend needs a verified domain to email anyone but the account owner.
- **Login protection:** 5 wrong passwords for an email within 15 minutes → `429` until the window passes (same rule for unknown emails, so it reveals nothing); a successful login clears the count (`login_failures` collection).
- **Browser origins (CORS):** only `https://life-companion-web*.vercel.app` (production and previews) and localhost may call the API from a browser. If the frontend gets a custom domain, add it to `allow_origin_regex` in `main.py`.
- **Startup:** `ensure_indexes()` runs in the lifespan (unique email, one entry per user per day, etc.; failures are logged, never fatal). On Vercel the app refuses to start without `SECRET_KEY`.
- **Email verification:** sign-up stores `email_verified: False` and emails a link to `/verify-email?token=` (JWT `type: "verify_email"`, 3 days, no DB record); the page calls `POST /api/auth/verify-email` (no login, idempotent). Soft gate: the app works unconfirmed, `VerifyBanner` on the dashboard offers `POST /api/me/resend-verification` (max 3/hour via `verify_sent` timestamps on the user doc), and reminders skip unconfirmed users. Users without the field (created before 2026-12-22) count as confirmed (`is_verified`). `/api/me` returns `email_verified`. Tests that need reminders mark their users confirmed.
- **Error alerts:** a catch-all `exception_handler(Exception)` in `main.py` returns a plain 500 message and calls `report_error` (`app/alerts.py`). Alerts hold only the error type, a scrubbed message (emails removed, 300 chars), the route *pattern* and code locations, never request bodies or variable values. The same error (type + route + innermost app frame) emails once per hour; repeats are counted (`error_alerts` collection, TTL 7 days, no user data). Reporting never raises. Planned errors (`HTTPException`, 401/403/422/429) don't alert. Tests call routes with `TestClient(app, raise_server_exceptions=False)`.
- **Daily reminders:** opt-in (`PUT /api/me/reminders`, stored on the user doc as `reminders: {enabled, timezone}` plus `last_reminded_on`). Vercel Cron calls `GET /api/cron/reminders` once a day at 14:30 UTC (8 PM IST; Hobby plan allows one run a day, timing within the hour) with `Authorization: Bearer $CRON_SECRET`. A user is emailed only if they have no entry for *today in their time zone* and weren't already reminded today; a failed send is retried next run. Each email has a one-click unsubscribe link (JWT `type: "unsubscribe"`, 1 year) and a `List-Unsubscribe` header.
- **Weekly summary for users:** opt-in in Account (`PUT /api/me/weekly-summary`, `weekly_summary` on the user doc, also in `/api/me` and the export). The reminders cron calls `send_weekly_summaries()`; on Mondays (UTC) each confirmed, opted-in user with at least one check-in in the past Mon–Sun week gets counts, averages, exercise and best day, compared with the week before. Once per ISO week (`last_weekly_sent`), one-click unsubscribe at `/api/weekly/unsubscribe` (JWT `type: "unsubscribe_weekly"`, separate from the reminders token). Wrapped so it never blocks reminders.
- **Weekly usage report (private visitor counts):** the reminders cron also calls `send_weekly_report()` on Mondays (UTC); it emails `ALERT_EMAIL` totals only (accounts, new sign-ups via ObjectId time, people who checked in and check-ins over the last 7 entry dates, reminders on, unconfirmed). Once per ISO week via the `reports` collection (no user data). Wrapped so it never blocks reminders. No tracking script or outside analytics by design.
- **Display name:** optional, set in Account (`PUT /api/me/name`, 40 chars max, spaces collapsed, empty removes it), stored as `display_name` on the user doc and returned by `/api/me` as `name`. The dashboard greeting uses it, else the email's first part without any `+tag`. Listed in the privacy policy.
- **Voice check-in:** uses the browser's Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`); the button is hidden where it isn't supported. Parsing is plain rules in `voiceParse.js` (English, number words, "and a half"), never auto-saves, and puts the transcript in notes. No audio reaches our server.
- **Backups:** the repo is public, so backups are gpg-encrypted (AES256, `BACKUP_PASSPHRASE` secret) before upload; never upload or log anything unencrypted. Repo secrets `MONGO_URL` and `BACKUP_PASSPHRASE` are set (2026-12-17); the backup's `MONGO_URL` uses a separate read-only Atlas user `backup` (not the app's user). First manual run 2026-12-17 succeeded (4 users, 8 entries). Restores go to `life_companion_restore` unless `--into life_companion --overwrite`. Atlas free tier has no built-in backups.
- **PWA:** `registerType: 'prompt'`: `UpdateBanner.jsx` (above every page in App.jsx) shows "new version available" with Refresh/Later when a deploy is ready, and an open app checks hourly. The service worker caches the built app only (fonts are bundled via @fontsource, no Google Fonts). Don't add API routes to its cache; journal data is private.
- **Link previews:** `frontend/index.html` has Open Graph and Twitter card tags pointing at `public/og-image.png` (1200x630, absolute URL on the live domain; update both if the domain changes). The image is excluded from the PWA precache (`globIgnores`).
- **Play Store app (TWA):** package `com.maginfosystems.lifecompanion`, built with PWABuilder on 2026-12-29 (it wraps the live site; web deploys update the app, no new upload needed). `frontend/public/.well-known/assetlinks.json` proves the site and app belong together so the app opens without a browser bar. It lists two SHA-256 fingerprints: Google's app signing key (`F3:0D…`, from Play Console → App integrity → App signing, added 2026-12-30; this is what installs from Play are signed with) and the owner's upload key (`E9:83…`, from PWABuilder). The signing keystore and its passwords stay with the owner only, never in this public repo.
- **Android beta page** is `src/components/BetaPage.jsx` at `/beta` (join the Google Group → become a tester at play.google.com/apps/testing/<package> → install), linked from the login fine print and the dashboard footer. Tester posts should link here. The privacy policy has an "Android beta" section (we see group members' emails).
- **Terms of use** is `src/components/TermsPage.jsx` at `/terms` (not medical advice, 18+, Tele-MANAS 14416 crisis line for India). The dashboard footer repeats the crisis line.
- **Privacy policy** is `src/components/PrivacyPage.jsx`, served at `/privacy` (App.jsx checks the path; `frontend/vercel.json` rewrites routes to index.html). Operator: MAG Infosystems. Contact is set in one place, `CONTACT` at the top of PrivacyPage.jsx. **If you add a new kind of stored data or a new outside service, update the policy in the same PR.**
- **Frontend style:** plain CSS in `src/index.css` with the tokens in `:root` (pine green, sunrise yellow, dusk indigo). **Dark mode** follows the device setting via a `prefers-color-scheme: dark` block that overrides the same tokens; use the variables (e.g. `--on-pine` for text on pine buttons), never hard-coded colours, so both themes keep working. Keep the app keyboard accessible and usable at phone width. `oxlint` warns about setState in effects; the existing data-loading effects accept that warning.

## Deployment (Vercel)

- Merging to `main` deploys both Vercel projects automatically; other branches get preview deployments.
- `life-companion-api` env vars: `MONGO_URL` (production only), `SECRET_KEY`, `GMAIL_APP_PASSWORD` (App Password of lifecompanion.maginfosystems@gmail.com, set 2026-12-07), `CRON_SECRET` (set 2026-12-09), and optionally `ALERT_EMAIL`, `GROQ_API_KEY`, `GROQ_MODEL`, `ANTHROPIC_API_KEY`, `CLAUDE_MODEL`, `AI_DAILY_LIMIT`, `GMAIL_ADDRESS`, `FRONTEND_URL`, `API_URL`. After changing env vars, redeploy for them to take effect.
- `life-companion-web` env var: `VITE_API_URL`.
- The cloud sandbox's network may block `*.vercel.app`. Use the Vercel connector (deployments, runtime logs, env var names, fetching URLs) to check the live site instead. Never decrypt or print env var values.

## Status and next steps

Keep this short and update it when a phase moves.

- Phases 1–4 done: API, MongoDB, auth, dashboard, Claude reflections, tests.
- Phase 6 (Agentic AI) in progress: the Ask agent and the MCP server are merged and live.
- Added 2026-12-03: GitHub Actions CI, installable PWA, trends charts, account deletion, daily AI limit, privacy policy, self-hosted fonts.
- Added 2026-12-07: password reset by email (Gmail SMTP), Life Companion's own email address. Tested live 2026-12-09: email arrives in the inbox.
- Added 2026-12-09: opt-in daily reminder emails (Vercel Cron); voice check-in, dark mode. Both reminders and voice check-in tested live 2026-12-10.
- Pre-launch hardening 2026-12-10: login attempt limit, CORS restricted to our web app, DB indexes, SECRET_KEY guard, Terms of use + crisis line. No runtime errors in the 7 days before.
- 2026-12-12 developer review found 7 issues; fixed so far: (1) real AI via Groq, live 2026-12-14; (2) nightly encrypted backups 2026-12-15, secrets set and tested live 2026-12-17; (3) "new version available" banner 2026-12-19; (4) error alerts by email 2026-12-20; (5) first-visit welcome card 2026-12-20 (`WelcomeCard.jsx`, shown until the first check-in or "Hide this"), and Connect Claude moved into a collapsed "Developer tools" section below Account (it only suits technical users until MCP OAuth exists). Update banner tested live on a phone 2026-12-20. (7) email verification at sign-up 2026-12-22, tested live the same day; (6) private usage counts as a weekly email 2026-12-22 (first one Monday 2026-12-28). All 7 review items done. Display name in Account added 2026-12-25. Launch polish 2026-12-25: link-preview image and tags, README and launch drafts brought up to date (the dev.to draft's live link had been outside the paste area). No runtime errors in the 7 days before. End-to-end smoke test added to CI 2026-12-25; launch screenshots made 2026-12-25.
- **Launched publicly:** dev.to article on 2026-12-25 (account @mag_infosystems), X thread on 2026-12-25/29 (owner's personal account @musthaqahmed20, pinned), Reddit r/SideProject post on 2026-12-29. Next: reply to comments, watch the Monday usage email, then build what users ask for. Play Store version in progress: package built with PWABuilder and assetlinks.json added (2026-12-29); app created in Play Console (MAG Infosystems developer account), version 1 (1.0.0.0) published to internal testing and Google's signing fingerprint added (2026-12-30). All 11 Play Console setup tasks done 2026-12-30 (privacy policy, reviewer sign-in `lifecompanion.maginfosystems+playreview@gmail.com`, ads none, content rating Everyone/PEGI 3, 18+, data safety: name/email/health/fitness/notes/app interactions collected, none shared, health category Health & fitness, store listing; images in `docs/launch/play/`). The owner has no Android phone and wants testers found through public posts, not friends. Closed test (track "Closed testing - Alpha", all 178 countries, version 1) set up 2026-12-30 with testers = Google Group `lifecompanion-testers@googlegroups.com` (owned by the Life Companion account; anyone can join, members can't see each other), feedback to the Life Companion email; everything sent to Google for review 2026-12-30 (up to 7 days). Next, once approved: get 12 testers for 14 days via a "Try the Android beta" link on the website and posts on r/AndroidClosedTesting, r/TestersCommunity and Medium; Product Hunt saved for the public release. Owner still to set their own display name in Account. The owner doesn't want to pay for API credits (2026-12-09), so AI runs on Groq's free tier (added 2026-12-12).
- Launch drafts (X thread, Reddit post, dev.to/Medium article) are in `docs/launch/`. The launch checklist (privacy policy, account deletion, daily AI limit, password reset) is complete. If the owner gets a domain later, switch email to a domain sender (e.g. Resend) for better deliverability.
- Download my data and weekly summary emails for users added 2026-12-30.
- Ideas not started: more life tracking (habits, goals) towards the "life OS" idea, own domain + domain email sender, OAuth for MCP (so claude.ai and Claude Desktop connectors can use it), phase 5 automation beyond reminders and summaries, phase 7 more testing, phase 8 production hardening.
