"""Microsoft sign-in, browser sessions, the current user and role checks (spec 3.2, 3.10)."""
import hashlib
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import timedelta
from typing import Iterator, Protocol

from fastapi import Depends, Request, Response

from . import clock, errors, identity, rules
from .config import Settings
from .db import connect

COOKIE_NAME = "qa_session"
AUTHORITY = "https://login.microsoftonline.com/organizations"
SCOPES = ["User.Read"]


# ---------- Microsoft Entra ----------

class Entra(Protocol):
    def start(self, redirect_uri: str) -> dict:
        """Begin an auth code flow. The result is stored and must include "auth_uri"."""

    def finish(self, flow: dict, query: dict) -> dict:
        """Redeem the code. Returns MSAL's result: id_token_claims and access_token, or error."""


class EntraClient:
    """MSAL confidential client. It keeps no tokens: they are removed after each sign-in."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._app = None

    def _client(self):
        if self._app is None:
            if not (self._settings.entra_client_id and self._settings.entra_client_secret):
                raise RuntimeError("ENTRA_CLIENT_ID and ENTRA_CLIENT_SECRET must be set in .env")
            import msal

            self._app = msal.ConfidentialClientApplication(
                self._settings.entra_client_id,
                client_credential=self._settings.entra_client_secret,
                authority=AUTHORITY,
            )
        return self._app

    def start(self, redirect_uri: str) -> dict:
        return self._client().initiate_auth_code_flow(
            SCOPES, redirect_uri=redirect_uri, response_mode="query"
        )

    def finish(self, flow: dict, query: dict) -> dict:
        app = self._client()
        try:
            return app.acquire_token_by_auth_code_flow(flow, query, scopes=SCOPES)
        finally:
            for account in app.get_accounts():
                app.remove_account(account)


# ---------- Database connection per request ----------

def get_conn(request: Request) -> Iterator[sqlite3.Connection]:
    conn = connect(request.app.state.settings.database_path)
    try:
        yield conn
    finally:
        conn.close()


# ---------- Browser sessions ----------

def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_browser_session(conn: sqlite3.Connection, lifetime: timedelta, **fields) -> str:
    """Insert a browser session and return the cookie value (256 random bits)."""
    token = secrets.token_urlsafe(32)
    now = clock.now()
    fields.update(id_hash=hash_token(token), created_at=clock.iso(now), expires_at=clock.iso(now + lifetime))
    columns = ", ".join(fields)
    marks = ", ".join("?" for _ in fields)
    conn.execute(f"INSERT INTO browser_sessions ({columns}) VALUES ({marks})", tuple(fields.values()))
    return token


def get_browser_session(conn: sqlite3.Connection, request: Request) -> dict | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    row = conn.execute(
        "SELECT * FROM browser_sessions WHERE id_hash = ? AND expires_at > ?",
        (hash_token(token), clock.now_iso()),
    ).fetchone()
    return dict(row) if row else None


def update_browser_session(conn: sqlite3.Connection, id_hash: str, **fields) -> None:
    sets = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE browser_sessions SET {sets} WHERE id_hash = ?", (*fields.values(), id_hash))


def set_session_cookie(response: Response, settings: Settings, token: str, lifetime: timedelta) -> None:
    response.set_cookie(
        COOKIE_NAME, token, max_age=int(lifetime.total_seconds()), path="/",
        httponly=True, samesite="lax", secure=settings.secure_cookies,
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=settings.secure_cookies)


def safe_next(path: str | None) -> str:
    """Only a relative path starting with a single '/' is allowed (open-redirect check)."""
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return "/"
    if any(ord(c) < 32 or c.isspace() for c in path):
        return "/"
    return path


# ---------- Current user and roles ----------

@dataclass
class User:
    tenant_id: str
    object_id: str
    name: str
    email: str | None
    match_email: str | None
    organisation: str | None
    roles: set[str]
    browser_session: dict

    @property
    def is_guest(self) -> bool:
        return self.tenant_id == rules.GUEST_TENANT_ID

    @property
    def is_admin(self) -> bool:
        return "admin" in self.roles

    @property
    def is_organiser(self) -> bool:
        return "organiser" in self.roles or self.is_admin

    @property
    def label(self) -> str:
        return f"{self.name} <{self.email}>" if self.email else self.name

    def owns(self, session_row) -> bool:
        return (session_row["owner_tenant_id"], session_row["owner_object_id"]) == (self.tenant_id, self.object_id)


def roles_for(conn: sqlite3.Connection, tenant_id: str, object_id: str) -> set[str]:
    rows = conn.execute(
        "SELECT role FROM people WHERE tenant_id = ? AND object_id = ?", (tenant_id, object_id)
    ).fetchall()
    return {r["role"] for r in rows}


def user_from_session(conn: sqlite3.Connection, bs: dict | None, guest_sign_in: bool = False) -> User | None:
    if not bs or not bs.get("object_id"):
        return None
    if bs["tenant_id"] == rules.GUEST_TENANT_ID:
        return _guest_user(conn, bs) if guest_sign_in else None
    # An entry added while this person was already signed in binds on their next request.
    identity.bind_roles(conn, bs["tenant_id"], bs["object_id"], bs["name"], bs["organisation"], bs["match_email"])
    return User(
        tenant_id=bs["tenant_id"], object_id=bs["object_id"], name=bs["name"] or "", email=bs["email"],
        match_email=bs["match_email"], organisation=bs["organisation"],
        roles=roles_for(conn, bs["tenant_id"], bs["object_id"]), browser_session=bs,
    )


def _guest_user(conn: sqlite3.Connection, bs: dict) -> User:
    """A guest gets the roles listed for their typed email. Nothing is bound, so the entry still
    binds to the real Microsoft account later. Guest sessions stop working when the switch is off."""
    rows = conn.execute("SELECT role FROM people WHERE email = ?", (bs["match_email"],)).fetchall()
    return User(
        tenant_id=bs["tenant_id"], object_id=bs["object_id"], name=bs["name"] or "", email=bs["email"],
        match_email=bs["match_email"], organisation=bs["organisation"],
        roles={r["role"] for r in rows}, browser_session=bs,
    )


def optional_user(request: Request, conn: sqlite3.Connection = Depends(get_conn)) -> User | None:
    return user_from_session(conn, get_browser_session(conn, request), request.app.state.settings.guest_sign_in)


def current_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise errors.not_signed_in()
    return user


def organiser(user: User = Depends(current_user)) -> User:
    if not user.is_organiser:
        raise errors.forbidden()
    return user


def admin(user: User = Depends(current_user)) -> User:
    if not user.is_admin:
        raise errors.forbidden()
    return user
