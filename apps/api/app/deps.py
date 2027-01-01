"""Authenticated FastAPI dependencies, RBAC guards, and safe logging utilities."""

from dataclasses import dataclass
import time

from fastapi import Request

from .storage import account, deny, digest, get_guest_workspace, load, transaction

GUEST_COOKIE = "br_guest"

SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "cookie",
        "password",
        "token",
        "secret",
        "recovery",
        "code",
        "raw_text",
        "api_key",
        "supabase_server_secret",
        "groq_api_key",
    }
)


@dataclass(frozen=True)
class AuthenticatedUser:
    email: str


def extract_bearer(req: Request) -> str:
    header = req.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return ""


def current_user_email(db, req: Request) -> str:
    return account(db, req.cookies.get("br", ""), extract_bearer(req))


def current_guest_workspace(db, req: Request) -> dict | None:
    return get_guest_workspace(db, req.cookies.get(GUEST_COOKIE, ""))


def current_actor(db, req: Request) -> str:
    try:
        return current_user_email(db, req)
    except Exception:
        gw = current_guest_workspace(db, req)
        if gw:
            return gw["owner_key"]
        deny("Sign in again to continue.", 401)


def get_current_user(req: Request) -> AuthenticatedUser:
    with transaction() as db:
        email = current_user_email(db, req)
        return AuthenticatedUser(email=email)


def require_project_access(
    db, pid: str, req: Request, roles=("owner", "editor", "viewer")
) -> tuple[dict, str]:
    actor = current_actor(db, req)
    p = load(db, pid, actor, required_roles=roles)
    return p, actor


def verify_review_link(db, token_hash: str) -> dict:
    row = db("select project, expires from links where id=?", token_hash).fetchone()
    if not row or row[1] <= time.time():
        deny("This link has expired or was revoked. Request a fresh link.", 410)
    p = load(db, row[0])
    if not p["review"] or p["review"]["link"] != token_hash:
        deny("Link revoked.", 410)
    return p


def verify_guest_session(db, req: Request) -> dict:
    bearer = extract_bearer(req)
    if not bearer:
        deny("Review unavailable. Reopen your private invitation.", 410)
    row = db("select link from guests where id=?", digest(bearer)).fetchone()
    if not row:
        deny("Review unavailable. Reopen your private invitation.", 410)
    return verify_review_link(db, row[0])


def redact_for_log(payload: dict) -> dict:
    """Return a copy with sensitive credentials, tokens, and raw messages redacted."""
    clean = {}
    for k, v in payload.items():
        if k.lower() in SENSITIVE_KEYS:
            clean[k] = "[REDACTED]"
        elif isinstance(v, dict):
            clean[k] = redact_for_log(v)
        else:
            clean[k] = v
    return clean
