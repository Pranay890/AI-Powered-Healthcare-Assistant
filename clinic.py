"""Local, clinic-scoped storage. No original uploads, API keys or raw session tokens."""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field

from labs import differences

router = APIRouter(prefix="/api")
DB = Path(os.getenv("CLINIC_DB", Path(__file__).parent / ".clinic" / "clinic.db"))
COOKIE = "diag_session"
TTL = 8 * 3600
SCHEMA = """
CREATE TABLE IF NOT EXISTS clinics(id INTEGER PRIMARY KEY,name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members(
 id INTEGER PRIMARY KEY,clinic INTEGER REFERENCES clinics(id),name TEXT,login TEXT UNIQUE,
 salt BLOB, verifier BLOB, role TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,member INTEGER REFERENCES members(id),expires INT);
CREATE TABLE IF NOT EXISTS invites(token TEXT PRIMARY KEY,clinic INT,role TEXT,expires INT);
CREATE TABLE IF NOT EXISTS bookmarks(member INT,source TEXT,PRIMARY KEY(member,source));
CREATE TABLE IF NOT EXISTS cases(
 id INTEGER PRIMARY KEY,clinic INT,creator INT,subject TEXT,created INT,payload TEXT,
 state TEXT DEFAULT 'draft',version INT DEFAULT 1);
CREATE INDEX IF NOT EXISTS clinic_history ON cases(clinic,created);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY,record INT REFERENCES cases(id),actor INT REFERENCES members(id),
 action TEXT,comment TEXT,created INT);
"""


@contextmanager
def database():
    DB.parent.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        with db:
            yield db
    finally:
        db.close()


def now():
    return int(time.time())


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def derive(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=96 * 1024**2
    )


class Login(BaseModel):
    login: str = Field(min_length=3, max_length=60, pattern=r"^[a-zA-Z0-9._@+-]+$")
    password: str = Field(min_length=12, max_length=128)


class Signup(Login):
    name: str = Field(min_length=1, max_length=50)
    clinic: str = Field(default="", max_length=60)
    invite: str = Field(default="", max_length=80)


def session(db, member, response):
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires<=?", (now(),))
    db.execute(
        "INSERT INTO sessions VALUES(?,?,?)", (digest(token), member, now() + TTL)
    )
    response.set_cookie(COOKIE, token, max_age=TTL, httponly=True, samesite="strict")
    return {"ok": True}


@router.post("/register")
def register(data: Signup, response: Response):
    if not data.name.strip() or bool(data.clinic.strip()) == bool(data.invite.strip()):
        raise HTTPException(
            422, "Enter your name and either a clinic name or an invitation."
        )
    salt = secrets.token_bytes(16)
    key = derive(data.password, salt)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if data.invite.strip():
            invitation = db.execute(
                "DELETE FROM invites WHERE token=? AND expires>? RETURNING clinic,role",
                (digest(data.invite.strip()), now()),
            ).fetchone()
            if not invitation:
                raise HTTPException(403, "Invitation expired or already used.")
            clinic, role = invitation
        else:
            clinic = db.execute(
                "INSERT INTO clinics(name) VALUES(?)", (data.clinic.strip(),)
            ).lastrowid
            role = "owner"
        try:
            member = db.execute(
                "INSERT INTO members(clinic,name,login,salt,verifier,role) VALUES(?,?,?,?,?,?)",
                (clinic, data.name.strip(), data.login.lower(), salt, key, role),
            ).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409, "That username is unavailable.") from None
        return session(db, member, response)


@router.post("/login")
def login(data: Login, response: Response):
    with database() as db:
        user = db.execute(
            "SELECT * FROM members WHERE login=?", (data.login.lower(),)
        ).fetchone()
        key = derive(data.password, user["salt"] if user else bytes(16))
        if not user or not hmac.compare_digest(key, user["verifier"]):
            raise HTTPException(401, "Incorrect username or password.")
        return session(db, user["id"], response)


@router.post("/logout")
def logout(request: Request, response: Response):
    with database() as db:
        db.execute(
            "DELETE FROM sessions WHERE token=?",
            (digest(request.cookies.get(COOKIE, "")),),
        )
    response.delete_cookie(COOKIE)
    return {"ok": True}


def current(request: Request):
    token = request.cookies.get(COOKIE)
    if token:
        with database() as db:
            row = db.execute(
                """SELECT m.id,m.name,m.role,m.clinic,c.name AS organization
                FROM sessions s JOIN members m ON s.member=m.id JOIN clinics c ON c.id=m.clinic
                WHERE s.token=? AND s.expires>?""",
                (digest(token), now()),
            ).fetchone()
            if row:
                return dict(row)
    return None


def required(user: Annotated[dict | None, Depends(current)]):
    if not user:
        raise HTTPException(401, "Sign in again to access clinic records.")
    return user


@router.get("/me")
def profile(user: Annotated[dict | None, Depends(current)]):
    return user


class Invite(BaseModel):
    role: Literal["staff", "reviewer"]


@router.post("/invite")
def invite(data: Invite, user: Annotated[dict, Depends(required)]):
    if user["role"] != "owner":
        raise HTTPException(403, "Only clinic owners may invite team members.")
    token = secrets.token_urlsafe(18)
    with database() as db:
        db.execute(
            "INSERT INTO invites VALUES(?,?,?,?)",
            (digest(token), user["clinic"], data.role, now() + 86400),
        )
    return {"code": token}


class Bookmark(BaseModel):
    source: str = Field(min_length=1, max_length=5000)
    saved: bool


@router.post("/bookmark")
def bookmark(data: Bookmark, user: Annotated[dict, Depends(required)]):
    sql = (
        "INSERT OR IGNORE INTO bookmarks VALUES(?,?)"
        if data.saved
        else "DELETE FROM bookmarks WHERE member=? AND source=?"
    )
    with database() as db:
        db.execute(sql, (user["id"], data.source))
    return {"ok": True}


def entry(db, row):
    events = db.execute(
        """SELECT e.action,e.comment,e.created,m.name FROM events e
         JOIN members m ON e.actor=m.id WHERE e.record=? ORDER BY e.id""",
        (row["id"],),
    )
    return dict(
        json.loads(row["payload"]),
        id=row["id"],
        subject=row["subject"],
        creator=row["creator"],
        date=row["created"],
        state=row["state"],
        version=row["version"],
        events=[dict(e) for e in events],
        sample=False,
    )


def get_case(db, user, pk):
    row = db.execute(
        "SELECT * FROM cases WHERE id=? AND clinic=?", (pk, user["clinic"])
    ).fetchone()
    if not row:
        raise HTTPException(404, "No matching clinic record.")
    return row


def save(user, subject, payload):
    with database() as db:
        created = int(time.time() * 1000)
        pk = db.execute(
            "INSERT INTO cases(clinic,creator,subject,created,payload) VALUES(?,?,?,?,?)",
            (
                user["clinic"],
                user["id"],
                subject,
                created,
                json.dumps(jsonable_encoder(payload)),
            ),
        ).lastrowid
        db.execute(
            "INSERT INTO events(record,actor,action,comment,created) VALUES(?,?,?,?,?)",
            (pk, user["id"], "created", "", created),
        )
        return entry(db, get_case(db, user, pk))


@router.get("/history")
def history(user: Annotated[dict, Depends(required)]):
    with database() as db:
        records = db.execute(
            "SELECT * FROM cases WHERE clinic=? ORDER BY created DESC,id DESC",
            (user["clinic"],),
        )
        saved = db.execute("SELECT source FROM bookmarks WHERE member=?", (user["id"],))
        return {
            "records": [entry(db, r) for r in records],
            "saved": [r[0] for r in saved],
            "member": user["id"],
        }


@router.get("/compare")
def compare(first: int, second: int, user: Annotated[dict, Depends(required)]):
    with database() as db:
        a, b = [entry(db, get_case(db, user, pk)) for pk in (first, second)]
    if (
        first == second
        or a["subject"] != b["subject"]
        or not all(
            r["kind"] == "report" and r.get("labs") and r.get("collected")
            for r in (a, b)
        )
    ):
        raise HTTPException(
            422, "Choose two dated reports with measurements for the same case."
        )
    if a["collected"] == b["collected"]:
        raise HTTPException(422, "Select reports from different collection dates.")
    a, b = sorted([a, b], key=lambda item: item["collected"])
    return {
        "earlier": a["collected"],
        "later": b["collected"],
        "changes": differences(a["labs"], b["labs"]),
    }


class Decision(BaseModel):
    version: int = Field(ge=1)
    action: Literal["submit", "return", "approve"]
    comment: str = Field(min_length=1, max_length=2500)


@router.post("/cases/{pk}/review")
def review(pk: int, data: Decision, user: Annotated[dict, Depends(required)]):
    comment = data.comment.strip()
    if not comment:
        raise HTTPException(422, "Enter a note before proceeding.")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = get_case(db, user, pk)
        if row["version"] != data.version:
            raise HTTPException(409, "Record changed. Refresh the review queue.")
        if data.action == "submit":
            if row["creator"] != user["id"]:
                raise HTTPException(403, "Only the author can submit this record.")
            if row["state"] not in ("draft", "returned"):
                raise HTTPException(
                    409, "Only drafts or returned records can be submitted."
                )
            if not json.loads(row["payload"])["sources"]:
                raise HTTPException(422, "Cannot submit without evidence.")
            state = "pending"
        else:
            if (
                user["role"] not in ("owner", "reviewer")
                or user["id"] == row["creator"]
            ):
                raise HTTPException(403, "An independent reviewer must decide.")
            if row["state"] != "pending":
                raise HTTPException(409, "This record is not awaiting review.")
            state = "approved" if data.action == "approve" else "returned"
        db.execute(
            "UPDATE cases SET state=?,version=version+1 WHERE id=? AND clinic=?",
            (state, pk, user["clinic"]),
        )
        db.execute(
            "INSERT INTO events(record,actor,action,comment,created) VALUES(?,?,?,?,?)",
            (pk, user["id"], state, comment, int(time.time() * 1000)),
        )
        return entry(db, get_case(db, user, pk))


@router.get("/cases/{pk}/export")
def export(pk: int, user: Annotated[dict, Depends(required)]):
    with database() as db:
        item = entry(db, get_case(db, user, pk))
    if item["state"] != "approved":
        raise HTTPException(409, "Approval required before export.")
    return {
        "clinic": user["organization"],
        "scope": "Educational sample only",
        "approvedText": item["events"][-2]["comment"],
        "record": item,
    }
