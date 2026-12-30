"""MongoDB access. All entry queries are scoped to a single user."""
import os

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import DESCENDING

load_dotenv()

MONGO_URL = os.getenv("MONGO_URL")
DB_NAME = "life_companion"

# Created lazily on first use, so importing the app never needs a database.
# Tests replace this with an in-memory client.
_client = None


def get_db():
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(MONGO_URL, serverSelectionTimeoutMS=8000)
    return _client[DB_NAME]


# ---------- users ----------

async def save_user(user_data: dict) -> str:
    result = await get_db().users.insert_one(user_data)
    return str(result.inserted_id)


async def get_user_by_email(email: str):
    return await get_db().users.find_one({"email": email})


# ---------- daily entries ----------

def _clean(entry: dict) -> dict:
    entry["_id"] = str(entry["_id"])
    return entry


async def upsert_entry(user_email: str, entry: dict) -> dict:
    """One check-in per user per day: logging the same date again updates it."""
    db = get_db()
    await db.entries.update_one(
        {"user_email": user_email, "date": entry["date"]},
        {"$set": {**entry, "user_email": user_email}},
        upsert=True,
    )
    saved = await db.entries.find_one({"user_email": user_email, "date": entry["date"]})
    return _clean(saved)


async def list_entries(user_email: str, limit: int = 60) -> list[dict]:
    cursor = (
        get_db().entries.find({"user_email": user_email})
        .sort("date", DESCENDING)
        .limit(limit)
    )
    return [_clean(e) for e in await cursor.to_list(length=limit)]


async def all_entries(user_email: str) -> list[dict]:
    """Every check-in for one user, oldest first (for "Download my data")."""
    cursor = get_db().entries.find({"user_email": user_email}, {"_id": 0, "user_email": 0}).sort("date", 1)
    return await cursor.to_list(length=None)


async def delete_entry(user_email: str, date: str) -> bool:
    result = await get_db().entries.delete_one({"user_email": user_email, "date": date})
    return result.deleted_count == 1


# ---------- MCP access tokens (only a SHA-256 hash of each token is stored) ----------

async def save_mcp_token(doc: dict) -> str:
    result = await get_db().mcp_tokens.insert_one(doc)
    return str(result.inserted_id)


async def list_mcp_tokens(user_email: str) -> list[dict]:
    cursor = get_db().mcp_tokens.find({"user_email": user_email}).sort("created_at", DESCENDING)
    return await cursor.to_list(length=50)


async def find_mcp_token(token_hash: str):
    return await get_db().mcp_tokens.find_one({"token_hash": token_hash})


async def touch_mcp_token(token_hash: str, when) -> None:
    await get_db().mcp_tokens.update_one({"token_hash": token_hash}, {"$set": {"last_used_at": when}})


async def delete_mcp_token(user_email: str, token_id: str) -> bool:
    from bson import ObjectId
    from bson.errors import InvalidId
    try:
        oid = ObjectId(token_id)
    except InvalidId:
        return False
    result = await get_db().mcp_tokens.delete_one({"_id": oid, "user_email": user_email})
    return result.deleted_count == 1


# ---------- AI usage (one counter per user per UTC day) ----------

async def increment_ai_usage(user_email: str, day: str) -> int:
    """Add one AI call to today's counter and return the new count."""
    from pymongo import ReturnDocument
    doc = await get_db().ai_usage.find_one_and_update(
        {"user_email": user_email, "day": day},
        {"$inc": {"count": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return doc["count"]


async def get_ai_usage(user_email: str, day: str) -> int:
    doc = await get_db().ai_usage.find_one({"user_email": user_email, "day": day})
    return doc["count"] if doc else 0


# ---------- account deletion ----------

async def delete_user_data(user_email: str) -> dict:
    """Delete everything stored for this user. Returns how many records went from each collection."""
    db = get_db()
    removed = {}
    for name in ("entries", "mcp_tokens", "ai_usage", "password_resets", "login_failures"):
        result = await db[name].delete_many({"user_email": user_email})
        removed[name] = result.deleted_count
    result = await db.users.delete_one({"email": user_email})
    removed["users"] = result.deleted_count
    return removed


# ---------- password resets (only a hash of each link's token is stored) ----------

async def save_password_reset(doc: dict) -> None:
    await get_db().password_resets.insert_one(doc)


async def count_recent_resets(user_email: str, since: float) -> int:
    return await get_db().password_resets.count_documents({"user_email": user_email, "created_at": {"$gte": since}})


async def use_password_reset(token_hash: str, now: float):
    """Mark a valid, unused, unexpired reset as used and return it; None if there is no such reset.
    Done in one atomic update so a link can't be used twice."""
    return await get_db().password_resets.find_one_and_update(
        {"token_hash": token_hash, "used": False, "expires_at": {"$gt": now}},
        {"$set": {"used": True, "used_at": now}},
    )


async def set_password(user_email: str, password_hash: str, changed_at: float) -> None:
    db = get_db()
    await db.users.update_one(
        {"email": user_email},
        {"$set": {"password": password_hash, "password_changed_at": changed_at}},
    )
    # any other outstanding links for this user stop working
    await db.password_resets.update_many({"user_email": user_email, "used": False}, {"$set": {"used": True}})


# ---------- daily reminders (settings live on the user document) ----------

async def set_reminder_settings(user_email: str, enabled: bool, timezone_name: str) -> None:
    await get_db().users.update_one(
        {"email": user_email},
        {"$set": {"reminders": {"enabled": enabled, "timezone": timezone_name}}},
    )


async def users_with_reminders() -> list[dict]:
    cursor = get_db().users.find({"reminders.enabled": True}, {"email": 1, "reminders": 1, "last_reminded_on": 1, "email_verified": 1})
    return await cursor.to_list(length=None)


async def has_entry_on(user_email: str, date: str) -> bool:
    return await get_db().entries.count_documents({"user_email": user_email, "date": date}, limit=1) > 0


async def mark_reminded(user_email: str, date: str) -> None:
    await get_db().users.update_one({"email": user_email}, {"$set": {"last_reminded_on": date}})


async def disable_reminders(user_email: str) -> None:
    await get_db().users.update_one({"email": user_email}, {"$set": {"reminders.enabled": False}})


# ---------- failed logins (for brute-force protection) ----------

async def record_failed_login(user_email: str, at: float) -> None:
    await get_db().login_failures.insert_one({"user_email": user_email, "at": at})


async def count_failed_logins(user_email: str, since: float) -> int:
    return await get_db().login_failures.count_documents({"user_email": user_email, "at": {"$gte": since}})


async def clear_failed_logins(user_email: str) -> None:
    await get_db().login_failures.delete_many({"user_email": user_email})


# ---------- indexes ----------

async def ensure_indexes() -> None:
    """Database rules and lookups. Safe to run on every start; failures are logged, never fatal."""
    db = get_db()
    specs = [
        (db.users, [("email", 1)], {"unique": True}),               # one account per email
        # one check-in per day; only for entries with an owner (very early test data has none)
        (db.entries, [("user_email", 1), ("date", -1)],
         {"unique": True, "partialFilterExpression": {"user_email": {"$type": "string"}}}),
        (db.password_resets, [("token_hash", 1)], {}),
        (db.login_failures, [("user_email", 1), ("at", -1)], {}),
        (db.ai_usage, [("user_email", 1), ("day", 1)], {"unique": True}),
        (db.error_alerts, [("last_sent", 1)], {"expireAfterSeconds": 7 * 24 * 3600}),  # alert history, 7 days
    ]
    for collection, keys, opts in specs:
        try:
            await collection.create_index(keys, **opts)
        except Exception as exc:  # e.g. existing duplicates block a unique index
            print(f"Index on {collection.name} {keys} not created: {exc!r}")
