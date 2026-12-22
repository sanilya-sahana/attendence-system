# QR Attendance

Company employees mark attendance for a session by scanning a temporary QR code.

## How it works
1. An organiser creates a session.
2. The organiser generates a temporary QR code for that session.
3. Employees scan it and mark attendance.
4. The organiser views who attended.

## Project layout
    AGENTS.md                      instructions for coding agents
    backend/                       FastAPI app (app/), tests (tests/), load script (scripts/)
    frontend/                      React app (src/), end-to-end tests (e2e/)
    docs/intent.md                 what the MVP must do
    docs/spec.md                   requirements and design
    docs/plan.md                   implementation plan and the list of tests
    docs/TECH_STACK.md             tools and conventions
    .claude/skills/brand/SKILL.md  look and tone
    docs/mockups/                  UI mockups; mockup A (Session desk) is the chosen design
    docs/STATUS.md                 progress and open questions

## Setup
Needs Python 3.13 and Node 24.

1. Copy `.env.example` to `.env` and fill it in. `ENTRA_CLIENT_ID` and `ENTRA_CLIENT_SECRET` come from the
   Entra app registration (docs/spec.md section 3.2). `ADMIN_EMAILS` lists the first admins.
2. Backend:

       cd backend
       python -m venv .venv
       .venv/Scripts/python -m pip install -r requirements-dev.txt    # Windows
       .venv/bin/python -m pip install -r requirements-dev.txt        # macOS, Linux

3. Frontend:

       cd frontend
       npm install
       npx playwright install chromium    # only for the end-to-end tests

## Running it locally
Two commands, in two terminals:

    cd backend  && .venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
    cd frontend && npm run dev

Open http://localhost:5173. Vite serves the app and forwards `/api`, `/auth` and `/s/` to FastAPI, so
everything is one origin. The database is created at `data/attendance.db` on first start.

**Guest sign-in (temporary).** Until the Entra registration exists, set `GUEST_SIGN_IN=true` in `.env`.
Sign-in then offers "Continue as guest" next to Microsoft: a full name and an email, which nobody checks.
A guest who types an email from `ADMIN_EMAILS` or the admin screen gets that role, so you can try the
organiser screens. That also means anyone can claim to be an admin: keep it off on any address other people
can reach. Guest records show the organisation "Guest". Guests' roles are never bound to the entry, so the
real Microsoft accounts still bind later. Turning the switch off ends every guest's sign-in.

**Phones** cannot reach localhost, and browsers share location only over HTTPS. To test with a phone,
expose port 5173 through an HTTPS tunnel, set `APP_BASE_URL` to the tunnel's address, and add
`<tunnel>/auth/callback` to the Entra registration's redirect URIs. Restart the backend after changing
`.env`, and open the app at the tunnel address on your computer too: changes from `http://localhost:5173`
are then refused. Microsoft dev tunnels rewrite the page's `Origin` to `http://localhost:5173`; the server
accepts that rewrite only when `X-Forwarded-Host` is the `APP_BASE_URL` host.

**Pilot:** run `npm run build` in `frontend/`; FastAPI then serves `frontend/dist` itself, so only
uvicorn needs to run. Set `APP_BASE_URL` to the public HTTPS address.

## Tests
One command runs everything and fails if anything fails:

    cd frontend && npm test

It runs, in order, the backend unit and API tests, the type check and the end-to-end tests, then prints a
PASS or FAIL line for each and exits with 1 if any failed. A stray `test.only` fails the end-to-end run, and
there are no retries, so a flaky test shows up as a failure. The steps on their own:

    cd backend  && .venv/Scripts/python -m pytest               # unit and API tests
    cd frontend && npx tsc --noEmit                              # type checks
    cd frontend && npx playwright test                           # end-to-end tests
    cd backend  && .venv/Scripts/python scripts/load_checkin.py --start-server   # 200 check-ins (NFR-2)

The end-to-end tests and the load script run `backend/tests/e2e_app.py`, a test-only server with a fake
Microsoft sign-in page and a clock the tests can move forward. Never run it anywhere else.