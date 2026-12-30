"""End-to-end smoke test: a real browser uses the real app, start to finish.

Starts the API with a throwaway in-memory database (backend/scripts/dev_server.py) and the
website (Vite dev server), then, at phone size, signs up a new user and checks: the welcome card
and "confirm your email" banner, setting a display name, saving a check-in, that the name is kept
after a reload, the Developer tools section, and deleting the account. Nothing real is touched.

Run from the repo root (needs Chrome or Playwright's Chromium):
    pip install -r backend/requirements-dev.txt playwright && (cd frontend && npm ci)
    python e2e/smoke_test.py            # screenshots go to e2e/screenshots/
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "e2e" / "screenshots"
API, WEB = "http://127.0.0.1:8765", "http://127.0.0.1:5199"


def wait_for(url, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"{url} didn't start")


def start_servers():
    env = {**os.environ, "PORT": "8765"}
    api = subprocess.Popen([sys.executable, "scripts/dev_server.py"], cwd=ROOT / "backend", env=env)
    web = subprocess.Popen(
        ["npx", "vite", "--host", "127.0.0.1", "--port", "5199", "--strictPort"],
        cwd=ROOT / "frontend", env={**os.environ, "VITE_API_URL": API},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    wait_for(f"{API}/health")
    wait_for(WEB)
    return [api, web]


def run():
    SHOTS.mkdir(parents=True, exist_ok=True)
    email = f"e2e+{secrets.token_hex(3)}@example.com"
    password = "E2e-" + secrets.token_urlsafe(9)  # throwaway, for the in-memory database only
    step = 0

    def shot(page, name):
        nonlocal step
        step += 1
        page.screenshot(path=SHOTS / f"{step:02d}-{name}.png", full_page=False)
        print(f"  ✓ {name}")

    chrome = os.getenv("CHROME_PATH") or shutil.which("google-chrome")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome) if chrome else p.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, accept_downloads=True)
        page.goto(WEB)

        page.get_by_role("tab", name="Create account").click()
        page.get_by_label("Email").fill(email)
        page.get_by_label("Password").fill(password)
        page.get_by_role("button", name="Create account").click()
        expect(page.get_by_role("heading", name="Welcome to Life Companion")).to_be_visible()
        expect(page.get_by_text("Please confirm your email.")).to_be_visible()
        expect(page.locator("h1.hello")).to_contain_text("e2e.")  # "+tag" left out of the greeting
        shot(page, "new-user-welcome")

        name_box = page.get_by_label("What should we call you?")
        name_box.fill("Musthaq")
        page.locator(".name-form").get_by_role("button", name="Save").click()
        expect(page.locator(".name-form")).to_contain_text("Saved.")
        expect(page.locator("h1.hello")).to_contain_text("Musthaq.")
        page.locator("h1.hello").scroll_into_view_if_needed()
        shot(page, "name-in-greeting")

        page.get_by_role("radio", name="7, Good").click()
        page.get_by_label("Sleep (hours)").fill("7")
        page.get_by_label("Exercise (minutes)").fill("30")
        page.get_by_role("button", name="Save check-in").click()
        expect(page.get_by_role("button", name="Update check-in")).to_be_visible()
        expect(page.get_by_role("heading", name="Welcome to Life Companion")).to_have_count(0)
        shot(page, "after-first-check-in")

        page.reload()
        expect(page.locator("h1.hello")).to_contain_text("Musthaq.")
        dev = page.locator("details.dev-tools")
        expect(dev).to_contain_text("Developer tools")
        dev.locator("summary").click()
        expect(page.get_by_role("heading", name="Connect Claude")).to_be_visible()
        print("  ✓ name kept after reload, Developer tools opens")

        weekly = page.get_by_label("Email me a short summary of my week every Monday")
        weekly.click()  # the switch updates once the server has saved it
        expect(page.locator(".account")).to_contain_text("Weekly summary on.")
        expect(weekly).to_be_checked()

        with page.expect_download() as dl:
            page.get_by_role("button", name="Check-ins (spreadsheet)").click()
        csv = open(dl.value.path(), encoding="utf-8").read()
        assert csv.startswith("date,mood_score,sleep_hours,exercise_minutes,notes"), csv
        assert '"7","7","30"' in csv, csv
        with page.expect_download() as dl:
            page.get_by_role("button", name="All my data (JSON)").click()
        data = json.load(open(dl.value.path(), encoding="utf-8"))
        assert data["account"]["name"] == "Musthaq" and data["entry_count"] == 1, data
        assert data["account"]["weekly_summary"] is True, data
        expect(page.locator(".export-row")).to_contain_text("Downloaded 1 check-in.")
        shot(page, "data-downloaded")

        page.get_by_role("button", name="Delete my account").click()
        page.get_by_label("Type your password to confirm").fill(password)
        page.locator(".danger-zone").get_by_role("button", name="Delete my account").click()
        expect(page.get_by_role("tab", name="Log in")).to_be_visible()
        shot(page, "account-deleted")
        browser.close()


if __name__ == "__main__":
    procs = start_servers()
    try:
        run()
        print("\nAll end-to-end checks passed.")
    finally:
        for proc in procs:
            proc.terminate()
