"""Sign-in and sign-out (spec 3.2), and the temporary guest sign-in behind GUEST_SIGN_IN."""
import json
import logging
import sqlite3

from urllib.parse import quote

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from .. import clock, errors, identity, rules
from ..auth import (
    clear_session_cookie, create_browser_session, get_browser_session, get_conn, hash_token,
    safe_next, set_session_cookie, update_browser_session,
)

router = APIRouter()
log = logging.getLogger(__name__)


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=302)


@router.get("/auth/login")
def login(request: Request, next: str = "/", method: str = "", conn: sqlite3.Connection = Depends(get_conn)):
    settings = request.app.state.settings
    if settings.guest_sign_in and method != "microsoft":
        # Let the person choose between Microsoft and guest sign-in.
        return _redirect(f"/sign-in?next={quote(safe_next(next), safe='/')}")
    bs = get_browser_session(conn, request)
    new_token = None
    if bs is None:
        new_token = create_browser_session(conn, rules.ANONYMOUS_SESSION)
        id_hash = hash_token(new_token)
    else:
        id_hash = bs["id_hash"]
    try:
        flow = request.app.state.entra.start(settings.redirect_uri)
    except Exception as exc:  # missing configuration, or Microsoft unreachable
        log.error("cannot start sign-in: %s", exc)
        response = _redirect("/?error=sign_in_failed")
        if new_token:
            set_session_cookie(response, settings, new_token, rules.ANONYMOUS_SESSION)
        return response
    update_browser_session(conn, id_hash, auth_flow=json.dumps(flow), next_path=safe_next(next))
    response = _redirect(flow["auth_uri"])
    if new_token:
        set_session_cookie(response, settings, new_token, rules.ANONYMOUS_SESSION)
    return response


@router.get("/auth/callback")
def callback(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
    settings = request.app.state.settings
    bs = get_browser_session(conn, request)
    if bs is None or not bs["auth_flow"]:
        return _redirect("/?error=sign_in_failed")
    flow = json.loads(bs["auth_flow"])
    update_browser_session(conn, bs["id_hash"], auth_flow=None)

    try:
        result = request.app.state.entra.finish(flow, dict(request.query_params))
    except Exception as exc:  # state mismatch, network, bad code
        log.warning("sign-in failed: %s", type(exc).__name__)
        return _redirect("/?error=sign_in_failed")
    claims = result.get("id_token_claims") if isinstance(result, dict) else None
    if not claims or "error" in result or not claims.get("tid") or not claims.get("oid"):
        log.info("sign-in refused by Microsoft: %s", (result or {}).get("error"))
        return _redirect("/?error=sign_in_failed")

    tenant_id, object_id = claims["tid"], claims["oid"]
    if tenant_id == rules.PERSONAL_ACCOUNT_TENANT_ID:
        return _redirect("/?error=personal_account")

    shown_email, _ = identity.pick_emails(claims, None)
    organisation, verified_domains = identity.organisation_for(
        conn, request.app.state.graph, tenant_id, result.get("access_token"), shown_email
    )
    shown_email, match_email = identity.pick_emails(claims, verified_domains)
    name = (claims.get("name") or shown_email or "Unknown").strip()

    identity.bind_roles(conn, tenant_id, object_id, name, organisation, match_email)
    conn.execute(
        "DELETE FROM browser_sessions WHERE expires_at <= ? OR id_hash = ?", (clock.now_iso(), bs["id_hash"])
    )
    token = create_browser_session(
        conn, rules.SIGNED_IN_SESSION,
        tenant_id=tenant_id, object_id=object_id, name=name, email=shown_email,
        match_email=match_email, organisation=organisation,
        pending_qr_id=bs["pending_qr_id"], pending_scanned_at=bs["pending_scanned_at"],
    )
    response = _redirect(safe_next(bs["next_path"]))
    set_session_cookie(response, settings, token, rules.SIGNED_IN_SESSION)
    return response


@router.get("/auth/options")
def options(request: Request):
    return {"guest": request.app.state.settings.guest_sign_in}


class GuestIn(BaseModel):
    name: str = ""
    email: str = ""
    next: str = "/"


@router.post("/auth/guest")
def guest_sign_in(body: GuestIn, request: Request, conn: sqlite3.Connection = Depends(get_conn)):
    """Sign in with a typed name and email. Nobody checks them, so this is for testing only."""
    settings = request.app.state.settings
    if not settings.guest_sign_in:
        raise errors.not_found()
    name = " ".join(body.name.split())
    email = identity.normalise_email(body.email)
    fields = {}
    if not name:
        fields["name"] = "Enter your full name."
    elif len(name) > rules.GUEST_NAME_MAX:
        fields["name"] = f"Use {rules.GUEST_NAME_MAX} characters or fewer."
    if not email:
        fields["email"] = "Enter an email address, like name@example.com."
    if fields:
        raise errors.invalid(fields)

    bs = get_browser_session(conn, request)
    pending = {"pending_qr_id": bs["pending_qr_id"], "pending_scanned_at": bs["pending_scanned_at"]} if bs else {}
    conn.execute(
        "DELETE FROM browser_sessions WHERE expires_at <= ? OR id_hash = ?",
        (clock.now_iso(), bs["id_hash"] if bs else ""),
    )
    token = create_browser_session(
        conn, rules.SIGNED_IN_SESSION,
        tenant_id=rules.GUEST_TENANT_ID, object_id=email, name=name, email=email,
        match_email=email, organisation=rules.GUEST_ORGANISATION, **pending,
    )
    log.info("guest sign-in")
    response = Response(
        content=json.dumps({"next": safe_next(body.next)}), media_type="application/json"
    )
    set_session_cookie(response, settings, token, rules.SIGNED_IN_SESSION)
    return response


@router.post("/auth/logout", status_code=204)
def logout(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
    bs = get_browser_session(conn, request)
    if bs:
        conn.execute("DELETE FROM browser_sessions WHERE id_hash = ?", (bs["id_hash"],))
    response = Response(status_code=204)
    clear_session_cookie(response, request.app.state.settings)
    return response
