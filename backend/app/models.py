from datetime import date as Date
from typing import Literal

from pydantic import BaseModel, Field


class User(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=8, max_length=72)


class RefreshRequest(BaseModel):
    refresh_token: str


class EntryIn(BaseModel):
    """A daily check-in. The owner comes from the login token, never the request body."""
    date: Date = Field(default_factory=Date.today)
    mood_score: int = Field(..., ge=1, le=10)
    sleep_hours: float = Field(..., ge=0, le=24)
    exercise_minutes: int = Field(0, ge=0, le=1440)
    notes: str = Field("", max_length=1000)


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=4000)


class AskRequest(BaseModel):
    """A question for the Ask agent, with the earlier turns of the conversation."""
    question: str = Field(..., min_length=2, max_length=500)
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)


class MCPTokenCreate(BaseModel):
    """A label for a new MCP access token, e.g. 'Laptop - Claude Code'."""
    name: str = Field("Claude", min_length=1, max_length=60)


class DeleteAccountRequest(BaseModel):
    """Account deletion needs the password again, so a stolen session can't wipe the account."""
    password: str = Field(..., min_length=1, max_length=72)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=20, max_length=200)
    new_password: str = Field(..., min_length=8, max_length=72)


class ReminderSettings(BaseModel):
    enabled: bool
    timezone: str = Field("Asia/Kolkata", min_length=1, max_length=64)  # IANA name, e.g. "Asia/Kolkata"


class WeeklySummarySettings(BaseModel):
    enabled: bool


class VerifyEmailRequest(BaseModel):
    token: str = Field(..., min_length=20, max_length=500)


class DisplayName(BaseModel):
    name: str = Field("", max_length=40)  # empty clears it
