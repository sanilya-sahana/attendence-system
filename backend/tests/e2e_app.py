"""Test-only server for the Playwright tests. NEVER run this outside tests.

It is the real app with Microsoft sign-in and Graph replaced by fakes, a clock that tests can move
forward, and a few /__test helpers. app.main never imports this module.

Run: uvicorn tests.e2e_app:app --port 8001   (from backend/, with E2E_* variables set)
"""
import dataclasses
import html
import os
from datetime import timedelta
from urllib.parse import urlencode

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app import clock, identity, qr
from app.config import Settings, parse_admin_emails
from app.db import connect
from app.main import create_app

from .fakes import FakeEntra, FakeGraph, OffsetClock, account_for_email

BASE = os.environ.get("E2E_BASE_URL", "http://localhost:8001").rstrip("/")
DATABASE = os.environ.get("E2E_DATABASE_PATH", "data/e2e.db")
ADMINS = parse_admin_emails(os.environ.get("E2E_ADMIN_EMAILS", "admin@contoso.com"))

test_clock = OffsetClock()
clock.set_now(test_clock.now)
entra = FakeEntra(authorize_url=f"{BASE}/__fake/authorize")
graph = FakeGraph()
settings = Settings(app_base_url=BASE, admin_emails=ADMINS, database_path=DATABASE)
app = create_app(settings, entra=entra, graph=graph)

router = APIRouter()

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Fake Microsoft sign-in</title></head>
<body><h1>Fake Microsoft sign-in (tests only)</h1>
<form method="get" action="/__fake/approve">
<input type="hidden" name="state" value="{state}">
<p><label>Email <input name="email" type="email" required autocomplete="off"></label></p>
<p><label>Name <input name="name" autocomplete="off"></label></p>
<p><button type="submit">Sign in</button> <button type="submit" name="cancel" value="1" formnovalidate>Cancel</button></p>
</form></body></html>"""


@router.get("/__fake/authorize", response_class=HTMLResponse)
def fake_authorize(state: str):
    return PAGE.format(state=html.escape(state))


@router.get("/__fake/approve")
def fake_approve(state: str, email: str = "", name: str = "", cancel: str = ""):
    if cancel:
        query = {"error": "access_denied", "state": state}
    else:
        account = account_for_email(email, name or None)
        entra.register(account)
        query = {"code": account.object_id, "state": state}
    return RedirectResponse(f"/auth/callback?{urlencode(query)}", status_code=302)


@router.post("/__test/reset")
def reset():
    conn = connect(DATABASE)
    for table in ("attendance", "expected_attendees", "qr_codes", "sessions", "browser_sessions", "people", "tenants"):
        conn.execute(f"DELETE FROM {table}")
    identity.sync_config_admins(conn, ADMINS)
    conn.close()
    test_clock.offset = timedelta()
    graph.fail = False
    app.state.settings = settings  # guest sign-in off again
    return {"ok": True}


@router.post("/__test/guest")
def guest_switch(on: bool):
    app.state.settings = dataclasses.replace(settings, guest_sign_in=on)
    return {"guest": on}


@router.post("/__test/advance")
def advance(minutes: float):
    test_clock.offset += timedelta(minutes=minutes)
    return {"now": clock.now_iso()}


@router.post("/__test/people")
def add_person(email: str, role: str = "organiser"):
    conn = connect(DATABASE)
    conn.execute(
        "INSERT OR IGNORE INTO people (email, role, source, added_by, added_at) VALUES (?, ?, 'app', 'test', ?)",
        (email.lower(), role, clock.now_iso()),
    )
    conn.close()
    return {"ok": True}


@router.get("/__test/qr-link")
def qr_link(session_id: int):
    conn = connect(DATABASE)
    rows = conn.execute("SELECT * FROM qr_codes WHERE session_id = ? ORDER BY id DESC", (session_id,)).fetchall()
    conn.close()
    now = clock.now()
    for row in rows:
        if qr.is_valid_at(row, now):
            return {"link": qr.link_for(BASE, row["token"]), "token": row["token"]}
    return {"link": None, "token": rows[0]["token"] if rows else None}


app.include_router(router)
# The app's catch-all frontend route must stay last.
catch_all = [r for r in app.router.routes if getattr(r, "path", "") == "/{path:path}"]
for route in catch_all:
    app.router.routes.remove(route)
    app.router.routes.append(route)
