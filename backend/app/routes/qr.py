"""Generate, show and stop a session's QR code (QR-1 to QR-5)."""
from datetime import timedelta

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from .. import clock, errors, qr, rules
from ..auth import User, current_user, get_conn
from ..db import Tx
from .sessions import load_session, summaries

router = APIRouter()


class QrIn(BaseModel):
    minutes: int = Field(rules.QR_DEFAULT_MINUTES, ge=rules.QR_MIN_MINUTES, le=rules.QR_MAX_MINUTES)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    accuracy_m: float | None = Field(None, ge=0)


def active_code(conn, session_id: int):
    now = clock.now_iso()
    return conn.execute(
        "SELECT * FROM qr_codes WHERE session_id = ? AND revoked_at IS NULL AND created_at <= ? AND expires_at > ? "
        "ORDER BY id DESC LIMIT 1",
        (session_id, now, now),
    ).fetchone()


def code_response(request: Request, conn, code) -> dict:
    counts = summaries(conn, "WHERE s.id = :id", {"id": code["session_id"]})[0]
    return {
        "svg": qr.svg_data_uri(qr.link_for(request.app.state.settings.app_base_url, code["token"])),
        "expires_at": code["expires_at"],
        "location_required": bool(code["location_required"]),
        "present_count": counts["present_count"],
        "expected_count": counts["expected_count"],
        "expected_present_count": counts["expected_present_count"],
    }


@router.post("/api/sessions/{session_id}/qr", status_code=201)
def generate(session_id: int, body: QrIn, request: Request, user: User = Depends(current_user), conn=Depends(get_conn)):
    session = load_session(conn, session_id, user)
    location_required = bool(session["location_check"])
    position = (None, None, None)
    if location_required:
        position = organiser_position(body)
    now = clock.now()
    with Tx(conn):
        conn.execute(
            "UPDATE qr_codes SET revoked_at = ? WHERE session_id = ? AND revoked_at IS NULL AND expires_at > ?",
            (clock.iso(now), session_id, clock.iso(now)),
        )
        cursor = conn.execute(
            "INSERT INTO qr_codes (session_id, token, created_at, expires_at, location_required, latitude, "
            "longitude, accuracy_m) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (session_id, qr.new_token(), clock.iso(now), clock.iso(now + timedelta(minutes=body.minutes)),
             int(location_required), *position),
        )
    code = conn.execute("SELECT * FROM qr_codes WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return code_response(request, conn, code)


def organiser_position(body: QrIn) -> tuple[float, float, float]:
    """The organiser's position for a location-checked code (LOC-1)."""
    if body.latitude is None or body.longitude is None or body.accuracy_m is None:
        raise errors.ApiError(422, "location_unavailable", "Your location is needed to generate this code.")
    if body.accuracy_m > rules.LOCATION_MAX_ACCURACY_M:
        raise errors.ApiError(422, "location_imprecise", "Your location is not precise enough.")
    return body.latitude, body.longitude, body.accuracy_m


@router.get("/api/sessions/{session_id}/qr")
def current(session_id: int, request: Request, user: User = Depends(current_user), conn=Depends(get_conn)):
    load_session(conn, session_id, user)
    code = active_code(conn, session_id)
    if code is None:
        raise errors.ApiError(404, "no_active_qr", "This session has no valid QR code.")
    return code_response(request, conn, code)


@router.delete("/api/sessions/{session_id}/qr", status_code=204)
def stop(session_id: int, user: User = Depends(current_user), conn=Depends(get_conn)):
    load_session(conn, session_id, user)
    now = clock.now_iso()
    conn.execute(
        "UPDATE qr_codes SET revoked_at = ? WHERE session_id = ? AND revoked_at IS NULL AND expires_at > ?",
        (now, session_id, now),
    )
    return Response(status_code=204)
