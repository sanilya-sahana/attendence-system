"""Who someone is: organisation lookup, verified email, and binding roles to accounts (spec 3.2, 3.3)."""
import json
import re
import logging
import sqlite3
from typing import Iterable, Protocol

import httpx

from . import clock, rules

log = logging.getLogger(__name__)

GRAPH_ORGANIZATION_URL = (
    "https://graph.microsoft.com/v1.0/organization?$select=displayName,verifiedDomains"
)


class Graph(Protocol):
    def organisation(self, access_token: str) -> dict:
        """Return {"display_name": str | None, "verified_domains": [str]}. Raise on failure."""


class GraphClient:
    def organisation(self, access_token: str) -> dict:
        response = httpx.get(
            GRAPH_ORGANIZATION_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=5,
        )
        response.raise_for_status()
        org = response.json()["value"][0]
        domains = [d["name"].lower() for d in org.get("verifiedDomains", []) if d.get("name")]
        return {"display_name": org.get("displayName"), "verified_domains": domains}


def email_domain(email: str | None) -> str | None:
    if email and "@" in email:
        return email.rsplit("@", 1)[1].lower()
    return None


def organisation_for(
    conn: sqlite3.Connection, graph: Graph, tenant_id: str, access_token: str | None, fallback_email: str | None
) -> tuple[str | None, list[str] | None]:
    """Organisation name and verified domains, cached per tenant for 24 hours.

    If Graph fails, the name is the email domain and the verified domains are unknown (None).
    """
    row = conn.execute("SELECT * FROM tenants WHERE tenant_id = ?", (tenant_id,)).fetchone()
    if row and clock.parse(row["fetched_at"]) > clock.now() - rules.TENANT_CACHE:
        return row["display_name"], json.loads(row["verified_domains"])
    try:
        if not access_token:
            raise ValueError("no access token")
        org = graph.organisation(access_token)
    except Exception as exc:  # network, permission or format problems
        log.warning("organisation lookup failed for a tenant: %s", type(exc).__name__)
        return email_domain(fallback_email), None
    domains = sorted({d.lower() for d in org["verified_domains"]})
    conn.execute(
        "INSERT INTO tenants (tenant_id, display_name, verified_domains, fetched_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT (tenant_id) DO UPDATE SET display_name = excluded.display_name, "
        "verified_domains = excluded.verified_domains, fetched_at = excluded.fetched_at",
        (tenant_id, org["display_name"], json.dumps(domains), clock.now_iso()),
    )
    return org["display_name"], domains


def pick_emails(claims: dict, verified_domains: Iterable[str] | None) -> tuple[str | None, str | None]:
    """(email to show, verified email). Tries the email claim, then preferred_username."""
    candidates = [c.strip().lower() for c in (claims.get("email"), claims.get("preferred_username")) if c]
    candidates = [c for c in candidates if "@" in c]
    display = candidates[0] if candidates else None
    domains = set(verified_domains or [])
    verified = next((c for c in candidates if email_domain(c) in domains), None)
    return display, verified


def bind_roles(
    conn: sqlite3.Connection, tenant_id: str, object_id: str, name: str | None,
    organisation: str | None, match_email: str | None,
) -> None:
    """Tie every unbound organiser or admin entry for this verified email to this account."""
    if not match_email:
        return
    waiting = conn.execute(
        "SELECT 1 FROM people WHERE email = ? AND object_id IS NULL LIMIT 1", (match_email,)
    ).fetchone()
    if not waiting:
        return
    conn.execute(
        "UPDATE people SET tenant_id = ?, object_id = ?, name = ?, organisation = ?, bound_at = ? "
        "WHERE email = ? AND object_id IS NULL",
        (tenant_id, object_id, name, organisation, clock.now_iso(), match_email),
    )


def sync_config_admins(conn: sqlite3.Connection, emails: Iterable[str]) -> None:
    """Make the people table's config admins match ADMIN_EMAILS (ROLE-1)."""
    emails = sorted({e.strip().lower() for e in emails if e.strip()})
    now = clock.now_iso()
    for email in emails:
        conn.execute(
            "INSERT INTO people (email, role, source, added_at) VALUES (?, 'admin', 'config', ?) "
            "ON CONFLICT (email, role) DO UPDATE SET source = 'config', added_by = NULL",
            (email, now),
        )
    placeholders = ",".join("?" for _ in emails)
    conn.execute(
        f"DELETE FROM people WHERE source = 'config' AND email NOT IN ({placeholders})", emails
    )


EMAIL_PATTERN = re.compile(r"^[^@\s,;<>()\"']+@[^@\s,;<>()\"']+\.[^@\s,;<>()\"']+$")


def normalise_email(value: str) -> str | None:
    """Lower-cased email, or None if it does not look like one."""
    email = (value or "").strip().lower()
    if len(email) > 254 or not EMAIL_PATTERN.match(email):
        return None
    return email
