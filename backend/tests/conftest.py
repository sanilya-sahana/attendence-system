import sqlite3
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from app import clock
from app.config import Settings
from app.db import connect
from app.main import create_app
from app.rules import PERSONAL_ACCOUNT_TENANT_ID

from .fakes import CONTOSO, FABRIKAM, TAILSPIN, Account, FakeClock, FakeEntra, FakeGraph

BASE = "https://attendance.test"

ADMIN = Account(CONTOSO, "oid-admin", "Ada Admin", "admin@contoso.com")
OWNER = Account(CONTOSO, "oid-owner", "Olu Owner", "olu@contoso.com")
OTHER_ORGANISER = Account(CONTOSO, "oid-other", "Omar Other", "omar@contoso.com")
ALICE = Account(FABRIKAM, "oid-alice", "Alice Attendee", "alice@fabrikam.com")
BOB = Account(FABRIKAM, "oid-bob", "Bob Attendee", "bob@fabrikam.com")
CAROL = Account(TAILSPIN, "oid-carol", "Carol Attendee", "carol@tailspintoys.com")
# Email on a domain her tenant has not verified
MALLORY = Account(TAILSPIN, "oid-mallory", "Mallory", "olu@contoso.com")
PERSONAL = Account(PERSONAL_ACCOUNT_TENANT_ID, "oid-personal", "Pat Personal", "pat@outlook.com")

ALL_ACCOUNTS = [ADMIN, OWNER, OTHER_ORGANISER, ALICE, BOB, CAROL, MALLORY, PERSONAL]


class Env:
    def __init__(self, tmp_path, guest_sign_in: bool = False):
        self.clock = FakeClock()
        clock.set_now(self.clock.now)
        self.entra = FakeEntra()
        for account in ALL_ACCOUNTS:
            self.entra.register(account)
        self.graph = FakeGraph()
        self.settings = Settings(
            app_base_url=BASE,
            admin_emails=("admin@contoso.com",),
            database_path=str(tmp_path / "test.db"),
            guest_sign_in=guest_sign_in,
            frontend_dist=tmp_path / "dist",
        )
        self.app = create_app(self.settings, entra=self.entra, graph=self.graph)

    # ----- clients and sign-in -----
    def client(self) -> TestClient:
        return TestClient(self.app, base_url=BASE, headers={"Origin": BASE}, follow_redirects=False)

    def sign_in(self, account: Account, client: TestClient | None = None, next: str = "/"):
        client = client or self.client()
        start = client.get("/auth/login", params={"next": next, "method": "microsoft"})
        assert start.status_code == 302, start.text
        state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
        done = client.get("/auth/callback", params={"code": account.object_id, "state": state})
        assert done.status_code == 302, done.text
        client.last_callback = done
        return client

    def db(self) -> sqlite3.Connection:
        return connect(self.settings.database_path)

    def make_organiser(self, account: Account, role: str = "organiser") -> None:
        conn = self.db()
        conn.execute(
            "INSERT INTO people (email, role, source, added_at, tenant_id, object_id, name, bound_at) "
            "VALUES (?, ?, 'app', ?, ?, ?, ?, ?)",
            (account.email, role, clock.now_iso(), account.tenant_id, account.object_id, account.name, clock.now_iso()),
        )
        conn.close()

    def organiser_client(self, account: Account = OWNER) -> TestClient:
        self.make_organiser(account)
        return self.sign_in(account)

    # ----- sessions, QR codes and check-in -----
    def create_session(self, client: TestClient, **overrides) -> dict:
        body = {
            "title": "Quarterly safety briefing",
            "starts_at": "2027-01-12T09:00",
            "ends_at": "2027-01-12T10:30",
            "time_zone": "Europe/London",
            "location_check": False,
        }
        body.update(overrides)
        response = client.post("/api/sessions", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    def new_qr(self, client: TestClient, session_id: int, minutes: int = 10, **position) -> dict:
        response = client.post(f"/api/sessions/{session_id}/qr", json={"minutes": minutes, **position})
        assert response.status_code == 201, response.text
        return response.json()

    def token(self, session_id: int) -> str:
        conn = self.db()
        row = conn.execute(
            "SELECT token FROM qr_codes WHERE session_id = ? ORDER BY id DESC LIMIT 1", (session_id,)
        ).fetchone()
        conn.close()
        return row["token"]

    def scan(self, client: TestClient, token: str):
        return client.get(f"/s/{token}")

    def scan_and_sign_in(self, account: Account, session_id: int, client: TestClient | None = None):
        client = client or self.client()
        response = self.scan(client, self.token(session_id))
        assert response.status_code == 302, response.text
        if response.headers["location"].startswith("/auth/login"):
            self.sign_in(account, client, next="/check-in")
        return client

    def attend(self, account: Account, session_id: int, client: TestClient | None = None, **position):
        client = self.scan_and_sign_in(account, session_id, client)
        return client.post("/api/check-in", json=position)


@pytest.fixture
def env(tmp_path):
    environment = Env(tmp_path)
    yield environment
    clock.set_now(None)
