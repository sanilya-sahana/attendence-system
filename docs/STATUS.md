# Status

## Done
- Initial docs
- Intent interview (21 Dec 2026): docs/intent.md rewritten; the earlier open questions are answered there
- docs/spec.md drafted (21 Dec 2026): requirements, design and UI, with concerns at the top
- UI mockups (21 Dec 2026): three designs in docs/mockups/, each at desktop and mobile width with a screenshot. The owner chose mockup A, "Session desk". Spec section 4 and SES-2 were updated to match. Mockups B and C are kept for reference only.
- Colour shades approved (21 Dec 2026): the text shades, tints and the large-text rule for white on Cerulean and Raspberry are in .claude/skills/brand/SKILL.md ("Accessible shades")
- docs/plan.md drafted (21 Dec 2026): files, phased order of work, risks, and proof (unit, end-to-end and real-device tests). The owner approved its three additions to the spec: Playwright end-to-end tests, `backend/app/clock.py`, and the test-only fake sign-in server `backend/tests/e2e_app.py`
- AGENT.md renamed to AGENTS.md (21 Dec 2026)
- Plan phase 0 (21 Dec 2026): owner approved the dependency list and the spec's additions; docs/TECH_STACK.md filled in; stale BRAND.md and AGENT.md references fixed
- Plan phase 1, foundations (21 Dec 2026): backend and frontend skeletons, schema, sign-in and sign-out (MSAL behind a fakeable interface), /api/me, config admins, security headers, Origin and redirect checks, test harness with fake Microsoft sign-in (backend/tests/e2e_app.py) and Playwright. Not yet checked with a real Entra registration.
- Plan phase 2, core loop (21 Dec 2026): sessions, dashboard, QR codes, scan and check-in, attendance list, polling. Not yet tried on a real phone through a tunnel.
- Plan phase 3, admin screen (21 Dec 2026): add and remove organisers and admins, binding through a verified email, Mine and All switch. An entry added while the person is already signed in binds on their next request, not only at their next sign-in.
- Plan phase 4, organiser tools (21 Dec 2026): manual add, removal kept as removed, CSV export.
- Plan phase 5, location check (21 Dec 2026): organiser position on code generation, attendee check within 200 m and 100 m accuracy, refusal logging without coordinates. Not yet tried on a real phone.
- Plan phase 6, should-haves (21 Dec 2026): expected attendee list (paste or CSV file, Missing group, Not on list, "x of y attended"), attendee history.
- Plan phase 7, partly (21 Dec 2026): README run instructions; load script backend/scripts/load_checkin.py passed locally (200 check-ins in 22 s, all recorded once, slowest check-in 159 ms).
- Guest sign-in (21 Dec 2026), at the owner's request while Microsoft sign-in is unavailable: `GUEST_SIGN_IN=true` offers "Continue as guest" (full name and email, not checked). Off by default; a guest gets the roles listed for the typed email, without binding them. intent.md, spec.md, README and .env.example note it.
- Fixed (21 Dec 2026): on the expected list page, text typed before the saved list loaded was overwritten, so Save could store an empty list. The form now waits for the load. Found as a test that failed 1 run in 16.
- Tunnel fix (22 Dec 2026): Microsoft dev tunnels rewrite the page's Origin to http://localhost:5173, so every change through the tunnel was refused as "came from another site". The Origin check now also accepts exactly that rewrite: X-Forwarded-Host must be the APP_BASE_URL host and Origin must be http:// plus the forwarded Host. Other sites' Origins still pass through the tunnel unchanged and are refused. Checked against the live tunnel.
- Fixed (22 Dec 2026): on the session list, "Show QR code" and "Open session" touched and sat at different heights on desktop. The desk-only class reset the button row's display; it now only hides on phones. Labels stay on one line and the row wraps when narrow.
- Location off on the attendee's phone (22 Dec 2026): "Share location and mark attendance" now shows "Turn on location" with steps for iPhone or Android (or "Location needed" when only this site is blocked), and Try again asks for the location again at once. The browser tests stand in for a phone with location off; still to try on real iPhone and Android phones.
- `npm test` (22 Dec 2026): one command in frontend/ runs the backend tests, the type check and the end-to-end tests, and fails if any fails (checked with two deliberate failures). AGENTS.md now requires it to pass before work is reported as done.
- Compared with mockup A (22 Dec 2026): the app was seeded with the mockup's sessions and people at 12 Jan 2027 09:12 and screenshotted with Playwright at 1280 px and 390 px next to the mockup. Fixed: session times in JetBrains Mono on the live card and session page; "No QR code yet" on upcoming rows with no other note; no top bar on the QR screen and the code on a square white background; check-in card spacing; on the session page, no progress bar, the table header on one line and "Remove" fitted beside the email on phones. Kept on purpose: the "Remove" action (ATT-4) and no icons on two-to-a-row phone buttons (spec 4.3), the 44 px switch buttons (touch size), and "and N not on the list" next to the count, which explains why the count can be lower than the rows shown. The mockup's "Show all 37" link was not added: the spec does not ask for a shortened list. Screenshots (mockup, before, after): docs/screenshots/mockup-a/.
- `npm start` (22 Dec 2026): a root package.json (no dependencies) and scripts/dev.mjs start the backend and the frontend together, with prefixed output; if either stops the other is stopped, and Ctrl+C stops both. Checked that it stops cleanly when the ports are taken; a normal start not yet run, because the owner's own servers held ports 8000 and 5173.
- Docker (22 Dec 2026): Dockerfile (frontend built on Node 24, run on Python 3.13 slim as a non-root user, access log off), compose.yaml (settings from .env, database on a volume, HOST_PORT and APP_BASE_URL overridable) and .dockerignore. Checked: the image builds (249 MB) and is healthy; pages, headers, Origin check, guest sign-in, a full scan and check-in, and the database surviving a recreated container all work; the image has no tests or .env; the QR token never appears in the logs. Compose checked on a spare port. Real HTTPS hosting is still to do.
- Tests (22 Dec 2026): `npm test` passes: 269 backend tests (pytest), type check, 45 end-to-end tests (Playwright).

## Next
- Turn guest sign-in off (`GUEST_SIGN_IN=false`) once Microsoft sign-in works, and before the app is reachable by others; then consider removing it
- Dev team: Entra test registration (spec section 3.2), then fill in .env; start publisher verification
- Sign in with a real work account on localhost (phase 1 check), then from another organisation's account
- Choose a tunnel tool; check in from a real phone (phase 2 check) and with the location check on (phase 5 check)
- Phase 7 still to do: hosting, privacy notice, timing on five or more phones, VoiceOver and TalkBack walk-through

## Open questions
- Where will the app be hosted? This also decides whether SQLite stays.
- Which HTTPS tunnel tool should be used to test with phones?
- Which department runs the pilot, for how long, and what attendance process does it replace today?
- When will publisher verification start, and who holds the Partner Center account? Until the app is verified, people from companies that block unverified apps cannot sign in.
- Who writes the privacy notice, and on what legal basis is attendees' data processed?
