"""ASGI entry point for the packaged Vercel service."""
import os
from urllib.parse import urlsplit

from fastapi.responses import JSONResponse


def allowed_origins():
    names = ["VERCEL_URL", "VERCEL_BRANCH_URL"]
    if os.getenv("VERCEL_ENV") == "production":
        names.append("VERCEL_PROJECT_PRODUCTION_URL")
    origins = ["https://" + os.environ[key] for key in names if os.getenv(key)]
    for value in os.getenv("APP_ORIGIN", "").split(","):
        value = value.strip().rstrip("/")
        if value:
            url = urlsplit(value)
            if url.scheme != "https" or not url.hostname or "*" in value or url.path or url.query or url.fragment or url.username:
                raise ValueError("APP_ORIGIN requires exact HTTPS origins")
            origins.append(value)
    return ",".join(origins) or "https://unconfigured.invalid"


os.environ["APP_ORIGIN"] = allowed_origins()
from app.server import app, error

configured = all(os.getenv(k, "").strip() for k in (
    "DATABASE_URL", "SUPABASE_URL", "SUPABASE_SERVER_SECRET"
))


@app.middleware("http")
async def hosted_storage(request, call_next):
    path = request.url.path
    if not configured:
        if path == "/health" and request.method == "GET":
            return JSONResponse(
                {"ok": True, "storage": "disabled", "auth": "guest"},
                headers={"Cache-Control": "no-store"},
            )
        if path == "/api/v1/me" and request.method == "GET":
            return JSONResponse(
                {"email": "", "remote": False, "guest": False, "guest_expires": None, "storage": "disabled"},
                headers={"Cache-Control": "no-store"},
            )
        if path not in {"/health", "/api/v1/analyze", "/api/v1/calculate"}:
            return error(503, "Guest mode. Configure Supabase to enable accounts and saved projects.")
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response
