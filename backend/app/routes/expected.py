"""Expected attendee list (EXP-1 to EXP-3)."""
import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from .. import errors, identity, rules
from ..auth import User, current_user, get_conn
from ..db import Tx
from .sessions import load_session

router = APIRouter()
SEPARATORS = re.compile(r"[\s,;]+")
WRAPPERS = "\"'<>()[]"


class ExpectedIn(BaseModel):
    emails: list[str]  # pasted text or CSV text, whole or in pieces, with any separators


def extract_emails(entries: list[str]) -> tuple[list[str], list[str]]:
    """Pick out email addresses: lower-cased, without duplicates. Pieces with an @ that are not
    valid addresses are returned as unreadable; other words (names, CSV headers) are ignored."""
    found: set[str] = set()
    unreadable: list[str] = []
    for entry in entries:
        for piece in SEPARATORS.split(entry or ""):
            piece = piece.strip(WRAPPERS)
            if not piece:
                continue
            email = identity.normalise_email(piece)
            if email:
                found.add(email)
            elif "@" in piece and piece not in unreadable:
                unreadable.append(piece)
    return sorted(found), unreadable


@router.get("/api/sessions/{session_id}/expected")
def get_expected(session_id: int, user: User = Depends(current_user), conn=Depends(get_conn)):
    load_session(conn, session_id, user)
    rows = conn.execute("SELECT email FROM expected_attendees WHERE session_id = ? ORDER BY email", (session_id,))
    return {"emails": [r["email"] for r in rows]}


@router.put("/api/sessions/{session_id}/expected")
def set_expected(session_id: int, body: ExpectedIn, user: User = Depends(current_user), conn=Depends(get_conn)):
    load_session(conn, session_id, user)
    emails, unreadable = extract_emails(body.emails)
    if len(emails) > rules.EXPECTED_LIST_MAX:
        raise errors.invalid({"emails": f"The list can hold up to {rules.EXPECTED_LIST_MAX:,} emails. This one has {len(emails):,}."})
    with Tx(conn):
        conn.execute("DELETE FROM expected_attendees WHERE session_id = ?", (session_id,))
        conn.executemany(
            "INSERT INTO expected_attendees (session_id, email) VALUES (?, ?)", [(session_id, e) for e in emails]
        )
    return {"saved": len(emails), "invalid": unreadable}
