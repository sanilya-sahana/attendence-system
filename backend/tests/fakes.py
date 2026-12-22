"""Fakes for Microsoft sign-in and Graph, and a clock tests can move. Used by unit and E2E tests."""
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

from app.rules import PERSONAL_ACCOUNT_TENANT_ID

CONTOSO = "11111111-1111-1111-1111-111111111111"
FABRIKAM = "22222222-2222-2222-2222-222222222222"
TAILSPIN = "33333333-3333-3333-3333-333333333333"

ORGANISATIONS = {
    CONTOSO: {"display_name": "Contoso Ltd", "verified_domains": ["contoso.com"]},
    FABRIKAM: {"display_name": "Fabrikam Inc", "verified_domains": ["fabrikam.com"]},
    TAILSPIN: {"display_name": "Tailspin Toys", "verified_domains": ["tailspintoys.com"]},
}
DOMAIN_TENANTS = {"contoso.com": CONTOSO, "fabrikam.com": FABRIKAM, "tailspintoys.com": TAILSPIN}
PERSONAL_DOMAINS = {"outlook.com", "hotmail.com", "live.com", "gmail.com"}


@dataclass(frozen=True)
class Account:
    tenant_id: str
    object_id: str
    name: str
    email: str | None
    preferred_username: str | None = None

    def claims(self) -> dict:
        claims = {"tid": self.tenant_id, "oid": self.object_id, "name": self.name}
        if self.email:
            claims["email"] = self.email
        claims["preferred_username"] = self.preferred_username or self.email
        return claims


def account_for_email(email: str, name: str | None = None) -> Account:
    """An account whose tenant follows the email domain (used by the fake sign-in page)."""
    email = email.strip().lower()
    domain = email.rsplit("@", 1)[-1]
    if domain in PERSONAL_DOMAINS:
        tenant = PERSONAL_ACCOUNT_TENANT_ID
    else:
        tenant = DOMAIN_TENANTS.get(domain, TAILSPIN)
    local = email.split("@", 1)[0]
    return Account(tenant, f"oid-{email}", name or local.replace(".", " ").title(), email)


class FakeClock:
    def __init__(self, start: datetime | None = None):
        self.current = start or datetime(2027, 1, 12, 9, 0, tzinfo=timezone.utc)

    def now(self) -> datetime:
        return self.current

    def advance(self, **kwargs) -> None:
        self.current += timedelta(**kwargs)


class OffsetClock:
    """Real time plus an offset that tests can grow (E2E server)."""

    def __init__(self):
        self.offset = timedelta()

    def now(self) -> datetime:
        return datetime.now(timezone.utc) + self.offset


class FakeEntra:
    """Stands in for MSAL. The 'code' Microsoft would return is the account's object ID."""

    def __init__(self, authorize_url: str = "https://login.example/authorize"):
        self.authorize_url = authorize_url
        self.accounts: dict[str, Account] = {}

    def register(self, account: Account) -> None:
        self.accounts[account.object_id] = account

    def start(self, redirect_uri: str) -> dict:
        state = secrets.token_urlsafe(8)
        query = urlencode({"state": state, "redirect_uri": redirect_uri})
        return {"state": state, "redirect_uri": redirect_uri, "auth_uri": f"{self.authorize_url}?{query}"}

    def finish(self, flow: dict, query: dict) -> dict:
        if query.get("state") != flow.get("state"):
            raise ValueError("state mismatch")
        if "error" in query:
            return {"error": query["error"], "error_description": query.get("error_description", "")}
        account = self.accounts.get(query.get("code", ""))
        if account is None:
            return {"error": "invalid_grant"}
        return {"id_token_claims": account.claims(), "access_token": f"token-for-{account.tenant_id}"}


class FakeGraph:
    def __init__(self):
        self.calls = 0
        self.fail = False

    def organisation(self, access_token: str) -> dict:
        self.calls += 1
        if self.fail:
            raise RuntimeError("Graph unavailable")
        tenant_id = access_token.removeprefix("token-for-")
        org = ORGANISATIONS.get(tenant_id)
        if org is None:
            raise RuntimeError("unknown tenant")
        return org
