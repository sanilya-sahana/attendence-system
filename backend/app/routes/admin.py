"""Organisers and admins (ROLE-1 to ROLE-3, spec 3.3)."""
import sqlite3

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from .. import clock, errors, identity
from ..auth import User, admin, get_conn

router = APIRouter()


class PersonIn(BaseModel):
    email: str
    role: str


def person(row) -> dict:
    return {
        "id": row["id"], "email": row["email"], "role": row["role"], "source": row["source"],
        "added_by": row["added_by"], "added_at": row["added_at"], "bound": row["object_id"] is not None,
        "name": row["name"], "organisation": row["organisation"],
    }


@router.get("/api/admin/people")
def list_people(user: User = Depends(admin), conn=Depends(get_conn)):
    rows = conn.execute("SELECT * FROM people ORDER BY role = 'organiser', email").fetchall()
    return {"people": [person(r) for r in rows]}


@router.post("/api/admin/people", status_code=201)
def add_person(body: PersonIn, user: User = Depends(admin), conn=Depends(get_conn)):
    fields = {}
    email = identity.normalise_email(body.email)
    if email is None:
        fields["email"] = "Enter a work email address."
    if body.role not in ("organiser", "admin"):
        fields["role"] = "Choose organiser or admin."
    if fields:
        raise errors.invalid(fields)
    try:
        cursor = conn.execute(
            "INSERT INTO people (email, role, source, added_by, added_at) VALUES (?, ?, 'app', ?, ?)",
            (email, body.role, user.label, clock.now_iso()),
        )
    except sqlite3.IntegrityError:
        raise errors.ApiError(409, "duplicate_person", f"{email} is already an {body.role}.")
    # Bind straight away if this person has signed in before with this verified email.
    existing = conn.execute(
        "SELECT tenant_id, object_id, name, organisation FROM people WHERE email = ? AND object_id IS NOT NULL LIMIT 1",
        (email,),
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE people SET tenant_id = ?, object_id = ?, name = ?, organisation = ?, bound_at = ? WHERE id = ?",
            (*existing, clock.now_iso(), cursor.lastrowid),
        )
    return person(conn.execute("SELECT * FROM people WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.delete("/api/admin/people/{person_id}", status_code=204)
def remove_person(person_id: int, user: User = Depends(admin), conn=Depends(get_conn)):
    row = conn.execute("SELECT * FROM people WHERE id = ?", (person_id,)).fetchone()
    if row is None:
        raise errors.not_found()
    if row["source"] == "config":
        raise errors.ApiError(409, "config_admin", "Admins from the server configuration cannot be removed here.")
    if row["role"] == "admin":
        admins = conn.execute("SELECT COUNT(*) FROM people WHERE role = 'admin'").fetchone()[0]
        if admins <= 1:
            raise errors.ApiError(409, "last_admin", "The last admin cannot be removed.")
    conn.execute("DELETE FROM people WHERE id = ?", (person_id,))
    return Response(status_code=204)
