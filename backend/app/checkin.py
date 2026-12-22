"""Check-in rules (spec 3.4). They run in order and the first that fails decides the answer."""
import sqlite3

from . import clock, errors, location, qr, rules
from .auth import User, update_browser_session


def _clear_pending(conn: sqlite3.Connection, user: User) -> None:
    update_browser_session(conn, user.browser_session["id_hash"], pending_qr_id=None, pending_scanned_at=None)


def _session_info(row) -> dict:
    return {"id": row["session_id"], "title": row["title"], "starts_at": row["starts_at"],
            "ends_at": row["ends_at"], "time_zone": row["time_zone"]}


def _active_record(conn: sqlite3.Connection, session_id: int, user: User):
    return conn.execute(
        "SELECT * FROM attendance WHERE session_id = ? AND removed_at IS NULL AND "
        "((tenant_id = ? AND object_id = ?) OR (? IS NOT NULL AND match_email = ?)) "
        "ORDER BY recorded_at LIMIT 1",
        (session_id, user.tenant_id, user.object_id, user.match_email, user.match_email),
    ).fetchone()


def _already_marked(record, code) -> errors.ApiError:
    return errors.ApiError(
        409, "already_marked", "Your attendance for this session is already recorded.",
        recorded_at=record["recorded_at"], session=_session_info(code),
    )


def pending_check_in(conn: sqlite3.Connection, user: User):
    """Rules 2 to 5: the pending scan, the scan window, the code at scan time, and duplicates."""
    bs = user.browser_session
    if not bs["pending_qr_id"] or not bs["pending_scanned_at"]:
        raise errors.ApiError(404, "no_scan", "There is no scan to check in.")
    scanned_at = clock.parse(bs["pending_scanned_at"])
    if clock.now() - scanned_at > rules.SCAN_WINDOW:
        _clear_pending(conn, user)
        raise errors.ApiError(410, "scan_timed_out", "Your scan has timed out.")
    code = conn.execute(
        "SELECT q.*, s.title, s.starts_at, s.ends_at, s.time_zone FROM qr_codes q "
        "JOIN sessions s ON s.id = q.session_id WHERE q.id = ?",
        (bs["pending_qr_id"],),
    ).fetchone()
    if code is None or not qr.is_valid_at(code, scanned_at):
        _clear_pending(conn, user)
        raise errors.ApiError(410, "expired", "This QR code has expired.")
    record = _active_record(conn, code["session_id"], user)
    if record is not None:
        _clear_pending(conn, user)
        raise _already_marked(record, code)
    return code


def describe_pending(conn: sqlite3.Connection, user: User) -> dict:
    code = pending_check_in(conn, user)
    return {"session": _session_info(code), "location_required": bool(code["location_required"])}


def check_in(conn: sqlite3.Connection, user: User, position: dict) -> dict:
    code = pending_check_in(conn, user)
    location_checked = 0
    if code["location_required"]:
        location.check_attendee(code, position)  # rules 6 to 8; the pending scan is kept
        location_checked = 1
    now = clock.now_iso()
    try:
        conn.execute(
            "INSERT INTO attendance (session_id, source, tenant_id, object_id, name, email, match_email, "
            "organisation, recorded_at, qr_id, location_checked) VALUES (?, 'scan', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (code["session_id"], user.tenant_id, user.object_id, user.name, user.email, user.match_email,
             user.organisation, now, code["id"], location_checked),
        )
    except sqlite3.IntegrityError:
        # Another request recorded this person a moment ago (rule 9).
        _clear_pending(conn, user)
        record = _active_record(conn, code["session_id"], user)
        raise _already_marked(record, code) if record else errors.ApiError(
            409, "already_marked", "Your attendance for this session is already recorded.", session=_session_info(code))
    _clear_pending(conn, user)
    return {"recorded_at": now, "session": _session_info(code), "name": user.name, "organisation": user.organisation}
