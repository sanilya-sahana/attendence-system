"""NFR-2 load check: 200 check-ins within 2 minutes against one server process.

It drives the test-only server (backend/tests/e2e_app.py), which has fake Microsoft sign-in,
so it never touches real accounts. Each simulated attendee scans, signs in and checks in.

    cd backend
    .venv/Scripts/python scripts/load_checkin.py --start-server     (Windows)
    .venv/bin/python scripts/load_checkin.py --start-server         (macOS, Linux)

Pass: every check-in answers 201, exactly 200 records exist, and each check-in request takes
under 500 ms (NFR-1).
"""
import argparse
import os
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx

BACKEND = Path(__file__).resolve().parent.parent


def sign_in(client: httpx.Client, email: str, next_path: str) -> None:
    start = client.get("/auth/login", params={"next": next_path})
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
    approve = client.get("/__fake/approve", params={"state": state, "email": email})
    done = client.get(approve.headers["location"])
    assert done.status_code == 302, done.text


def attendee(base: str, token: str, n: int) -> tuple[int, float]:
    with httpx.Client(base_url=base, headers={"Origin": base}, timeout=30) as client:
        scan = client.get(f"/s/{token}")
        assert scan.status_code == 302
        sign_in(client, f"load.tester{n:03d}@contoso.com", "/check-in")
        began = time.perf_counter()
        response = client.post("/api/check-in", json={})
        return response.status_code, (time.perf_counter() - began) * 1000


def wait_until_up(base: str, seconds: float = 30) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            httpx.get(f"{base}/api/me", timeout=1)
            return
        except httpx.HTTPError:
            time.sleep(0.3)
    raise SystemExit("The test server did not start.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://localhost:8002")
    parser.add_argument("--attendees", type=int, default=200)
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--start-server", action="store_true", help="start the test server on the base URL's port")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    server = None
    if args.start_server:
        db = Path(tempfile.mkdtemp()) / "load.db"
        env = {**os.environ, "E2E_BASE_URL": base, "E2E_DATABASE_PATH": str(db)}
        port = str(urlparse(base).port or 80)
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "tests.e2e_app:app", "--port", port, "--log-level", "warning"],
            cwd=BACKEND, env=env,
        )
    try:
        wait_until_up(base)
        if httpx.post(f"{base}/__test/reset").status_code != 200:
            raise SystemExit("This is not the test server (no /__test/reset). Refusing to run.")
        httpx.post(f"{base}/__test/people", params={"email": "load.organiser@contoso.com"})
        with httpx.Client(base_url=base, headers={"Origin": base}, timeout=30) as organiser:
            sign_in(organiser, "load.organiser@contoso.com", "/")
            session = organiser.post("/api/sessions", json={
                "title": "Load test", "starts_at": "2030-01-15T09:00", "ends_at": "2030-01-15T10:00",
                "time_zone": "Europe/London"}).json()
            organiser.post(f"/api/sessions/{session['id']}/qr", json={"minutes": 30})
            token = httpx.get(f"{base}/__test/qr-link", params={"session_id": session["id"]}).json()["token"]

            began = time.perf_counter()
            with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
                results = list(pool.map(lambda n: attendee(base, token, n), range(args.attendees)))
            elapsed = time.perf_counter() - began

            records = organiser.get(f"/api/sessions/{session['id']}/attendance").json()["counts"]["present"]
    finally:
        if server:
            server.terminate()
            server.wait(timeout=10)

    statuses = [s for s, _ in results]
    times = sorted(ms for _, ms in results)
    p95 = times[int(len(times) * 0.95) - 1]
    print(f"Attendees: {args.attendees}, at most {args.concurrency} at once")
    print(f"Whole run (scan, sign-in and check-in for everyone): {elapsed:.1f} s")
    print(f"Check-in answers: {dict((s, statuses.count(s)) for s in sorted(set(statuses)))}")
    print(f"Records in the session: {records}")
    print(f"Check-in request time: median {statistics.median(times):.0f} ms, 95th percentile {p95:.0f} ms, max {times[-1]:.0f} ms")

    ok = statuses.count(201) == args.attendees and records == args.attendees and elapsed < 120 and times[-1] < 500
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
