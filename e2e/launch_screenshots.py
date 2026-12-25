"""Launch screenshots: the real app at phone size, filled with 4 weeks of sample check-ins.

Uses the same throwaway local setup as smoke_test.py (in-memory database, nothing real touched),
signs up a demo user, adds sample data through the API, then captures the dashboard in light and
dark mode, the mood ribbon and the trends chart. Output: e2e/screenshots/launch/.
    python e2e/launch_screenshots.py
"""
import json
import secrets
import shutil
import os
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from smoke_test import API, WEB, start_servers  # noqa: E402

OUT = Path(__file__).resolve().parent / "screenshots" / "launch"
NAME = "Alex"
# 28 days, oldest first: a slow week, then more sleep and movement, and mood follows.
MOOD = [5, 6, 4, 3, 5, 6, 7, 7, 6, 8, 7, 5, 4, 6, 7, 8, 8, 9, 7, 6, 7, 8, 9, 8, 7, 9, 9, 8]
SLEEP = [6, 6.5, 5.5, 5, 6, 7, 7.5, 7, 6.5, 8, 7.5, 6, 5.5, 7, 7.5, 8, 8, 8.5, 7, 6.5, 7.5, 8, 8.5, 8, 7, 8.5, 8, 8]
MOVE = [0, 20, 0, 0, 15, 30, 45, 30, 20, 60, 40, 0, 0, 30, 30, 45, 60, 50, 20, 15, 40, 45, 60, 30, 30, 60, 45, 40]
NOTES = {3: "Rough night, deadline stress.", 9: "Long walk by the river, felt lighter.", 17: "Best sleep in weeks.", 27: "Morning run, good day."}


def call(path, body=None, token=None, method=None):
    req = urllib.request.Request(API + path, method=method or ("POST" if body is not None else "GET"))
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(req, data) as r:
        return json.loads(r.read())


def seed():
    email = f"alex+{secrets.token_hex(3)}@example.com"
    password = "Demo-" + secrets.token_urlsafe(9)  # throwaway, local in-memory database only
    tokens = call("/api/auth/signup", {"email": email, "password": password})
    access = tokens["access_token"]
    from app.verification import verification_token  # same dev-only key as the local server
    call("/api/auth/verify-email", {"token": verification_token(email)})
    call("/api/me/name", {"name": NAME}, access, method="PUT")
    today = date.today()
    for i, mood in enumerate(MOOD):
        day = today - timedelta(days=len(MOOD) - 1 - i)
        call("/api/entries", {"date": day.isoformat(), "mood_score": mood, "sleep_hours": SLEEP[i],
                              "exercise_minutes": MOVE[i], "notes": NOTES.get(i, "")}, access)
    return {"access_token": access, "refresh_token": tokens["refresh_token"], "email": email}


def capture(session):
    chrome = os.getenv("CHROME_PATH") or shutil.which("google-chrome")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        for scheme in ("light", "dark"):
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3, color_scheme=scheme)
            page = ctx.new_page()
            page.goto(WEB)
            page.evaluate("s => { for (const [k, v] of Object.entries(s)) localStorage.setItem(k, v) }", session)
            page.reload()
            page.locator("h1.hello").wait_for()
            page.wait_for_timeout(800)
            page.screenshot(path=OUT / f"1-dashboard-{scheme}.png")
            if scheme == "light":
                page.locator("section.trend").scroll_into_view_if_needed()
                page.evaluate("document.querySelector('section.trend').scrollIntoView({block: 'start'})")
                page.wait_for_timeout(400)
                page.screenshot(path=OUT / "2-mood-ribbon.png")
                page.evaluate("document.querySelector('section.trends').scrollIntoView({block: 'start'})")
                page.wait_for_timeout(600)
                page.screenshot(path=OUT / "3-trends.png")
            ctx.close()
        browser.close()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    procs = start_servers()
    try:
        capture(seed())
        print("Saved:", *sorted(f.name for f in OUT.glob("*.png")), sep="\n  ")
    finally:
        for proc in procs:
            proc.terminate()
