from contextlib import asynccontextmanager
from datetime import datetime, timezone

import os
import time

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.auth import (
    create_access_token,
    create_refresh_token,
    current_user,
    decode_token,
    decode_token_payload,
    hash_password,
    verify_password,
)
from app.weekly_summary import send_weekly_summaries, set_weekly_summary, unsubscribe as weekly_unsubscribe
from app.database import (
    get_db,
    all_entries,
    delete_entry,
    clear_failed_logins,
    count_failed_logins,
    delete_user_data,
    ensure_indexes,
    record_failed_login,
    set_reminder_settings,
    delete_mcp_token,
    get_user_by_email,
    list_entries,
    list_mcp_tokens,
    save_mcp_token,
    save_user,
    upsert_entry,
)
from app import agent, insights as insights_engine
from app.alerts import report_error
from app.agent import answer_question
from app.insights import compute_stats, generate_insight
from app.limits import AI_DAILY_LIMIT, claim_ai_call, usage_today
from app.mcp_server import MCPEndpoint, hash_token, mcp_lifespan, new_token
from app.models import (
    AskRequest,
    DeleteAccountRequest,
    EntryIn,
    ForgotPasswordRequest,
    MCPTokenCreate,
    ReminderSettings,
    RefreshRequest,
    ResetPasswordRequest,
    User,
    VerifyEmailRequest,
    DisplayName,
    WeeklySummarySettings,
)
from app.password_reset import complete_reset, request_reset
from app.reminders import run_reminders, unsubscribe, valid_timezone
from app.usage_report import send_weekly_report
from app.verification import confirm_email, is_verified, send_verification

MAX_MCP_TOKENS = 5


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # The MCP transport handles requests inside the session manager's task group.
    await ensure_indexes()
    async with mcp_lifespan():
        yield


MAX_FAILED_LOGINS = 5
LOGIN_WINDOW_SECONDS = 15 * 60

app = FastAPI(title="Life Companion API", version="2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    # Only our own web app (production, Vercel previews) and local development may call the API from a browser.
    allow_origin_regex=r"https://life-companion-web[a-z0-9-]*\.vercel\.app|http://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    """Any error we didn't plan for: email an alert (app/alerts.py) and give the user a plain message."""
    route = request.scope.get("route")
    where = f"{request.method} {getattr(route, 'path', request.url.path)}"  # the route pattern, not user values
    await report_error(exc, where)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on our side. Please try again."})


def _tokens(email: str, user_id: str, message: str) -> dict:
    return {
        "message": message,
        "user_id": user_id,
        "email": email,
        "access_token": create_access_token(email),
        "refresh_token": create_refresh_token(email),
        "token_type": "bearer",
    }


@app.get("/")
async def root():
    return {"message": "Life Companion API", "version": "2.0", "docs": "/docs"}


@app.get("/health")
async def health():
    return {"status": "ok"}


# ---------- auth ----------

@app.post("/api/auth/signup", status_code=status.HTTP_201_CREATED)
async def signup(user: User):
    email = user.email.strip().lower()
    if await get_user_by_email(email):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user_id = await save_user({"email": email, "password": hash_password(user.password), "email_verified": False})
    await send_verification(email)  # never raises; they can resend from the dashboard
    return _tokens(email, user_id, "User created successfully")


@app.post("/api/auth/login")
async def login(user: User):
    email = user.email.strip().lower()
    now = time.time()
    # Brute-force protection: same rule for every email, registered or not, so it reveals nothing.
    if await count_failed_logins(email, now - LOGIN_WINDOW_SECONDS) >= MAX_FAILED_LOGINS:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many wrong passwords. Try again in 15 minutes, or reset your password.",
        )
    existing = await get_user_by_email(email)
    if not existing or not verify_password(user.password, existing["password"]):
        await record_failed_login(email, now)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    await clear_failed_logins(email)
    return _tokens(email, str(existing["_id"]), "Login successful")


@app.post("/api/auth/refresh")
async def refresh(body: RefreshRequest):
    payload = decode_token_payload(body.refresh_token, "refresh")
    email = payload["sub"]
    user = await get_user_by_email(email)
    # deleted account, or a session started before the latest password reset
    if not user or payload.get("iat", 0) < user.get("password_changed_at", 0):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired. Please log in again.")
    return {"access_token": create_access_token(email), "token_type": "bearer"}


@app.post("/api/auth/forgot-password")
async def forgot_password(body: ForgotPasswordRequest):
    """Email a reset link if the account exists. Same answer either way."""
    await request_reset(body.email.strip().lower())
    return {"message": "If an account exists for that email, we've sent a link to reset the password."}


@app.post("/api/auth/reset-password")
async def reset_password(body: ResetPasswordRequest):
    if not await complete_reset(body.token, body.new_password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This reset link is invalid or has expired. Ask for a new one.")
    return {"message": "Password changed. You can log in now."}


@app.post("/api/auth/verify-email")
async def verify_email_address(body: VerifyEmailRequest):
    """No login needed: the signed link proves which account it's for."""
    if not await confirm_email(body.token):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This link is invalid or has expired. Log in and tap Resend for a new one.")
    return {"message": "Email confirmed. Thank you!"}


@app.get("/api/me")
async def me(email: str = Depends(current_user)):
    user = await get_user_by_email(email) or {}
    reminders = user.get("reminders") or {"enabled": False, "timezone": None}
    return {
        "email": email,
        "email_verified": is_verified(user),
        "name": user.get("display_name") or "",
        "ai_usage": await usage_today(email),
        "reminders": reminders,
        "weekly_summary": bool(user.get("weekly_summary")),
    }


@app.get("/api/me/export")
async def export_my_data(email: str = Depends(current_user)):
    """Everything we store that the user wrote or chose, as JSON. Never passwords or token hashes."""
    user = await get_user_by_email(email) or {}
    created = user["_id"].generation_time.isoformat() if hasattr(user.get("_id"), "generation_time") else None
    reminders = user.get("reminders") or {"enabled": False, "timezone": None}
    entries = await all_entries(email)
    return {
        "app": "Life Companion",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "account": {
            "email": email,
            "name": user.get("display_name") or "",
            "email_verified": is_verified(user),
            "created_at": created,
            "reminders": {"enabled": bool(reminders.get("enabled")), "timezone": reminders.get("timezone")},
            "weekly_summary": bool(user.get("weekly_summary")),
        },
        "entries": entries,
        "entry_count": len(entries),
    }


@app.put("/api/me/name")
async def update_name(body: DisplayName, email: str = Depends(current_user)):
    """What the dashboard greeting calls you. Optional; an empty name removes it."""
    name = " ".join(body.name.split())  # trim and collapse spaces
    if name:
        await get_db().users.update_one({"email": email}, {"$set": {"display_name": name}})
    else:
        await get_db().users.update_one({"email": email}, {"$unset": {"display_name": ""}})
    return {"name": name}


@app.post("/api/me/resend-verification")
async def resend_verification(email: str = Depends(current_user)):
    result = await send_verification(email)
    if result == "limited":
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "We've sent a few already. Check your spam folder, or try again in an hour.")
    if result == "failed":
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "We couldn't send the email right now. Please try again later.")
    if result == "already":
        return {"message": "Your email is already confirmed."}
    return {"message": "Sent. Check your inbox for an email from Life Companion."}


@app.put("/api/me/reminders")
async def update_reminders(body: ReminderSettings, email: str = Depends(current_user)):
    if not valid_timezone(body.timezone):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Unknown time zone")
    await set_reminder_settings(email, body.enabled, body.timezone)
    return {"reminders": {"enabled": body.enabled, "timezone": body.timezone}}


@app.put("/api/me/weekly-summary")
async def update_weekly_summary(body: WeeklySummarySettings, email: str = Depends(current_user)):
    await set_weekly_summary(email, body.enabled)
    return {"weekly_summary": body.enabled}


@app.get("/api/cron/reminders", include_in_schema=False)
async def cron_reminders(request: Request):
    """Called once a day by Vercel Cron, which sends `Authorization: Bearer $CRON_SECRET`."""
    secret = os.getenv("CRON_SECRET")
    if not secret or request.headers.get("authorization") != f"Bearer {secret}":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unauthorized")
    counts = await run_reminders()
    try:  # Mondays: the weekly usage summary (app/usage_report.py); never blocks reminders
        counts["weekly_report"] = await send_weekly_report()
    except Exception as exc:
        print(f"Weekly report not sent: {exc!r}")
        counts["weekly_report"] = "failed"
    try:  # Mondays: users' own weekly summaries (app/weekly_summary.py); never blocks reminders
        counts["weekly_summaries"] = await send_weekly_summaries()
    except Exception as exc:
        print(f"Weekly summaries not sent: {exc!r}")
        counts["weekly_summaries"] = "failed"
    return counts


@app.get("/api/reminders/unsubscribe", response_class=HTMLResponse, include_in_schema=False)
async def reminders_unsubscribe(token: str = ""):
    ok = await unsubscribe(token)
    message = ("Daily reminders are off. You can turn them back on in Account in the app."
               if ok else "This link isn't valid anymore. You can turn reminders off in Account in the app.")
    return HTMLResponse(
        "<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'>"
        "<title>Life Companion</title><body style='font-family:system-ui,sans-serif;max-width:480px;"
        "margin:15vh auto;padding:0 20px;color:#1d2b2a'>"
        f"<h1 style='font-size:1.4rem'>Life Companion</h1><p>{message}</p>"
        "<p><a href='https://life-companion-web.vercel.app' style='color:#2f6f62'>Open the app</a></p></body>",
        status_code=200 if ok else 400,
    )


@app.get("/api/weekly/unsubscribe", response_class=HTMLResponse, include_in_schema=False)
async def weekly_summary_unsubscribe(token: str = ""):
    ok = await weekly_unsubscribe(token)
    message = ("The weekly summary is off. You can turn it back on in Account in the app."
               if ok else "This link isn't valid anymore. You can turn the weekly summary off in Account in the app.")
    return HTMLResponse(
        "<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'>"
        "<title>Life Companion</title><body style='font-family:system-ui,sans-serif;max-width:480px;"
        "margin:15vh auto;padding:0 20px;color:#1d2b2a'>"
        f"<h1 style='font-size:1.4rem'>Life Companion</h1><p>{message}</p>"
        "<p><a href='https://life-companion-web.vercel.app' style='color:#2f6f62'>Open the app</a></p></body>",
        status_code=200 if ok else 400,
    )


@app.delete("/api/me")
async def delete_my_account(body: DeleteAccountRequest, email: str = Depends(current_user)):
    """Permanently delete the account and everything stored for it (check-ins, MCP tokens, AI usage)."""
    user = await get_user_by_email(email)
    if not user or not verify_password(body.password, user["password"]):
        # 403, not 401: the session is fine, the password is wrong (401 would trigger a token refresh)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Password is incorrect")
    removed = await delete_user_data(email)
    return {"message": "Account deleted", "removed": removed}


# ---------- daily check-ins (always scoped to the logged-in user) ----------

@app.get("/api/entries")
async def get_my_entries(limit: int = 60, email: str = Depends(current_user)):
    entries = await list_entries(email, limit=max(1, min(limit, 365)))
    return {"entries": entries, "stats": compute_stats(entries)}


@app.post("/api/entries")
async def save_my_entry(entry: EntryIn, email: str = Depends(current_user)):
    data = entry.model_dump()
    data["date"] = entry.date.isoformat()
    saved = await upsert_entry(email, data)
    return {"message": "Check-in saved", "entry": saved}


@app.delete("/api/entries/{date}")
async def delete_my_entry(date: str, email: str = Depends(current_user)):
    if not await delete_entry(email, date):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No check-in for that date")
    return {"message": "Check-in deleted"}


# ---------- AI insights ----------

LIMIT_NOTE = (f"You've used today's {AI_DAILY_LIMIT} AI answers, so this one is the built-in version. "
              "The limit resets at midnight UTC.")


async def _allow_claude(email: str, would_call_claude: bool) -> bool:
    """Only calls that would reach Claude count toward the daily limit."""
    return (not would_call_claude) or await claim_ai_call(email)


@app.post("/api/insights")
async def insights(email: str = Depends(current_user)):
    entries = await list_entries(email, limit=14)
    allowed = await _allow_claude(email, insights_engine.claude_ready(entries))
    result = await generate_insight(entries, allow_claude=allowed)
    return result if allowed else {**result, "limit_reached": True, "note": LIMIT_NOTE}


@app.post("/api/ask")
async def ask(body: AskRequest, email: str = Depends(current_user)):
    """Ask a question about your own check-ins. Claude looks things up with read-only tools."""
    history = [t.model_dump() for t in body.history]
    allowed = await _allow_claude(email, agent.claude_ready())
    result = await answer_question(email, body.question.strip(), history, allow_claude=allowed)
    return result if allowed else {**result, "limit_reached": True, "note": LIMIT_NOTE}


# ---------- MCP: personal access tokens and the /mcp endpoint ----------

def _token_view(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "hint": doc["hint"],
        "created_at": doc["created_at"],
        "last_used_at": doc.get("last_used_at"),
    }


@app.get("/api/mcp/tokens")
async def get_mcp_tokens(email: str = Depends(current_user)):
    return {"tokens": [_token_view(t) for t in await list_mcp_tokens(email)]}


@app.post("/api/mcp/tokens", status_code=status.HTTP_201_CREATED)
async def create_mcp_token(body: MCPTokenCreate, email: str = Depends(current_user)):
    """Create a token for an MCP client. The token itself is shown once and only its hash is stored."""
    if len(await list_mcp_tokens(email)) >= MAX_MCP_TOKENS:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"You can have up to {MAX_MCP_TOKENS} tokens. Revoke one first.")
    token = new_token()
    doc = {
        "user_email": email,
        "name": body.name.strip(),
        "token_hash": hash_token(token),
        "hint": token[-4:],
        "created_at": datetime.now(timezone.utc),
        "last_used_at": None,
    }
    doc["_id"] = await save_mcp_token(doc)
    return {**_token_view(doc), "token": token}


@app.delete("/api/mcp/tokens/{token_id}")
async def revoke_mcp_token(token_id: str, email: str = Depends(current_user)):
    if not await delete_mcp_token(email, token_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such token")
    return {"message": "Token revoked"}


app.add_route("/mcp", MCPEndpoint(), methods=["GET", "POST", "DELETE"], include_in_schema=False)
