"""Sessions: create, list, view, edit, delete (SES-1 to SES-5)."""
import sqlite3
from datetime import datetime, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo, available_timezones

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from .. import clock, errors, rules
from ..auth import User, current_user, get_conn, organiser

router = APIRouter()


class SessionIn(BaseModel):
    title: str
    starts_at: str  # local wall-clock time in time_zone, e.g. 2027-01-12T09:00
    ends_at: str
    time_zone: str
    location_check: bool = False


@lru_cache(maxsize=1)
def _zones() -> frozenset[str]:
    return frozenset(available_timezones()) | {"UTC"}


def _local_to_utc(value: str, zone: ZoneInfo) -> datetime | None:
    try:
        local = datetime.fromisoformat(value)
    except ValueError:
        return None
    if local.tzinfo is not None:
        return None
    return local.replace(tzinfo=zone).astimezone(timezone.utc)


def validate(body: SessionIn) -> dict:
    """Check the fields and convert the local times to UTC. Raises 422 with a message per field."""
    fields: dict[str, str] = {}
    title = " ".join(body.title.split())
    if not title:
        fields["title"] = "Enter a title."
    elif len(title) > rules.TITLE_MAX:
        fields["title"] = f"Use {rules.TITLE_MAX} characters or fewer."
    starts = ends = None
    if body.time_zone not in _zones():
        fields["time_zone"] = "Choose a time zone from the list."
    else:
        zone = ZoneInfo(body.time_zone)
        starts = _local_to_utc(body.starts_at, zone)
        ends = _local_to_utc(body.ends_at, zone)
        if starts is None:
            fields["starts_at"] = "Enter a date and start time."
        if ends is None:
            fields["ends_at"] = "Enter an end time."
        if starts and ends and ends <= starts:
            fields["ends_at"] = "The end must be after the start."
    if fields:
        raise errors.invalid(fields)
    return {
        "title": title, "starts_at": clock.iso(starts), "ends_at": clock.iso(ends),
        "time_zone": body.time_zone, "location_check": int(body.location_check),
    }


# ---------- Reading sessions ----------

SUMMARY_SQL = """
SELECT s.*,
  (SELECT COUNT(*) FROM attendance a WHERE a.session_id = s.id AND a.removed_at IS NULL) AS present_count,
  (SELECT COUNT(*) FROM expected_attendees e WHERE e.session_id = s.id) AS expected_count,
  (SELECT COUNT(*) FROM expected_attendees e WHERE e.session_id = s.id AND EXISTS (
     SELECT 1 FROM attendance a WHERE a.session_id = s.id AND a.removed_at IS NULL AND a.match_email = e.email
  )) AS expected_present_count,
  (SELECT MAX(q.expires_at) FROM qr_codes q WHERE q.session_id = s.id AND q.revoked_at IS NULL
     AND q.created_at <= :now AND q.expires_at > :now) AS active_qr_expires_at
FROM sessions s
"""


def session_info(row) -> dict:
    return {k: row[k] for k in ("id", "title", "starts_at", "ends_at", "time_zone")}


def summary(row) -> dict:
    return {
        **session_info(row),
        "location_check": bool(row["location_check"]),
        "owner_name": row["owner_name"],
        "present_count": row["present_count"],
        "expected_count": row["expected_count"] or None,
        "expected_present_count": row["expected_present_count"],
        "active_qr_expires_at": row["active_qr_expires_at"],
    }


def summaries(conn: sqlite3.Connection, where: str = "", params: dict | None = None) -> list[dict]:
    params = {"now": clock.now_iso(), **(params or {})}
    return [summary(r) for r in conn.execute(SUMMARY_SQL + where, params).fetchall()]


def load_session(conn: sqlite3.Connection, session_id: int, user: User):
    """The session if this user may manage it: its owner while an organiser, or any admin."""
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        raise errors.not_found()
    if not (user.is_admin or (user.is_organiser and user.owns(row))):
        raise errors.forbidden()
    return row


def group(items: list[dict], now_iso: str) -> dict:
    """Taking attendance now, Upcoming and Past (SES-2)."""
    live = sorted((s for s in items if s["active_qr_expires_at"]), key=lambda s: s["active_qr_expires_at"])
    rest = [s for s in items if not s["active_qr_expires_at"]]
    upcoming = sorted((s for s in rest if s["ends_at"] > now_iso), key=lambda s: s["starts_at"])
    past = sorted((s for s in rest if s["ends_at"] <= now_iso), key=lambda s: s["starts_at"], reverse=True)
    return {"live": live, "upcoming": upcoming, "past": past}


# ---------- Routes ----------

@router.get("/api/sessions")
def list_sessions(scope: str = "mine", user: User = Depends(organiser), conn=Depends(get_conn)):
    if scope == "all":
        if not user.is_admin:
            raise errors.forbidden()
        items = summaries(conn)
    elif scope == "mine":
        items = summaries(
            conn, "WHERE s.owner_tenant_id = :tid AND s.owner_object_id = :oid",
            {"tid": user.tenant_id, "oid": user.object_id},
        )
    else:
        raise errors.invalid({"scope": "Use mine or all."})
    return group(items, clock.now_iso())


@router.post("/api/sessions", status_code=201)
def create_session(body: SessionIn, user: User = Depends(organiser), conn=Depends(get_conn)):
    values = validate(body)
    now = clock.now_iso()
    cursor = conn.execute(
        "INSERT INTO sessions (title, starts_at, ends_at, time_zone, location_check, owner_tenant_id, "
        "owner_object_id, owner_name, owner_email, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (values["title"], values["starts_at"], values["ends_at"], values["time_zone"], values["location_check"],
         user.tenant_id, user.object_id, user.name, user.email, now, now),
    )
    return summaries(conn, "WHERE s.id = :id", {"id": cursor.lastrowid})[0]


@router.get("/api/sessions/{session_id}")
def get_session(session_id: int, user: User = Depends(current_user), conn=Depends(get_conn)):
    load_session(conn, session_id, user)
    return summaries(conn, "WHERE s.id = :id", {"id": session_id})[0]


@router.patch("/api/sessions/{session_id}")
def edit_session(session_id: int, body: SessionIn, user: User = Depends(current_user), conn=Depends(get_conn)):
    load_session(conn, session_id, user)
    values = validate(body)
    conn.execute(
        "UPDATE sessions SET title = ?, starts_at = ?, ends_at = ?, time_zone = ?, location_check = ?, "
        "updated_at = ? WHERE id = ?",
        (values["title"], values["starts_at"], values["ends_at"], values["time_zone"], values["location_check"],
         clock.now_iso(), session_id),
    )
    return summaries(conn, "WHERE s.id = :id", {"id": session_id})[0]


@router.delete("/api/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, user: User = Depends(current_user), conn=Depends(get_conn)):
    load_session(conn, session_id, user)
    conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    return Response(status_code=204)
