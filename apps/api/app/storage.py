import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager

import httpx
from fastapi import HTTPException


def deny(msg="Access denied", status=403):
    raise HTTPException(status, msg)


def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()


def secret():
    return secrets.token_urlsafe(32)


def password(value, salt):
    return hashlib.scrypt(value.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()


def remote():
    return bool(os.getenv("SUPABASE_URL"))


@contextmanager
def transaction():
    url = os.getenv("DATABASE_URL")
    if url:
        import psycopg

        conn = psycopg.connect(url)
    else:
        conn = sqlite3.connect(os.getenv("DB_PATH", "briefready.db"), timeout=10)

    def sql(q, *args):
        return conn.execute(q.replace("?", "%s") if url else q, args)

    try:
        if not url:
            sql("PRAGMA foreign_keys=ON")
            sql("BEGIN IMMEDIATE")
            for stmt in schema.split(";"):
                if stmt.strip():
                    sql(stmt)
        yield sql
        conn.commit()
    finally:
        conn.close()


schema = """
create table if not exists profiles(email text primary key,salt text,hash text,recovery text);
create table if not exists sessions(id text primary key,email text,expires bigint);
create table if not exists projects(id text primary key,owner text not null,body text not null,rev integer not null,updated text not null);
create table if not exists links(id text primary key,project text references projects(id) on delete cascade,expires bigint);
create table if not exists guests(id text primary key,link text references links(id) on delete cascade);
create index if not exists by_owner on projects(owner);
"""


def account(db, token):
    row = db(
        "select email from sessions where id=? and expires>?",
        digest(token),
        int(time.time()),
    ).fetchone()
    if not row:
        deny("Sign in again to continue.", 401)
    return row[0]


def auth(db, op, a):
    email = a.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(a.password) < 8:
        deny("Enter a valid email and at least eight password characters.", 422)
    code = ""
    if remote():
        endpoint = {
            "register": "signup",
            "login": "token?grant_type=password",
            "reset": "verify",
        }[op]
        headers = {"apikey": os.environ["SUPABASE_SERVER_SECRET"]}
        base = os.environ["SUPABASE_URL"] + "/auth/v1/"
        data = (
            dict(email=email, password=a.password)
            if op != "reset"
            else dict(email=email, token=a.code, type="recovery")
        )
        r = httpx.post(base + endpoint, headers=headers, json=data)
        if not r.is_success:
            deny("Check your details and email confirmation.")
        if not r.json().get("access_token"):
            deny("Confirm your email, then sign in.", 401)
        if op == "reset":
            headers["Authorization"] = "Bearer " + r.json()["access_token"]
            if not httpx.put(
                base + "user", headers=headers, json={"password": a.password}
            ).is_success:
                deny("Could not reset password.")
    else:
        row = db(
            "select salt,hash,recovery from profiles where email=?", email
        ).fetchone()
        if op == "login":
            if not row or not hmac.compare_digest(password(a.password, row[0]), row[1]):
                deny("Check your email and password.", 401)
        else:
            if op == "register" and row:
                deny("Account already exists. Sign in.")
            if op == "reset" and (
                not row or not hmac.compare_digest(row[2], digest(a.code))
            ):
                deny("Invalid recovery code.")
            salt = secret()
            code = secret()
            db(
                "insert into profiles values(?,?,?,?) on conflict(email) do update set salt=excluded.salt,hash=excluded.hash,recovery=excluded.recovery",
                email,
                salt,
                password(a.password, salt),
                digest(code),
            )
    if op == "reset":
        db("delete from sessions where email=?", email)
    token = secret()
    db("delete from sessions where expires<=?", int(time.time()))
    db(
        "insert into sessions values(?,?,?)",
        digest(token),
        email,
        int(time.time()) + 86400,
    )
    return token, dict(email=email, recovery=code)


def load(db, pid, owner=None):
    r = db(
        "select body from projects where id=?"
        + (" for update" if os.getenv("DATABASE_URL") else ""),
        pid,
    ).fetchone()
    if not r:
        deny("Project unavailable.", 404)
    p = json.loads(r[0])
    if owner and p["owner"] != owner:
        deny()
    return p


def save(db, p):
    db(
        "insert into projects values(?,?,?,?,?) on conflict(id) do update set body=excluded.body,rev=excluded.rev,updated=excluded.updated",
        p["id"],
        p["owner"],
        json.dumps(p),
        p["rev"],
        p["updated"],
    )
