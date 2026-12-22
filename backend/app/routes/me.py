"""The signed-in person (spec 3.8)."""
from fastapi import APIRouter, Depends

from ..auth import User, current_user, get_conn

router = APIRouter()


@router.get("/api/me")
def me(user: User = Depends(current_user)):
    return {
        "name": user.name,
        "email": user.email,
        "organisation": user.organisation,
        "is_organiser": user.is_organiser,
        "is_admin": user.is_admin,
    }


@router.get("/api/me/attendance")
def my_attendance(user: User = Depends(current_user), conn=Depends(get_conn)):
    """Sessions this person attended (HIS-1): their scans and manual entries for their verified email."""
    rows = conn.execute(
        "SELECT a.recorded_at, s.id, s.title, s.starts_at, s.ends_at, s.time_zone FROM attendance a "
        "JOIN sessions s ON s.id = a.session_id WHERE a.removed_at IS NULL AND ("
        "(a.tenant_id = ? AND a.object_id = ?) OR (a.source = 'manual' AND ? IS NOT NULL AND a.match_email = ?)"
        ") ORDER BY a.recorded_at DESC",
        (user.tenant_id, user.object_id, user.match_email, user.match_email),
    ).fetchall()
    return {"attended": [
        {"session": {k: r[k] for k in ("id", "title", "starts_at", "ends_at", "time_zone")}, "recorded_at": r["recorded_at"]}
        for r in rows
    ]}
