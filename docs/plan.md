# QR Attendance: MVP implementation plan

Draft, 21 December 2026.
Built from docs/intent.md and docs/spec.md. If this plan and the spec disagree, the spec wins. Requirement IDs (AUTH-1, CHK-3 and so on) refer to spec section 2.3.

This plan adds three things the spec does not name. Each is marked **(new)** below. The owner approved all three on 21 December 2026:
- `backend/app/clock.py`: one `now()` function that every rule uses, so tests can move time forward. Expiry and the 10-minute scan window cannot be tested without it.
- End-to-end browser tests with Playwright (`@playwright/test`, a dev dependency). Spec section 5 has only backend tests and manual checks.
- A test-only server, `backend/tests/e2e_app.py`, that replaces Microsoft sign-in with a fake. It is never part of the real app.

## 1. Files that change

Everything is new except the docs. Phase numbers refer to section 2.

### Docs and repo root

| File | Change | Phase |
|---|---|---|
| `docs/TECH_STACK.md` | Fill in from spec section 3.12 once the dependencies are approved, plus Playwright if approved | 0 |
| `docs/spec.md`, `docs/intent.md`, `README.md`, `AGENTS.md` | Point the references to `docs/BRAND.md` at `.claude/skills/brand/SKILL.md`; BRAND.md was removed in commit 3d3c272, and 11 references still point to it. In spec.md, change the four mentions of `AGENT.md` to `AGENTS.md`. | 0 |
| `docs/STATUS.md` | Update after each completed task (AGENTS.md rule) | every phase |
| `README.md` | Setup and run instructions: backend, frontend, tests, tunnel | 1, 7 |
| `.gitignore` | `.env`, `data/`, `node_modules/`, `frontend/dist/`, `__pycache__/`, `.venv/`, Playwright reports | 1 |
| `.env.example` | The names from spec section 3.11, with no values | 1 |

### Backend (`backend/`)

| File | What it holds | Phase |
|---|---|---|
| `requirements.txt` | fastapi, uvicorn, msal, httpx, segno, tzdata | 1 |
| `requirements-dev.txt` | pytest | 1 |
| `app/main.py` | App factory, routers, security headers, `Origin` check, serving `frontend/dist` | 1 |
| `app/errors.py` (added in the build) | The `{error, message}` responses and validation errors | 1 |
| `app/config.py` | Reads `.env`: `APP_BASE_URL`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET`, `ADMIN_EMAILS`, `DATABASE_PATH` | 1 |
| `app/rules.py` | The fixed values in spec section 3.11 | 1 |
| `app/clock.py` **(new)** | `now()` returning aware UTC time; tests replace it | 1 |
| `app/db.py`, `app/schema.sql` | Connections (foreign keys, `busy_timeout`, WAL) and the schema in spec section 3.7 | 1 |
| `app/auth.py` | MSAL flow behind a small interface that can be faked, browser sessions, cookie, current user, role dependencies | 1 |
| `app/identity.py` | Organisation lookup with tenant cache, verified email, role binding, `ADMIN_EMAILS` sync | 1 (sync), 3 (binding) |
| `app/qr.py` | Token, validity function, SVG | 2 |
| `app/checkin.py` | Scan handling and the nine check-in rules in spec section 3.4 | 2, 5 (location rules 6–8) |
| `app/location.py` | Haversine distance, accuracy and radius checks, refusal logging without coordinates | 5 |
| `app/csv_export.py` | CSV in spec section 3.9 | 4 |
| `app/routes/auth.py` | `/auth/login`, `/auth/callback`, `/auth/logout` | 1 |
| `app/routes/me.py` | `/api/me`; `/api/me/attendance` comes in phase 6 | 1, 6 |
| `app/routes/sessions.py` | Session CRUD and list | 2 |
| `app/routes/qr.py` | Generate, get and stop codes | 2, 5 |
| `app/routes/scan.py` | `GET /s/{token}` | 2 |
| `app/routes/checkin.py` | `GET` and `POST /api/check-in` | 2, 5 |
| `app/routes/attendance.py` | List, CSV, manual add, removal | 2, 4 |
| `app/routes/admin.py` | People list, add, remove | 3 |
| `app/routes/expected.py` | Expected list | 6 |
| `tests/conftest.py`, `tests/fakes.py` | Temp database per test, fake MSAL and Graph, a controllable clock. Users sign in through the real `/auth` routes with the fake MSAL, rather than as rows written directly. | 1 |
| `tests/test_*.py` | Unit and API tests (section 4.1) | every phase |
| `tests/e2e_app.py` **(new)** | Test-only server for Playwright: fake Microsoft sign-in page, a clock that can be moved forward, a helper that returns a session's current QR link | 1 |
| `scripts/load_checkin.py` | NFR-2 load script: 200 check-ins within 2 minutes against `e2e_app` | 7 |

### Frontend (`frontend/`)

| File | What it holds | Phase |
|---|---|---|
| `package.json`, `vite.config.ts`, `tsconfig.json`, `index.html` | Vite with React and TypeScript. The dev proxy sends `/api`, `/auth` and `/s` to port 8000 without rewriting the `Origin` header. | 1 |
| `src/main.tsx`, `src/App.tsx` | Router, top bar, redirect from `/` by role | 1 |
| `src/api.ts` | Fetch wrapper; maps error codes to the messages in spec section 4.4 | 1 |
| `src/format.ts` | `Intl` date and time formatting in the session's time zone | 2 |
| `src/messages.ts` | The wording in spec section 4.4, in one place | 2 |
| `src/geolocation.ts` | `getCurrentPosition` with the settings in spec section 3.6 | 5 |
| `src/usePoll.ts` | Polling every 5 or 10 seconds while a code is live | 2 |
| `src/styles/tokens.css`, `src/styles/base.css` | Colour tokens, type scale, light and dark mode (spec section 4.3) | 1 |
| `public/fonts/*.woff2`, `public/fonts/OFL.txt` | Instrument Sans, Instrument Serif, JetBrains Mono and their licence | 1 |
| `src/components/` | As built: TopBar (with the menu), Message, Tag, ConfirmDialog, Field, Guard (sign-in and role check), Icon. Cards, rows, the switch and the progress bar are CSS classes in the pages. | 1–2, added to as needed |
| `src/me.tsx`, `src/env.d.ts` (added in the build) | The signed-in person for every page; CSS module declaration for type checks | 1 |
| `src/pages/SignIn.tsx` | Sign-in screen, `?error=` messages | 1 |
| `src/pages/CheckIn.tsx` | Result, refusal and location step | 2, 5 |
| `src/pages/Sessions.tsx` | Dashboard: Taking attendance now, Upcoming, Past; Mine or All for admins | 2 |
| `src/pages/SessionForm.tsx` | Create and edit | 2 |
| `src/pages/SessionDetail.tsx` | Session and attendance list | 2, 4, 6 |
| `src/pages/QrScreen.tsx` | Lifetime choice, code, countdown, count, full screen | 2, 5 |
| `src/pages/AddAttendee.tsx` | Manual entry | 4 |
| `src/pages/AdminPeople.tsx` | Organisers and admins | 3 |
| `src/pages/ExpectedList.tsx` | Paste or upload, then save | 6 |
| `src/pages/MyAttendance.tsx` | "Signed in as" note, then the history in phase 6 | 1, 6 |
| `playwright.config.ts` **(new)** | Starts `e2e_app` with a temp database and serves the built frontend from one origin; projects for a phone (iPhone and Pixel sizes) and a desktop | 1 |
| `e2e/*.spec.ts` **(new)** | End-to-end tests (section 4.2) | every phase |

## 2. Order of work

Each phase ends with all tests green, STATUS.md updated and one commit. The order follows spec section 6, so the core scan-and-attend loop runs on a real phone before the admin screen, location check and should-haves are built.

### Phase 0: Before any code
Nothing in this phase is code. Phase 1 cannot start until the first two are done.
1. The owner approves the dependency list (spec section 3.12). Playwright and the other **(new)** items are already approved.
2. Fill in docs/TECH_STACK.md.
3. Fix the stale `docs/BRAND.md` references.
4. The owner confirms or strikes the spec's "Additions to intent.md".
5. In parallel, and not blocking: the dev team registers the Entra test app (spec section 3.2), picks a tunnel tool and starts publisher verification.

### Phase 1: Foundations
1. Repo files: `.gitignore`, `.env.example`, `requirements*.txt`, `package.json`.
2. `config`, `rules`, `clock`, `db` and `schema.sql`. The app starts and creates the database.
3. Browser sessions and the cookie, `/auth/login`, `/auth/callback` (with personal accounts refused), `/auth/logout`, the organisation lookup and `/api/me`.
4. `ADMIN_EMAILS` sync at startup.
5. Security headers, the `Origin` check and the `next` path check.
6. Test harness: `conftest.py` with fakes, then `e2e_app.py` and the Playwright config.
7. Frontend skeleton: tokens, fonts, top bar, sign-in screen, redirect from `/`.

**Done when:** a developer signs in with a real work account on localhost and `/api/me` shows the right organisation; a personal account sees "Use your work account"; the first unit tests and one sign-in E2E test pass.

### Phase 2: Core loop
1. Sessions: create, edit and delete; local times converted to UTC through `zoneinfo`.
2. Session list API, then the dashboard with its three groups.
3. QR codes: generate (cancelling the previous code), get, stop; SVG; the QR screen with countdown, live count and full screen.
4. Scan entry point `/s/{token}` and the pending scan.
5. Check-in rules 1–5 and 9, then the `/check-in` page.
6. Attendance list on the session page.
7. Polling: 5 seconds on the QR screen, 10 seconds on the dashboard while a code is live.

**Done when:** a real phone, signed out of Microsoft, scans a code shown on a laptop through the tunnel and reaches "Attendance recorded"; a second scan shows "Already recorded"; the expiry, scan window and duplicate unit tests pass. This is the first proof of the success criterion "the server never accepts an expired, duplicate or out-of-range scan".

### Phase 3: Admin screen
1. People API: list, add, remove, with the last-admin and config-admin refusals.
2. Role binding at sign-in, using an email on a domain verified by the person's own tenant.
3. Role checks on every request, so a removed role takes effect at once.
4. The People page, and the Mine and All switch on the dashboard.

**Done when:** an admin adds a colleague by email, the entry shows "Waiting for first sign-in", the colleague signs in and can create a session, and after removal is refused on their next request.

### Phase 4: Organiser tools
1. Manual add, with duplicate refusal and who-and-when recorded.
2. Removal kept as removed, the "Removed" group, re-marking after removal.
3. Scan matching a manual entry's email counts as already recorded (CHK-4).
4. CSV export.

**Done when:** the CSV opens in Excel with names intact, times in the session's zone and formula characters neutralised.

### Phase 5: Location check
As built, the backend rules for steps 1–3 went in with phase 2, because the check-in rules run as one sequence. Phase 5 added their tests, the screens and the browser tests.

1. `location.py`: distance and thresholds.
2. Generating a code with the organiser's position, refusing missing or imprecise readings.
3. Check-in rules 6–8 and refusal logging without coordinates.
4. The location step on `/check-in`, "Try again", and the QR-6 warning for long codes without the check.

**Done when:** on a real phone, check-in is accepted in the room and refused about 300 m away, and refusing location permission shows "Location needed" with "Try again".

### Phase 6: Should-haves (EXP, HIS)
Skip this phase if time runs short (intent.md).
1. Expected list: email extraction, save, Missing group, "Not on list" tag, "37 of 120 attended", progress bar, CSV rows for missing people.
2. Attendee history page.

### Phase 7: Pilot readiness
1. Hosting chosen and set up. Decide whether SQLite stays (spec concern 10).
2. Privacy notice published and its URL added to the Entra registration.
3. Publisher verification status recorded in STATUS.md.
4. Timing check on five or more phones, load script, accessibility walk-through (section 4.3).
5. README run instructions for the pilot host.

## 3. Risks

| Risk | Effect | What we do |
|---|---|---|
| The spec's dependencies are not yet approved; TECH_STACK.md is empty | Phase 1 cannot start (AGENTS.md: ask before adding a dependency) | Phase 0 asks for one decision on the spec's list. Playwright is already approved. |
| No Entra registration yet | Real sign-in cannot be tried | The fake MSAL client lets phases 1–2 go ahead. Real sign-in is needed only for the "done when" checks. |
| No tunnel tool chosen, hosting undecided | Phones cannot be tested: Entra needs HTTPS redirects except on localhost, and browsers share location only over HTTPS | Choose the tunnel during phase 1. The phase 2 exit check depends on it. |
| People from other companies cannot sign in before publisher verification | Pilot limited to our own tenant | Start verification in phase 0. AUTH-4 explains the problem in plain words. |
| The fake sign-in reaches production | Anyone could sign in as anyone | The fake lives only in `backend/tests/e2e_app.py` and is never imported by `app.main`. A unit test asserts that the real app has no `/__fake` or `/__test` routes. |
| The pending scan is lost between scan and sign-in | The attendee sees "Nothing to check in" instead of being recorded. This can happen when a scanner app opens the link in an in-app browser and sign-in finishes in another browser. | The pending scan lives in a `SameSite=Lax` cookie, and the sign-in return is a top-level GET. Test with the stock camera apps on iOS and Android in phase 2. Note any scanner that fails in the README. |
| Simultaneous check-ins | Duplicates or "database is locked" errors under load | WAL mode, `busy_timeout = 5000`, and the two partial unique indexes. A threaded unit test and the load script prove it. |
| Time zones and daylight saving | Wrong times shown or stored | Store UTC, convert with `zoneinfo`, and ship `tzdata` because Windows has no zone data. Unit tests convert a winter date and a summer date. |
| Server and browser clocks differ | The countdown is a few seconds out | The server alone decides validity (QR-5). Accepted for the MVP. |
| Location readings are poor or faked | Honest attendees refused, or the check bypassed | Accepted as a deterrent only (spec concern 7). Refusals are logged by reason so the 200 m and 100 m values can be tuned after the pilot. |
| Vite proxy changes the `Origin` header | Every POST in development fails the CSRF check | Keep `changeOrigin` off in `vite.config.ts`. An E2E test makes a POST through the same single origin. |
| Graph lookup is slow or fails | Slow first sign-in for a tenant, or no organisation name | Cache per tenant for 24 hours; fall back to the email domain. Unit test for the fallback. |
| Scope is large (spec concern 9) | The pilot slips | The phase order puts the core loop first, and phase 6 can move to a later release |
| Spec additions not yet confirmed by the owner | Rework if one is struck | Each addition sits in one place (`rules.py` or one route), so it is cheap to remove |
| Personal data from other organisations (spec concern 3) | Legal exposure | Store only what the spec lists. Privacy notice before the pilot (phase 7). |
| SQLite on the pilot host | Data loss if the host has no persistent disk or runs several instances | Decide in phase 7 before go-live |

## 4. Proof

The proof that the MVP works has three parts: backend unit and API tests (pytest), end-to-end browser tests (Playwright), and checks on real devices before the pilot. AGENTS.md requires the backend tests to pass before any work is reported as done. The Playwright tests run against `e2e_app` with fake sign-in and a controllable clock. They run headless, with phone and desktop viewports.

As spec section 5 decides, there are no frontend unit tests; `tsc --noEmit` checks types. The E2E tests cover the frontend instead.

### 4.1 Unit and API tests (`backend/tests/`)

Each test runs on its own temporary database. MSAL and Graph are faked, and the clock is controlled.

**`test_checkin.py`: the success criterion**
- Code expired at scan time → `expired`; code cancelled at scan time → `expired`; unknown token → `invalid` (CHK-2, QR-5)
- Code valid at scan, expired before check-in: accepted at 9 min 59 s, refused with `scan_timed_out` at 10 min 1 s (CHK-2)
- Code replaced by a new one after the scan: the old scan is still accepted within 10 minutes (CHK-2)
- Second check-in by the same account → 409 `already_marked` with the original time (CHK-3)
- Two check-ins at the same moment from separate threads → exactly one record (CHK-3)
- Verified email matches a manual entry → `already_marked`; no verified email → recorded (CHK-4)
- Entry removed, then the same person scans again → recorded (CHK-3)
- Session deleted between scan and check-in → `expired`
- No pending scan → `no_scan`; not signed in → `not_signed_in`, and the pending scan is kept
- Order of the rules: an expired and duplicate scan answers `expired`; a duplicate that is out of range answers `already_marked`
- Which rules keep the pending scan and which clear it, as in the spec's table

**`test_location.py`**
- Haversine against known distances. Points 199 m and 201 m apart: accepted and refused.
- Accuracy 100 m accepted; 100.1 m refused (`location_imprecise`)
- Check-in to a location-checked code with no position → `location_required`, and the pending scan is kept so "Try again" works
- Position sent to a code that does not need it → ignored, and the record shows "not checked"
- Session setting changed after a code was made → the code's own setting applies (SES-3)
- Refusal log lines carry reason, accuracy and rounded distance, and never coordinates (LOC-4)
- The attendance row stores only the result, never coordinates

**`test_qr.py`**
- Lifetime 0 and 1,441 refused; 1 and 1,440 accepted; default 10 (QR-1)
- New code cancels the previous one (QR-2); stopping a code; `GET` returns 404 `no_active_qr` after expiry or stop
- Validity function at the edges: at `created_at`, one second before `expires_at`, at `expires_at`, at `revoked_at`
- Tokens are 22 URL-safe characters and unique
- The SVG matches the one `segno` makes for `{APP_BASE_URL}/s/{token}`, so the image encodes the right link
- Generating with the check on: missing position → `location_unavailable`, imprecise → `location_imprecise`, good → stored with the code (LOC-1)

**`test_auth.py`**
- Callback with the personal-account tenant ID → redirect with `personal_account` (AUTH-1)
- MSAL error or state mismatch → `sign_in_failed` (AUTH-4)
- Cookie flags: `HttpOnly`, `SameSite=Lax`, `Secure` only for an HTTPS base URL; only the SHA-256 hash is stored; a new value is issued at sign-in
- Signed-in session lasts 7 days; anonymous session lasts 30 minutes; expired rows deleted at sign-in
- Pending scan survives sign-in
- `next`: `/check-in` kept; `//evil.example`, `https://evil.example` and `\evil` become `/`
- Graph failure → organisation falls back to the email domain; tenant cache reused within 24 hours
- Logout deletes the session row and clears the cookie

**`test_roles.py`**
- Every endpoint in spec section 3.8 called as an attendee, a non-owner organiser, the owner and an admin, with the expected status for each (one table-driven test)
- Removed organiser refused on the next request; their sessions stay visible to admins (ROLE-3)
- Binding: verified email on a verified domain binds; an unverified domain does not; an entry bound to another account is left alone (spec section 3.3)
- `ADMIN_EMAILS` sync adds and removes config rows; removing a config admin → `config_admin`; removing the last admin → `last_admin`; adding the same email and role twice → `duplicate_person`

**`test_sessions.py`**
- Title of 0 and 121 characters refused, 1 and 120 accepted; end not after start refused; unknown time zone refused (SES-1)
- In `Europe/London`, `2027-01-12T09:00` is stored as 09:00 UTC and `2027-07-01T09:00` as 08:00 UTC (summer time)
- List groups: a live code puts a session under "Taking attendance now" whatever its time; Upcoming soonest first; Past newest first; the expiry appears only while the code is valid; counts exclude removed entries (SES-2)
- `scope=all` refused for organisers
- Delete removes the session's codes, records and expected list (SES-4)

**`test_attendance.py` and `test_csv.py`**
- Manual add: name and email required, duplicate email refused, who and when recorded (ATT-3)
- Removal keeps the row with who and when, and it is not counted (ATT-4)
- List order is by recorded time, with present and removed separate (ATT-1)
- CSV: byte-order mark, CRLF, header row, the columns in order, times in the session's zone, file name with date and slug, rows in the order present, removed, missing (ATT-2, spec section 3.9)
- Cells starting with `=`, `+`, `-`, `@`, tab or carriage return get a leading apostrophe

**`test_expected.py`** (phase 6)
- Extraction from pasted text with mixed separators and from CSV text; lower-casing; duplicates removed; unreadable entries returned (EXP-1)
- 2,000 accepted, 2,001 refused; saving replaces the whole list
- Missing, "Not on list" and counts, matching on verified email for scans and entered email for manual entries (EXP-2)
- History lists own scans and matching manual entries, newest first, without removed entries (HIS-1)

**`test_security.py`**
- POST, PATCH, PUT and DELETE to `/api/*` and `/auth/logout` without the right `Origin` → `bad_origin`
- Response headers match spec section 3.10
- The real app has no `/__fake` or `/__test` routes
- Logs from a full check-in contain no cookie value, token or coordinate

### 4.2 End-to-end tests (`frontend/e2e/`)

These run in a real browser against the built app. Attendee tests use a phone viewport, and organiser tests use both phone and desktop. Each test starts from an empty database.

| Test | Steps and what it checks | Requirements |
|---|---|---|
| `checkin.spec.ts`: signed-out scan | Organiser makes a session and a code. A second browser, signed out, opens the code's link, passes the fake sign-in, and sees "Attendance recorded" with the session's title and time and the recorded time. The organiser's QR screen count goes to 1 within 10 seconds. | CHK-1, CHK-5, QR-4 |
| `checkin.spec.ts`: already signed in | The attendee is already signed in, opens the link, and is recorded with no extra tap | CHK-1 |
| `checkin.spec.ts`: duplicate | The same attendee opens the link again → "Already recorded" with the first time | CHK-3 |
| `checkin.spec.ts`: expired | Server clock moved past expiry, then the link is opened → "This QR code has expired" | QR-5 |
| `checkin.spec.ts`: expires during sign-in | Open the link, move the clock past expiry, finish sign-in → recorded. Repeat with the clock moved 11 minutes → "Your scan has timed out". | CHK-2 |
| `checkin.spec.ts`: bad link | `/s/not-a-token` → "This link does not work" | |
| `location.spec.ts`: in range | Browser position set 150 m from the organiser's → after "Share location and mark attendance", recorded with "Location passed" in the organiser's list | LOC-2 |
| `location.spec.ts`: out of range | 250 m away → "Too far from the session" | LOC-3 |
| `location.spec.ts`: permission refused, then given | "Location needed", then permission granted and "Try again" → recorded | LOC-3 |
| `location.spec.ts`: organiser imprecise | Organiser's accuracy 500 m → "Cannot use your location", and no code is made | LOC-1 |
| `location.spec.ts`: long-code warning | 4 h lifetime with the check off shows the QR-6 warning; with the check on, no warning | QR-6 |
| `auth.spec.ts` | Personal account → "Use your work account"; sign out returns to the sign-in screen; `/` sends an attendee to My attendance and an organiser to Sessions | AUTH-1, AUTH-3 |
| `sessions.spec.ts` | Create a session in `America/New_York` and see its times shown with that zone; edit it; dashboard groups and the live card with countdown; delete with confirmation. (As built, the old link of a deleted session says "This link does not work", because its code is deleted with it; `checkin.spec.ts` checks this.) | SES-1 to SES-5 |
| `qr.spec.ts` | New code replaces the old one (the old link says expired); stop the code; reload the QR screen and see the same code; full screen offered only at desktop width | QR-2, QR-4 |
| `attendance.spec.ts` | Add an attendee manually ("Added manually" tag), refuse a duplicate email, remove an entry (moves to "Removed", count drops), download the CSV and check its rows | ATT-1 to ATT-4 |
| `admin.spec.ts` | Admin adds an organiser by email ("Waiting for first sign-in"), that person signs in and creates a session, the admin removes them and their next page load is refused; the config admin has no Remove button; the Mine and All switch | ROLE-1 to ROLE-4 |
| `access.spec.ts` | A non-owner organiser and an attendee opening another person's session URL see "not allowed", not the data | Roles table, spec section 2.2 |
| `expected.spec.ts` (phase 6) | Paste 3 emails with one bad entry ("3 found, 1 could not be read"), save, check in one person → "1 of 3 attended", Missing (2), a non-listed attendee tagged "Not on list" | EXP-1, EXP-2 |
| `history.spec.ts` (phase 6) | After two check-ins, My attendance lists both, newest first | HIS-1 |
| `keyboard.spec.ts` | Check-in, location step and QR screen work with the keyboard alone, and focus is visible | NFR-3 (part) |

### 4.3 Checks on real devices and under load (phase 7)
Automated tests cannot cover these. Each one is recorded in STATUS.md with the date and the result.
- **Real sign-in and phones (NFR-1, NFR-4):** at least five phones, iOS Safari and Android Chrome, each signed out of Microsoft, timed from scan to confirmation through the tunnel or the pilot host. Every one must be under a minute. Run once with the location check on.
- **Load (NFR-2):** `scripts/load_checkin.py` sends 200 check-ins from 200 accounts within 2 minutes to one server process. Pass: no errors, exactly 200 records, and server time under 500 ms for each check-in (NFR-1).
- **Accessibility (NFR-3):** VoiceOver and TalkBack on the check-in and QR screens; colour tokens checked against spec section 4.3; light and dark mode.
- **Another tenant:** one sign-in from an account in a different organisation, to confirm the consent screen and organisation name. Record whether publisher verification was needed.
