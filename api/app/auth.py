import hashlib
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, field_validator

from .config import get_settings
from .db import get_conn

log = logging.getLogger("flatmate.auth")
router = APIRouter(prefix="/auth", tags=["auth"])
DEV_CODE = "123456"
PHONE_RE = re.compile(r"^\+91[6-9]\d{9}$")


def normalise_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        digits = "91" + digits
    phone = "+" + digits
    if not PHONE_RE.match(phone):
        raise ValueError("Enter a valid 10-digit Indian mobile number")
    return phone


class PhoneIn(BaseModel):
    phone: str

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return normalise_phone(v)


class VerifyIn(PhoneIn):
    code: str


class FirebaseIn(BaseModel):
    id_token: str


def _hash(code: str) -> str:
    return hashlib.sha256((get_settings().jwt_secret + code).encode()).hexdigest()


def issue_token(user_id: str) -> str:
    s = get_settings()
    payload = {"sub": str(user_id), "exp": datetime.now(timezone.utc) + timedelta(days=s.jwt_days)}
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256")


def _upsert_user(conn: psycopg.Connection, phone: str) -> dict:
    return conn.execute(
        """insert into users (phone) values (%s)
           on conflict (phone) do update set phone = excluded.phone
           returning id, phone, name, gender, is_blocked""",
        (phone,),
    ).fetchone()


@router.post("/otp/request")
def request_otp(body: PhoneIn, conn: Annotated[psycopg.Connection, Depends(get_conn)]):
    s = get_settings()
    if s.auth_mode != "dev":
        raise HTTPException(400, "Use Firebase phone login in this environment")
    code = f"{secrets.randbelow(10**6):06d}"
    conn.execute(
        """insert into otp_codes (phone, code_hash, attempts, expires_at)
           values (%s, %s, 0, now() + interval '10 minutes')
           on conflict (phone) do update set code_hash = excluded.code_hash, attempts = 0,
             expires_at = excluded.expires_at""",
        (body.phone, _hash(code)),
    )
    log.warning("DEV OTP for %s is %s (or use %s)", body.phone, code, DEV_CODE)
    return {"sent": True, "dev_hint": f"Dev mode: use {DEV_CODE}"}


@router.post("/otp/verify")
def verify_otp(body: VerifyIn, conn: Annotated[psycopg.Connection, Depends(get_conn)]):
    s = get_settings()
    if s.auth_mode != "dev":
        raise HTTPException(400, "Use Firebase phone login in this environment")
    row = conn.execute("select * from otp_codes where phone = %s", (body.phone,)).fetchone()
    if not row or row["expires_at"] < datetime.now(timezone.utc):
        raise HTTPException(400, "Code expired. Request a new one.")
    if row["attempts"] >= 5:
        raise HTTPException(429, "Too many attempts. Request a new code.")
    ok = body.code == DEV_CODE or secrets.compare_digest(_hash(body.code), row["code_hash"])
    if not ok:
        conn.execute("update otp_codes set attempts = attempts + 1 where phone = %s", (body.phone,))
        raise HTTPException(400, "Wrong code")
    conn.execute("delete from otp_codes where phone = %s", (body.phone,))
    user = _upsert_user(conn, body.phone)
    if user["is_blocked"]:
        raise HTTPException(403, "This account is blocked")
    return {"token": issue_token(user["id"]), "user": user}


@router.post("/firebase")
def firebase_login(body: FirebaseIn, conn: Annotated[psycopg.Connection, Depends(get_conn)]):
    """Exchange a Firebase phone-auth ID token for an app token."""
    try:
        import firebase_admin
        from firebase_admin import auth as fb_auth
    except ImportError as e:  # pragma: no cover
        raise HTTPException(500, "firebase-admin not installed") from e
    if not firebase_admin._apps:
        opts = {"projectId": get_settings().firebase_project_id} if get_settings().firebase_project_id else None
        firebase_admin.initialize_app(options=opts)
    try:
        decoded = fb_auth.verify_id_token(body.id_token)
    except Exception as e:
        raise HTTPException(401, "Invalid login token") from e
    phone = decoded.get("phone_number")
    if not phone:
        raise HTTPException(400, "Token has no phone number")
    user = _upsert_user(conn, normalise_phone(phone))
    if user["is_blocked"]:
        raise HTTPException(403, "This account is blocked")
    return {"token": issue_token(user["id"]), "user": user}


def _user_from_header(authorization: str | None, conn: psycopg.Connection) -> dict | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    try:
        payload = jwt.decode(authorization[7:], get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired. Please log in again.")
    user = conn.execute(
        "select id, phone, name, gender, lifestyle, is_verified, is_admin, is_blocked from users where id = %s",
        (payload["sub"],),
    ).fetchone()
    if not user or user["is_blocked"]:
        raise HTTPException(401, "Please log in again")
    return user


def optional_user(
    conn: Annotated[psycopg.Connection, Depends(get_conn)],
    authorization: Annotated[str | None, Header()] = None,
) -> dict | None:
    return _user_from_header(authorization, conn)


def current_user(user: Annotated[dict | None, Depends(optional_user)]) -> dict:
    if user is None:
        raise HTTPException(401, "Please log in")
    return user


def admin_user(user: Annotated[dict, Depends(current_user)]) -> dict:
    if not user["is_admin"]:
        raise HTTPException(403, "Admins only")
    return user


CurrentUser = Annotated[dict, Depends(current_user)]
OptionalUser = Annotated[dict | None, Depends(optional_user)]
AdminUser = Annotated[dict, Depends(admin_user)]
Conn = Annotated[psycopg.Connection, Depends(get_conn)]
