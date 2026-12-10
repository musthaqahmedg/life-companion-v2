"""Password hashing, JWT creation, and the `current_user` dependency."""
import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY") or ""
if not SECRET_KEY:
    if os.getenv("VERCEL"):
        # Never run a deployed app with a guessable signing key: anyone could forge logins.
        raise RuntimeError("SECRET_KEY must be set on the server")
    SECRET_KEY = "dev-only-secret-change-me"  # local development and tests only
ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 30
REFRESH_TOKEN_DAYS = 7


def hash_password(password: str) -> str:
    # bcrypt only uses the first 72 bytes
    return bcrypt.hashpw(password[:72].encode(), bcrypt.gensalt()).decode()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password[:72].encode(), hashed_password.encode())


def _make_token(email: str, kind: str, lifetime: timedelta) -> str:
    now = datetime.now(timezone.utc)
    # iat (issued at) lets the refresh route reject tokens issued before a password reset
    payload = {"sub": email, "type": kind, "iat": now, "exp": now + lifetime}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def create_access_token(email: str) -> str:
    return _make_token(email, "access", timedelta(minutes=ACCESS_TOKEN_MINUTES))


def create_refresh_token(email: str) -> str:
    return _make_token(email, "refresh", timedelta(days=REFRESH_TOKEN_DAYS))


def decode_token(token: str, expected_type: str) -> str:
    """Return the email inside a valid token of the expected type, or raise 401."""
    return decode_token_payload(token, expected_type)["sub"]


def decode_token_payload(token: str, expected_type: str) -> dict:
    """Return the full payload of a valid token of the expected type, or raise 401."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Session expired or invalid. Please log in again.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise unauthorized
    if payload.get("type") != expected_type or not payload.get("sub"):
        raise unauthorized
    return payload


bearer = HTTPBearer(auto_error=False)


async def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    """FastAPI dependency: the logged-in user's email, from `Authorization: Bearer <token>`."""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not logged in.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return decode_token(credentials.credentials, "access")
