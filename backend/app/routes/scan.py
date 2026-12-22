"""The QR code's link: GET /s/{token} (spec 3.4)."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse

from .. import clock, qr, rules
from ..auth import create_browser_session, get_browser_session, get_conn, set_session_cookie, update_browser_session

router = APIRouter()


@router.get("/s/{token}")
def scan(token: str, request: Request, conn=Depends(get_conn)):
    code = conn.execute("SELECT * FROM qr_codes WHERE token = ?", (token,)).fetchone()
    if code is None:
        return RedirectResponse("/check-in?error=invalid", status_code=302)
    now = clock.now()
    if not qr.is_valid_at(code, now):
        return RedirectResponse("/check-in?error=expired", status_code=302)

    pending = {"pending_qr_id": code["id"], "pending_scanned_at": clock.iso(now)}
    bs = get_browser_session(conn, request)
    new_token = None
    if bs is None:
        new_token = create_browser_session(conn, rules.ANONYMOUS_SESSION, **pending)
        signed_in = False
    else:
        update_browser_session(conn, bs["id_hash"], **pending)
        signed_in = bool(bs["object_id"])

    target = "/check-in" if signed_in else "/auth/login?next=/check-in"
    response = RedirectResponse(target, status_code=302)
    if new_token:
        set_session_cookie(response, request.app.state.settings, new_token, rules.ANONYMOUS_SESSION)
    return response
