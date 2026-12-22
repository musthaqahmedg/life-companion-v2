"""Sends email through Gmail (SMTP + an App Password).

Free and needs no domain. Configure on the API project:
  GMAIL_APP_PASSWORD   16-character App Password of the sending Gmail account (required)
  GMAIL_ADDRESS        sending account (default: Life Companion's own address)
  FRONTEND_URL         where links in emails point (default: the live web app)

If the password isn't set, nothing is sent and send_email returns False, so the app keeps working.
"""
import asyncio
import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from dotenv import load_dotenv

load_dotenv()

GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS", "lifecompanion.maginfosystems@gmail.com")
GMAIL_APP_PASSWORD = (os.getenv("GMAIL_APP_PASSWORD") or "").replace(" ", "")
FRONTEND_URL = os.getenv("FRONTEND_URL", "https://life-companion-web.vercel.app").rstrip("/")
SENDER_NAME = "Life Companion"


def email_configured() -> bool:
    return bool(GMAIL_APP_PASSWORD)


def _send_sync(to: str, subject: str, text: str, html: str, headers: dict | None = None) -> None:
    msg = EmailMessage()
    msg["From"] = formataddr((SENDER_NAME, GMAIL_ADDRESS))
    msg["To"] = to
    msg["Subject"] = subject
    for name, value in (headers or {}).items():
        msg[name] = value
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=15) as smtp:
        smtp.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        smtp.send_message(msg)


async def send_email(to: str, subject: str, text: str, html: str, headers: dict | None = None) -> bool:
    """Send one email. Returns False (and logs) instead of raising, so callers never crash."""
    if not email_configured():
        print("Email not sent: GMAIL_APP_PASSWORD is not set")
        return False
    try:
        await asyncio.to_thread(_send_sync, to, subject, text, html, headers)
        return True
    except Exception as exc:  # network, auth or provider errors
        print(f"Email to {to} failed: {exc!r}")
        return False


def reset_email(link: str, minutes: int) -> tuple[str, str, str]:
    subject = "Reset your Life Companion password"
    text = (
        "Someone asked to reset the password for your Life Companion account.\n\n"
        f"Choose a new password here (the link works once, for {minutes} minutes):\n{link}\n\n"
        "If this wasn't you, ignore this email. Your password stays the same.\n"
    )
    html = f"""\
<div style="font-family:system-ui,sans-serif;font-size:16px;line-height:1.5;color:#1d2b2a;max-width:480px">
  <p>Someone asked to reset the password for your <strong>Life Companion</strong> account.</p>
  <p><a href="{link}" style="display:inline-block;background:#2f6f62;color:#fff;padding:12px 20px;border-radius:6px;text-decoration:none;font-weight:700">Choose a new password</a></p>
  <p style="color:#4f605d;font-size:14px">The link works once, for {minutes} minutes. If the button doesn't work, copy this link:<br>{link}</p>
  <p style="color:#4f605d;font-size:14px">If this wasn't you, ignore this email. Your password stays the same.</p>
</div>"""
    return subject, text, html


def reminder_email(app_link: str, unsubscribe_link: str) -> tuple[str, str, str]:
    subject = "A minute for today's check-in?"
    text = (
        "You haven't logged today's check-in on Life Companion yet.\n\n"
        f"It takes about a minute: {app_link}\n\n"
        f"Don't want these reminders? Turn them off: {unsubscribe_link}\n"
    )
    html = f"""\
<div style="font-family:system-ui,sans-serif;font-size:16px;line-height:1.5;color:#1d2b2a;max-width:480px">
  <p>You haven't logged today's check-in on <strong>Life Companion</strong> yet. It takes about a minute.</p>
  <p><a href="{app_link}" style="display:inline-block;background:#2f6f62;color:#fff;padding:12px 20px;border-radius:6px;text-decoration:none;font-weight:700">Check in now</a></p>
  <p style="color:#4f605d;font-size:13px">You're getting this because you turned on daily reminders.
  <a href="{unsubscribe_link}" style="color:#4f605d">Turn them off</a>.</p>
</div>"""
    return subject, text, html


def verify_email(link: str, days: int) -> tuple[str, str, str]:
    subject = "Confirm your email for Life Companion"
    text = (
        "Welcome to Life Companion!\n\n"
        f"Please confirm this is your email address (the link works for {days} days):\n{link}\n\n"
        "If you didn't create an account, ignore this email and nothing will happen.\n"
    )
    html = f"""\
<div style="font-family:system-ui,sans-serif;font-size:16px;line-height:1.5;color:#1d2b2a;max-width:480px">
  <p>Welcome to <strong>Life Companion</strong>! Please confirm this is your email address.</p>
  <p><a href="{link}" style="display:inline-block;background:#2f6f62;color:#fff;padding:12px 20px;border-radius:6px;text-decoration:none;font-weight:700">Confirm my email</a></p>
  <p style="color:#4f605d;font-size:14px">The link works for {days} days. If the button doesn't work, copy this link:<br>{link}</p>
  <p style="color:#4f605d;font-size:14px">If you didn't create an account, ignore this email and nothing will happen.</p>
</div>"""
    return subject, text, html
