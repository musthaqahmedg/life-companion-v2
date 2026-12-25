"""Run the API locally with a throwaway in-memory database (no MongoDB, no email, no AI keys).

Used by the end-to-end smoke test (e2e/smoke_test.py); handy for trying the app on a laptop too:
    cd backend && python scripts/dev_server.py        # http://localhost:8000
Everything is lost when it stops. Emails are skipped and AI answers fall back to built-in ones.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
for key in ("MONGO_URL", "GMAIL_APP_PASSWORD", "GROQ_API_KEY", "ANTHROPIC_API_KEY", "VERCEL"):
    os.environ.pop(key, None)  # never touch real services from a local test run

import uvicorn  # noqa: E402
from mongomock_motor import AsyncMongoMockClient  # noqa: E402

import app.database as database  # noqa: E402

database._client = AsyncMongoMockClient()

if __name__ == "__main__":
    from app.main import app
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8000")), log_level="warning")
