# QR Attendance: MVP specification

Draft for review, 21 December 2026.
Built from docs/intent.md (agreed 21 December 2026) and .claude/skills/brand/SKILL.md. If this spec and intent.md disagree, intent.md wins until the owner changes it.
UI design: mockup A, "Session desk" (docs/mockups/mockup-a-session-desk.html, with a screenshot beside it), chosen by the owner on 21 December 2026. Section 4 describes it.

## Concerns

### Needs a decision or an action

1. **People from other companies may not be able to sign in until the app is publisher-verified.** Since November 2020, users cannot consent to most newly registered multi-tenant apps from unverified publishers, and many companies allow consent only to verified apps. An attendee from such a company gets a "Need admin approval" screen from Microsoft. A pilot inside our own tenant is not affected.
   *Action:* the dev team should start verification early. It needs a Microsoft Partner Network ID (from Partner Center) and a domain verified in our tenant. Until then, the app explains the problem in plain words (AUTH-4).

2. **Phones cannot reach a laptop, so "run it locally" does not cover scanning.** Entra accepts plain-HTTP redirect addresses only for localhost, and browsers share location only over HTTPS. Testing with real phones needs a public HTTPS address: a tunnel at first, then hosting before the pilot.
   *Decision:* which tunnel tool to use for phone testing, and where to host the pilot (still open in STATUS.md).

3. **The app stores personal data about people from other organisations.** This includes their name, work email, organisation, check-in time and whether a location check passed. Data protection law (for example GDPR) is likely to apply, and Microsoft's consent screen links to the app's privacy statement.
   *Action:* name an owner for a short privacy notice and agree the legal basis. The design keeps data to a minimum (section 3.10).

4. **Dependencies need approval.** AGENTS.md says to ask before adding a dependency, and docs/TECH_STACK.md is empty.
   *Decision:* approve the short list in section 3.12. It then goes into TECH_STACK.md.

5. **Some brand colour pairs fail WCAG AA contrast for normal-size text.** AA needs 4.5:1. White on Cerulean measures 3.96:1 and white on Raspberry 3.62:1. As text on white, Sea Green (1.89:1), Marigold (1.62:1) and Coral (2.35:1) are unreadable. The design uses these fills only behind large bold text or icons, and it adds a darker and a lighter text shade of each colour (section 4.3).
   *Decided 21 December 2026:* the owner approved the ten text shades, the pale tints and the large-text rule for white on Cerulean and Raspberry, unchanged. They are now in .claude/skills/brand/SKILL.md under "Accessible shades".

### Handled in this design, but worth knowing

6. **Granting roles by email could be abused from another tenant.** Anyone from any Entra tenant can sign in, and a tenant's admin can give their own users any email address. Microsoft says never to authorise on the `email` claim. So each organiser or admin entry is tied to a Microsoft account the first time someone signs in with that email. This happens only if the email's domain is verified by that person's own organisation, which the server checks through Microsoft Graph. From then on the role follows the account, not the email. The entries from ADMIN_EMAILS are included. One side effect: someone whose email domain is not verified in their organisation's tenant cannot be made an organiser or admin. See section 3.3.

7. **The location check deters people; it does not prove they are present.** The attendee's browser reports the location, and developer tools or spoofing apps can fake it. The server can check only what it is told, so this check cannot meet AGENTS.md's "never trust the client". Accuracy also varies. Phones usually manage tens of metres, while laptops without GPS often know only roughly where they are.
   The design refuses readings less precise than 100 m, both from the organiser when generating a code and from the attendee. In practice, organisers will need to generate location-checked codes on a phone. Review the 200 m radius and the 100 m cut-off after the first pilot sessions. Refusals are logged by reason, without coordinates, to help with that.

8. **A 24-hour code is easy to pass on.** intent.md allows lifetimes of up to 24 hours. Without the location check, a forwarded link works anywhere for the code's whole lifetime. The app warns the organiser when they choose more than 60 minutes without the location check (QR-6).

9. **The MVP is much larger than the first draft.** The admin screen and the location check are the biggest pieces. Section 6 orders the work so that the core scan-and-attend loop can be tried on real phones first.

10. **SQLite assumes a single server process.** That is ample for 200 check-ins within a few minutes, and it keeps local running simple. If the chosen hosting runs several instances or has no persistent disk, the database needs to move (for example to PostgreSQL).

Minor points:
- Manual entries have no Microsoft account, so they are matched by email. If that person later scans, they are told they are already recorded only when their verified email matches the entry.
- Sign-in tokens carry only a tenant ID, so the organisation name comes from Microsoft Graph. This uses `User.Read`, which new app registrations include by default. If the lookup fails, the app shows the email domain instead.
- Fonts are served by the app rather than from Google's servers, so attendees' browsers never contact Google. The fonts and their licence are unchanged.
- QR tokens are stored as issued, not hashed, so that an organiser can reopen the current code. Anyone who can read the database could add attendance directly anyway.
- Signing out of the app does not sign the person out of Microsoft.

### Additions to intent.md made by this spec

intent.md is silent on these points, so the spec fills them in. Please confirm or strike them.
- After scanning, an attendee has 10 minutes to finish signing in. Working assumption 2 needs some limit.
- A location reading less precise than 100 m is refused, for both organiser and attendee, with its own message.
- The organiser sees a warning when a code lasts more than 60 minutes without the location check.
- Organiser and admin entries bind to an account through an email on a domain verified by the person's organisation (concern 6).
- Organisers can reopen the current QR code until it expires, and the QR screen shows a live count.
- The CSV file includes removed entries and, when there is an expected list, the people who are missing.
- Someone whose entry was removed can mark attendance again.
- Each session has a time zone, which defaults to the organiser's.
- Sign-in lasts 7 days on a browser.
- When an organiser loses the role, their sessions stay and admins can still manage them.
- Guest sign-in (owner's request, 21 Dec 2026), temporary and off by default (`GUEST_SIGN_IN`). When on, `/auth/login` sends people to `/sign-in`, which offers Microsoft (`/auth/login?method=microsoft`) and "Continue as guest" (`POST /auth/guest` with name, email and next, behind the Origin check). A guest is `tenant_id = "guest"`, `object_id` = the lower-cased email, and that email is also the match email, with organisation "Guest". Roles come from the `people` rows for that email on each request and are never bound. Guest sign-ins stop working when the switch is turned off.
- The session list puts sessions with a live QR code first, under "Taking attendance now", with the count and time left (SES-2). intent.md says sessions are sorted by scheduled time, so this one group is sorted by code instead. It comes from mockup A.

## 1. Overview

An organiser creates a session and shows a QR code. Attendees scan it with their phone's camera, sign in with their Microsoft work account and are recorded. The organiser sees who attended, corrects the list if needed and downloads it. Admins decide who can organise.

One FastAPI process serves the API, the sign-in endpoints and the built React app from a single HTTPS origin. Data is stored in SQLite. Microsoft Entra ID handles sign-in, and Microsoft Graph supplies the organisation's name.

## 2. Requirements

Priority: **M** is must have. **S** is should have, which can move to a later release if time runs short (see intent.md).

### 2.1 Terms
- **Account**: a Microsoft work or school account, identified by its tenant ID and object ID (`tid` + `oid`).
- **Verified email**: an email address whose domain is verified by the account's own tenant. The server first tries the `email` claim, then `preferred_username`, and lower-cases the address. Some accounts have none. Verified emails are used only to bind roles and to match people against manual entries and expected lists.
- **Session**: a meeting or event that attendance is taken for.
- **QR code**: a link to one session. It works until it expires or is replaced.
- **Scan**: opening a QR code's link on a phone.

### 2.2 Roles and permissions

Every signed-in person is an attendee. Organisers and admins are named in the admin screen.

| Action | Attendee | Organiser | Admin |
|---|---|---|---|
| Mark attendance, see own history | Yes | Yes | Yes |
| Create sessions | No | Yes | Yes |
| View, edit or delete a session; show its QR code; manage its attendance and expected list; download its CSV | No | Own sessions | All sessions |
| Add and remove organisers and admins | No | No | Yes |

### 2.3 Functional requirements

#### Sign-in (AUTH)
- **AUTH-1 (M)** People sign in with a Microsoft work or school account from any Entra tenant. Personal Microsoft accounts are refused with a message asking for a work account.
- **AUTH-2 (M)** A person is identified by their account. Their name, email and organisation are taken from the sign-in and stored with each record as they were at that time.
- **AUTH-3 (M)** Sign-in lasts 7 days on a browser. Every screen offers "Sign out".
- **AUTH-4 (M)** If sign-in fails, or the person's organisation must approve the app first, the app says so in plain words and suggests contacting their IT team.

#### People and roles (ROLE)
- **ROLE-1 (M)** The admins listed in server config (`ADMIN_EMAILS`) exist from first start. They cannot be removed in the app.
- **ROLE-2 (M)** An admin adds a person as organiser or admin by work email. The entry shows "Waiting for first sign-in" until that person signs in with a matching verified email. It is then tied to their account and shows their name and organisation.
- **ROLE-3 (M)** An admin can remove an organiser or admin, and the change takes effect on that person's next request. The last admin cannot be removed. A removed organiser's sessions remain, and admins can manage them.
- **ROLE-4 (M)** Admins can do everything organisers can, for any session.

#### Sessions (SES)
- **SES-1 (M)** An organiser creates a session with:
  - a title of 1–120 characters
  - a date, a start time and an end time, with the end after the start
  - a time zone, defaulting to the organiser's browser time zone
  - a location check setting, off by default
- **SES-2 (M)** Organisers see their own sessions in three groups. Admins can switch between "My sessions" and "All sessions".
  - **Taking attendance now:** sessions with a valid QR code, whatever their scheduled time. Each shows the count, the expiry time and the time left.
  - **Upcoming:** sessions that have not ended, soonest first.
  - **Past:** sessions that have ended, newest first, with their count.

  While the first group is not empty, the list refreshes every 10 seconds.
- **SES-3 (M)** An organiser can edit their own session. A change to the location check setting applies to the next QR code.
- **SES-4 (M)** An organiser can delete their own session after confirming. This permanently deletes its QR codes, attendance records and expected list.
- **SES-5 (M)** Session times are always shown in the session's time zone, with the zone name.

#### QR codes (QR)
- **QR-1 (M)** An organiser generates a QR code for a session and picks its lifetime: 5 min, 10 min (default), 30 min, 1 h, 4 h or 24 h, or a custom number of minutes from 1 to 1,440.
- **QR-2 (M)** A session has one active code at a time. Generating a new code cancels the previous one immediately. The organiser can also stop the current code.
- **QR-3 (M)** The code holds a link to the app. Attendees open it with the phone's own camera; there is no scanner in the app.
- **QR-4 (M)** The QR screen:
  - shows the expiry time with the time zone and a countdown
  - shows the number of people recorded, updated within 10 seconds
  - can go full screen for projection
  - lets the organiser reopen the current code, after a reload or on another device, until it expires
- **QR-5 (M)** The server decides whether a code is valid. A code is valid from creation until its expiry or its cancellation, whichever comes first.
- **QR-6 (M)** Choosing a lifetime of more than 60 minutes for a session without the location check shows the warning in section 4.4.

#### Location check (LOC)
- **LOC-1 (M)** When the location check is on, generating a code captures the organiser device's position. Generation is refused if the position is unavailable or less precise than 100 m. The message suggests using a phone or turning off the check.
- **LOC-2 (M)** An attendee at a location-checked session must share their location. Attendance is accepted only if the reading is within 100 m accuracy and the attendee is no more than 200 m from the position captured with the code.
- **LOC-3 (M)** A refused location (not shared, too imprecise, or too far away) shows its own message. The attendee can try again while the scan is still valid (CHK-2).
- **LOC-4 (M)** The attendance record stores only the result of the check, never the attendee's coordinates. The organiser's captured position is stored with the QR code and deleted with the session.

#### Check-in (CHK)
- **CHK-1 (M)** Scanning a valid code and signing in, if needed, marks attendance. Without the location check, no further tap is needed.
- **CHK-2 (M)** The time of the scan is what counts. A code that was valid when scanned is honoured even if it expires or is replaced while the attendee signs in, provided check-in completes within 10 minutes of the scan.
- **CHK-3 (M)** A person can be recorded once per session. A second attempt shows "Already recorded" with the original time, and two attempts at the same moment produce a single record. If the organiser removed a person's entry, that person can mark attendance again.
- **CHK-4 (M)** A scan by someone whose verified email matches a manual entry in the same session counts as already recorded.
- **CHK-5 (M)** The confirmation shows the session's title and time and the recorded time. A refusal shows the reason and what to do next (section 4.4).

#### Attendance view (ATT)
- **ATT-1 (M)** The organiser sees the attendance list in order of recorded time, with the count at the top. Each entry shows:
  - name, email, organisation and recorded time
  - how the entry was made (scanned or added manually)
  - the location result, if the check was on
- **ATT-2 (M)** The organiser can download the list as a CSV file (section 3.9).
- **ATT-3 (M)** The organiser can add an attendee manually. Name and email are required and organisation is optional. The recorded time is the moment the entry is added. The entry is marked as manual and records who added it and when. A duplicate email is refused.
- **ATT-4 (M)** The organiser can remove an entry after confirming. The entry is kept as removed, with who removed it and when. It appears in a separate "Removed" group and in the CSV file, and it is not counted.

#### Expected attendee list (EXP)
- **EXP-1 (S)** The organiser sets the list by pasting emails, with any separators, or by choosing a CSV file. The app picks out the email addresses, lower-cases them and removes duplicates. It shows how many were found and lists any entries it could not read. Saving replaces the whole list, which can hold up to 2,000 emails.
- **EXP-2 (S)** When a list exists, the attendance view:
  - shows a "Missing" group
  - tags attendees who are not on the list "Not on list"
  - shows the count as "37 of 120 attended"

  Matching uses verified emails for scans and the entered email for manual entries.
- **EXP-3 (S)** The CSV file includes the people who are missing.

#### Attendee history (HIS)
- **HIS-1 (S)** An attendee sees the sessions they attended, newest first, with the session time and the recorded time. The list covers their scans and any manual entries that match their verified email, and leaves out removed entries.

### 2.4 Non-functional requirements
- **NFR-1 Speed.** On a phone, check-in takes under a minute from scan to confirmation, including Microsoft sign-in. Server work for a check-in takes under 500 ms.
- **NFR-2 Load.** One server process handles 200 check-ins within 2 minutes without errors or duplicates.
- **NFR-3 Accessibility.** The app meets WCAG 2.2 AA, and status is never shown by colour alone (.claude/skills/brand/SKILL.md).
- **NFR-4 Browsers.** The last two major versions of iOS Safari and Android Chrome for attendees. The last two major versions of Edge, Chrome, Safari and Firefox on desktop for organisers.
- **NFR-5 Time.** The server stores times in UTC. The app always shows them with a time zone.
- **NFR-6 Security.** The server enforces every rule. Secrets live only in `.env`.
- **NFR-7 Running locally.** One command starts the backend and one starts the frontend. Microsoft sign-in is the only outside service needed.

### 2.5 Out of scope
- Personal Microsoft accounts and other sign-in methods.
- A scanner in the app, or a native mobile app.
- Presence checks other than QR expiry and the optional location check, such as spoken codes, network checks or rotating codes.
- Recurring sessions, notifications or emails, calendar or Teams integration, other languages, and editing recorded times.

## 3. Design

### 3.1 Architecture

```
 Browser (phone or laptop)         App server: one FastAPI process         Microsoft
 +-------------------------+       +-------------------------------+       +----------------------+
 | React app               | HTTPS | /api/*   JSON API             |       | Entra ID sign-in     |
 | cookie: qa_session      |------>| /auth/*  sign-in (MSAL)       |<----->| login.microsoft...   |
 | no tokens in the browser|       | /s/{t}   scan entry point     |       | Graph /organization  |
 +-------------------------+       | /*       built React app      |       +----------------------+
                                   | SQLite   data/attendance.db   |
                                   +-------------------------------+
```

- The server signs people in itself, using the authorisation code flow with PKCE as a confidential client. The browser holds only an opaque session cookie. This keeps all rules on the server, as AGENTS.md requires.
- Everything is served from one origin, so cookies, redirects and the browser location API work without cross-origin set-up. In development, Vite proxies `/api`, `/auth` and `/s` to FastAPI to keep a single origin.

### 3.2 Sign-in and identity

**Flow**
1. `GET /auth/login?next=/path` creates or reuses a browser session and starts an MSAL auth code flow with:
   - authority `https://login.microsoftonline.com/organizations`, which allows work and school accounts only
   - scope `User.Read`; MSAL adds `openid`, `profile` and `offline_access`
   - redirect URI `{APP_BASE_URL}/auth/callback`
   - `response_mode=query`

   The flow state goes into the browser session, and the server redirects to Microsoft. Using `response_mode=query` makes the return trip a plain GET, so the `SameSite=Lax` cookie is sent with it.
2. `GET /auth/callback` hands the query to MSAL, which checks the state and nonce and redeems the code. The ID token comes straight from Microsoft's token endpoint over TLS. The server then:
   1. Refuses tenant ID `9188040d-6c67-4c5b-b112-36a304b66dad` (personal accounts) with `personal_account`.
   2. Reads the organisation: `GET https://graph.microsoft.com/v1.0/organization?$select=displayName,verifiedDomains`, cached per tenant for 24 hours in `tenants`. If the call fails, it uses the email domain as the name and treats the verified domains as unknown.
   3. Works out the verified email (section 2.1).
   4. Binds any waiting role entries (section 3.3).
   5. Issues a new session ID, keeping any pending scan, and redirects to `next`.
3. The Graph access token is used once and thrown away. No refresh tokens or token cache are stored.
4. `POST /auth/logout` deletes the browser session and clears the cookie.

**Claims used:** `tid`, `oid`, `name`, `preferred_username`, and `email` (an optional claim, turned on in the registration).

**Entra app registration** (done by our dev team)
- Supported account types: accounts in any organisational directory (multi-tenant).
- Platform: Web. Redirect URIs:
  - `http://localhost:5173/auth/callback` for development
  - the tunnel's `https://…/auth/callback` for phone testing
  - the pilot host's `https://…/auth/callback`
- A client secret, stored in `.env`. Note its expiry date.
- API permissions: Microsoft Graph, delegated `User.Read` (present by default).
- Token configuration: add the optional `email` claim to the ID token. Leave `removeUnverifiedEmailClaim` at its default, which for new multi-tenant apps drops emails from unverified domains.
- Branding: name "QR Attendance", logo, privacy statement URL, publisher domain. Then apply for publisher verification (concern 1).

### 3.3 Organisers and admins: binding people to accounts
- An admin enters an email and a role. That creates a `people` row with no account attached.
- At each sign-in, if the person has a verified email, every unbound `people` row with that email is bound to their account, recording the tenant ID, object ID, name, organisation and time.
- Rows already bound to another account are left alone. The admin screen shows them as bound to that account.
- Roles are looked up by account on every request. A removed role takes effect on the next request.
- At startup, the server syncs `ADMIN_EMAILS` into `people` rows with `source = 'config'`. It adds missing rows and deletes config rows that are no longer listed. The admin screen does not offer removal for these rows.
- The server refuses to remove the last admin, counting both config and app admins.
- A session's owner is stored as an account. If the owner loses the organiser role, the session stays and only admins can open it. If the role is given back, the person regains access.

### 3.4 Scan and check-in

```
 Attendee's phone                       App server                              Microsoft
   | open QR link: GET /s/{token}         |                                         |
   |------------------------------------->| code valid now? save pending scan       |
   |                                      | (qr id, scanned_at) in browser session  |
   |<-- 302 /auth/login?next=/check-in ---|  (or straight to /check-in if signed in)|
   |------------------------------- sign in -------------------------------------->|
   |<------------------------------ 302 /auth/callback?code=... -------------------|
   |------------------------------------->| redeem code, organisation (cached)      |
   |<-- 302 /check-in --------------------|                                         |
   | GET /api/check-in                    | pending scan details                    |
   | [location on: browser asks to share] |                                         |
   | POST /api/check-in                   | apply rules, record or refuse           |
   |<-- 201 recorded, or error code ------|                                         |
```

**`GET /s/{token}`**
1. No code has this token: redirect to `/check-in?error=invalid`.
2. The code has expired or been cancelled: redirect to `/check-in?error=expired`.
3. Otherwise, save the pending scan (QR id, `scanned_at` = now) in the browser session. If there is no browser session, create an anonymous one that lasts 30 minutes. A new scan replaces an older pending one.
4. If the person is signed in, redirect to `/check-in`. If not, redirect to `/auth/login?next=/check-in`.

**`POST /api/check-in`.** Rules are applied in this order, and the first one that fails decides the answer.

| # | Check | Result if it fails | Pending scan |
|---|---|---|---|
| 1 | Signed in | 401 `not_signed_in` | kept |
| 2 | A pending scan exists | 404 `no_scan` | none |
| 3 | No more than 10 minutes since `scanned_at` | 410 `scan_timed_out` | cleared |
| 4 | The code and its session still exist, and the code was valid at `scanned_at` | 410 `expired` | cleared |
| 5 | No active record for this account, or for this verified email, in the session | 409 `already_marked` (includes the original time) | cleared |
| 6 | If the code needs a location: a position was sent | 422 `location_required` | kept |
| 7 | If the code needs a location: accuracy is 100 m or better | 422 `location_imprecise` | kept |
| 8 | If the code needs a location: distance is 200 m or less | 403 `out_of_range` | kept |
| 9 | Insert the record. If the unique index rejects it, answer 409 `already_marked` | 201 recorded | cleared |

Check 4 repeats the check made at scan time, as a safeguard. A pending scan that is kept lets the attendee fix the problem and try again within the 10 minutes.

**`/check-in` page**
- With `?error=`, it shows that message.
- Otherwise it calls `GET /api/check-in`.
  - If no location is needed, it posts straight away and shows the result.
  - If a location is needed, it shows the session and the "Share location and mark attendance" button. The browser's permission prompt comes after that tap, so attendees expect it.
- If the browser refuses or cannot get a location, the page explains how to fix it, with steps for the attendee's phone, and "Try again" asks for the location again straight away (22 Dec 2026). "Turn on location" is shown when the phone's location is off: Android Chrome answers "position unavailable" or times out, or the site is allowed but the device refused. "Location needed" is shown when the site is blocked. Safari on iPhone gives the same answer for both, so iPhone always gets "Turn on location" with steps that cover both. A page cannot switch location on or open the phone's settings.

### 3.5 QR codes
- **Token:** `secrets.token_urlsafe(16)`, which is 128 bits, unguessable, and 22 characters long. The link is `{APP_BASE_URL}/s/{token}`. A short link keeps the code sparse, so it scans from the back of a room.
- **Generating:** cancel the session's active code (set `revoked_at`). Then create a new one with `expires_at` = now + the chosen minutes. If the session has the location check on, copy that setting onto the code and store the organiser's position with it.
- **Validity:** a code is valid at time *t* when `created_at ≤ t < expires_at` and either `revoked_at` is empty or *t* is before `revoked_at`.
- **Image:** the server makes an SVG with `segno` (error correction level M, 4-module quiet zone). The browser shows it as an `<img>` with a data URI, always dark modules on white, even in dark mode.
- **QR screen:** polls `GET /api/sessions/{id}/qr` every 5 seconds for the count and expiry. When the code expires, the screen says so and offers "Generate a new QR code".

### 3.6 Location check
- **Browser:** `navigator.geolocation.getCurrentPosition` with `enableHighAccuracy: true`, `timeout: 15000` and `maximumAge: 0`. This needs HTTPS (localhost is allowed).
- **Organiser:** when the session has the check on, the browser gets a position before asking for a code. The server refuses a missing position (`location_unavailable`) or accuracy worse than 100 m (`location_imprecise`).
- **Attendee:** the browser sends latitude, longitude and accuracy with `POST /api/check-in`. The server computes the great-circle (haversine) distance, using an Earth radius of 6,371,008.8 m.
- **Fixed values** in code: radius 200 m, maximum accuracy 100 m.
- **Logging:** each refusal is logged with its reason code, the reported accuracy, and the distance rounded to 50 m. Coordinates are never logged. This is for tuning after the pilot (concern 7).

### 3.7 Data model (SQLite)

Each connection sets `PRAGMA foreign_keys = ON` and `busy_timeout = 5000`. The database uses WAL mode. Times are UTC ISO 8601 text. `schema.sql` runs at startup with `CREATE TABLE IF NOT EXISTS`; there is no migration tool in the MVP.

```sql
CREATE TABLE tenants (
  tenant_id        TEXT PRIMARY KEY,
  display_name     TEXT,
  verified_domains TEXT NOT NULL,          -- JSON array of lower-case domains
  fetched_at       TEXT NOT NULL
);

CREATE TABLE people (                       -- organisers and admins
  id           INTEGER PRIMARY KEY,
  email        TEXT NOT NULL,               -- lower-case
  role         TEXT NOT NULL CHECK (role IN ('organiser', 'admin')),
  source       TEXT NOT NULL CHECK (source IN ('config', 'app')),
  added_by     TEXT,                        -- "Name <email>"; NULL for config
  added_at     TEXT NOT NULL,
  tenant_id    TEXT,                        -- set on first matching sign-in
  object_id    TEXT,
  name         TEXT,
  organisation TEXT,
  bound_at     TEXT,
  UNIQUE (email, role)
);
CREATE INDEX people_account ON people (tenant_id, object_id);

CREATE TABLE sessions (
  id              INTEGER PRIMARY KEY,
  title           TEXT NOT NULL,
  starts_at       TEXT NOT NULL,            -- UTC
  ends_at         TEXT NOT NULL,            -- UTC
  time_zone       TEXT NOT NULL,            -- IANA name, e.g. Europe/London
  location_check  INTEGER NOT NULL DEFAULT 0,
  owner_tenant_id TEXT NOT NULL,
  owner_object_id TEXT NOT NULL,
  owner_name      TEXT NOT NULL,
  owner_email     TEXT,
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL
);
CREATE INDEX sessions_owner ON sessions (owner_tenant_id, owner_object_id);

CREATE TABLE qr_codes (
  id                INTEGER PRIMARY KEY,
  session_id        INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  token             TEXT NOT NULL UNIQUE,
  created_at        TEXT NOT NULL,
  expires_at        TEXT NOT NULL,
  revoked_at        TEXT,
  location_required INTEGER NOT NULL,
  latitude          REAL,                   -- organiser's position, only if required
  longitude         REAL,
  accuracy_m        REAL
);

CREATE TABLE browser_sessions (
  id_hash            TEXT PRIMARY KEY,      -- SHA-256 of the cookie value
  tenant_id          TEXT,                  -- NULL until signed in
  object_id          TEXT,
  name               TEXT,
  email              TEXT,                  -- for display
  match_email        TEXT,                  -- verified email, or NULL
  organisation       TEXT,
  auth_flow          TEXT,                  -- MSAL flow state while signing in (JSON)
  next_path          TEXT,
  pending_qr_id      INTEGER,               -- no foreign key: a deleted session must answer "expired"
  pending_scanned_at TEXT,
  created_at         TEXT NOT NULL,
  expires_at         TEXT NOT NULL
);

CREATE TABLE attendance (
  id               INTEGER PRIMARY KEY,
  session_id       INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  source           TEXT NOT NULL CHECK (source IN ('scan', 'manual')),
  tenant_id        TEXT,                    -- NULL for manual entries
  object_id        TEXT,
  name             TEXT NOT NULL,
  email            TEXT,                    -- as shown
  match_email      TEXT,                    -- verified email (scan) or entered email (manual)
  organisation     TEXT,
  recorded_at      TEXT NOT NULL,
  qr_id            INTEGER REFERENCES qr_codes(id) ON DELETE SET NULL,
  location_checked INTEGER NOT NULL DEFAULT 0, -- 1 = passed the location check
  added_by         TEXT,                    -- manual entries: "Name <email>"
  removed_at       TEXT,
  removed_by       TEXT
);
CREATE UNIQUE INDEX attendance_one_per_account
  ON attendance (session_id, tenant_id, object_id)
  WHERE removed_at IS NULL AND object_id IS NOT NULL;
CREATE UNIQUE INDEX attendance_one_per_email
  ON attendance (session_id, match_email)
  WHERE removed_at IS NULL AND match_email IS NOT NULL;

CREATE TABLE expected_attendees (
  session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  email      TEXT NOT NULL,                 -- lower-case
  PRIMARY KEY (session_id, email)
);
```

- There is deliberately no users table. A person's details live on the records they create, so deleting a session removes them (section 3.10).
- The two partial unique indexes enforce "once per session" (CHK-3, CHK-4) in the database itself, so simultaneous requests cannot create duplicates.
- Expired `browser_sessions` rows are deleted at each sign-in.

### 3.8 API

All JSON. Errors look like `{"error": "<code>", "message": "<plain English>"}`, and the frontend picks its wording from the code (section 4.4). Validation errors return 422 with field messages.

| Method and path | Who | Purpose |
|---|---|---|
| `GET /auth/login?next=` | anyone | Start sign-in |
| `GET /auth/callback` | anyone | Finish sign-in, then redirect |
| `POST /auth/logout` | signed in | Sign out |
| `GET /s/{token}` | anyone | Scan entry point (section 3.4) |
| `GET /api/me` | signed in | Name, email, organisation, `is_organiser`, `is_admin` |
| `GET /api/check-in` | signed in | Pending scan: session details, `location_required` |
| `POST /api/check-in` | signed in | Mark attendance; body `{latitude?, longitude?, accuracy_m?}` |
| `GET /api/me/attendance` | signed in | Own history (HIS-1) |
| `GET /api/sessions?scope=mine\|all` | organiser, admin (`all`: admin only) | List sessions. Each one carries its times and time zone, `location_check`, the present count, the expected-list size (or null), the active code's `expires_at` (or null) and, for `all`, the owner's name |
| `POST /api/sessions` | organiser, admin | Create; body `{title, starts_at, ends_at, time_zone, location_check}` |
| `GET /api/sessions/{id}` | owner, admin | Session, counts, whether a code is active |
| `PATCH /api/sessions/{id}` | owner, admin | Edit |
| `DELETE /api/sessions/{id}` | owner, admin | Delete with everything in it |
| `POST /api/sessions/{id}/qr` | owner, admin | New code; body `{minutes, latitude?, longitude?, accuracy_m?}`; returns `{svg, expires_at, location_required}` |
| `GET /api/sessions/{id}/qr` | owner, admin | Current code with `svg`, `expires_at` and counts, or 404 `no_active_qr` |
| `DELETE /api/sessions/{id}/qr` | owner, admin | Stop the current code |
| `GET /api/sessions/{id}/attendance` | owner, admin | `present`, `removed`, `missing` and counts |
| `GET /api/sessions/{id}/attendance.csv` | owner, admin | CSV download (section 3.9) |
| `POST /api/sessions/{id}/attendance` | owner, admin | Manual entry; body `{name, email, organisation?}` |
| `DELETE /api/sessions/{id}/attendance/{record_id}` | owner, admin | Remove an entry (kept as removed) |
| `GET /api/sessions/{id}/expected` | owner, admin | Expected emails |
| `PUT /api/sessions/{id}/expected` | owner, admin | Replace the list; body `{emails: [...]}`; returns `{saved, invalid}` |
| `GET /api/admin/people` | admin | Organisers and admins, with binding status |
| `POST /api/admin/people` | admin | Add; body `{email, role}` |
| `DELETE /api/admin/people/{id}` | admin | Remove; refused for config entries and for the last admin |

When a session is created, `starts_at` and `ends_at` are local wall-clock times such as `2027-01-12T09:00`. The server converts them to UTC using `time_zone` and Python's `zoneinfo`, so daylight saving is handled. Responses return UTC plus `time_zone`.

**Error codes**

| Code | HTTP | When |
|---|---|---|
| `not_signed_in` | 401 | No signed-in browser session |
| `forbidden` | 403 | Signed in, but not allowed |
| `bad_origin` | 403 | A state-changing request without our `Origin` header |
| `not_found` | 404 | No such session, record or person |
| `no_scan` | 404 | `/api/check-in` without a pending scan |
| `no_active_qr` | 404 | The session has no valid code |
| `already_marked` | 409 | Duplicate check-in or manual entry; includes `recorded_at` |
| `last_admin`, `config_admin`, `duplicate_person` | 409 | Admin screen refusals |
| `expired`, `scan_timed_out` | 410 | The code was not valid at scan time, the session was deleted, or the 10-minute window passed |
| `location_required`, `location_imprecise`, `location_unavailable` | 422 | Location missing or too imprecise |
| `out_of_range` | 403 | More than 200 m from the organiser's position |
| `personal_account`, `sign_in_failed` | (redirect) | Shown on the sign-in screen through `?error=` |
| `invalid`, `expired` | (redirect) | From `/s/{token}`, shown on the check-in screen through `?error=` |

### 3.9 CSV export
- UTF-8 with a byte-order mark, so that Excel shows names correctly. Comma-separated, with CRLF line ends and a header row.
- File name: `attendance-<yyyy-mm-dd>-<title-slug>.csv`, using the session date in its own time zone.
- Columns:
  - Name, Email, Organisation
  - Status: Present, Removed or Missing
  - Recorded at, as `2027-01-12 09:04` in the session's time zone
  - Time zone, for example `Europe/London`
  - How recorded: Scan or Added manually
  - Added by
  - Location check: Passed, or Not checked (manual entries, or no check on the code)
  - On expected list: Yes or No, blank when there is no list
  - Removed by, Removed at
- Rows: present people in order of recorded time, then removed entries, then missing people.
- Cells starting with `=`, `+`, `-`, `@`, a tab or a carriage return get a leading apostrophe. Names come from other organisations' directories, so this blocks formula injection in spreadsheets.

### 3.10 Security and privacy

**Rules on the server:** code validity, the scan window, duplicates, location thresholds, lifetime limits and every role check. The browser only displays results.

**Session cookie**
- Named `qa_session`, with `HttpOnly`, `SameSite=Lax` and `Secure` (whenever `APP_BASE_URL` is HTTPS), and `Path=/`.
- The value is 256 bits from `secrets`, stored only as a SHA-256 hash.
- A new value is issued at sign-in. The cookie lasts 7 days once signed in, and 30 minutes before sign-in.

**Request checks**
- CSRF: as well as `SameSite=Lax`, every non-GET request to `/api/*` and `/auth/logout` must carry an `Origin` header equal to `APP_BASE_URL`. Exception for HTTPS tunnels that rewrite our own Origin to the local address (Microsoft dev tunnels do): the request is also accepted when `X-Forwarded-Host` is the `APP_BASE_URL` host and `Origin` is `http://` plus the `Host` header. Other sites' Origins are not rewritten, so they are still refused.
- Redirects: `next` must be a relative path that starts with a single `/`. Anything else becomes `/`.

**Headers:**
- `Content-Security-Policy: default-src 'self'; img-src 'self' data:; frame-ancestors 'none'`
- `X-Content-Type-Options: nosniff`
- `Referrer-Policy: no-referrer`
- `Permissions-Policy: geolocation=(self), camera=()`

**No secrets or tracking in code or logs**
- Secrets live only in `.env`, and `.env.example` lists their names.
- Logs never contain tokens, cookie values or coordinates.

**No rate limiting in the MVP.** Codes cannot be guessed, and sign-in is Microsoft's responsibility.

**Personal data held**

| Data | Where | Kept until |
|---|---|---|
| Attendee name, email, organisation, recorded time, how recorded, location result | `attendance` | The session is deleted |
| Organiser and admin email, name, organisation, account IDs | `people` | Removed from the role |
| Signed-in identity | `browser_sessions` | Sign-out or expiry (7 days); expired rows are deleted at each sign-in |
| Organiser's position when generating a location-checked code | `qr_codes` | The session is deleted |
| Expected emails | `expected_attendees` | The list is replaced or the session is deleted |
| Organisation names and verified domains (not personal) | `tenants` | Refreshed every 24 hours |

Not stored: attendee coordinates and Microsoft tokens.

### 3.11 Configuration

`.env.example`:
```
APP_BASE_URL=http://localhost:5173   # public origin; QR links and the sign-in redirect use it
ENTRA_CLIENT_ID=
ENTRA_CLIENT_SECRET=
ADMIN_EMAILS=                        # comma-separated work emails of the first admins
DATABASE_PATH=data/attendance.db
```

These values are fixed in code (`backend/app/rules.py`):

| Setting | Value |
|---|---|
| QR lifetime | default 10 min, maximum 1,440 min |
| Long-code warning | over 60 min |
| Scan window | 10 min |
| Location radius | 200 m |
| Maximum location accuracy | 100 m |
| Signed-in session | 7 days |
| Anonymous session | 30 min |
| Tenant cache | 24 h |
| Expected list size | 2,000 |

**Running it**
- **Locally:** run `uvicorn app.main:app --reload` in `backend/` and `npm run dev` in `frontend/`. Vite listens on 5173 and proxies `/api`, `/auth` and `/s` to port 8000.
- **Phone testing:** expose port 5173 through an HTTPS tunnel. Set `APP_BASE_URL` to the tunnel's address and add its `/auth/callback` to the Entra registration.
- **Pilot:** run `npm run build`, and FastAPI serves `frontend/dist`.

### 3.12 Project layout and proposed dependencies

```
backend/
  app/
    main.py          app set-up, routers, security headers, serves the React build
    config.py        reads .env
    rules.py         fixed values (section 3.11)
    db.py            sqlite3 connections, runs schema.sql
    schema.sql
    auth.py          MSAL flow, browser sessions, current user, role checks
    identity.py      organisation lookup, verified email, role binding
    checkin.py       scan and check-in rules
    location.py      distance and accuracy rules
    qr.py            tokens and SVG
    csv_export.py
    routes/          auth, scan, sessions, qr, attendance, expected, me, admin
  tests/
  requirements.txt
  requirements-dev.txt
frontend/
  src/
    main.tsx  App.tsx  api.ts  format.ts (dates and times)
    styles/tokens.css  styles/base.css
    pages/  components/
  public/fonts/      Instrument Sans, Instrument Serif, JetBrains Mono (woff2, OFL)
.env.example
```

**Proposed dependencies (need approval)**

| Package | Side | Why |
|---|---|---|
| fastapi | backend | Agreed framework |
| uvicorn | backend | Runs the app |
| msal | backend | Microsoft sign-in: auth code flow, PKCE, state and nonce checks |
| httpx | backend | Graph call; FastAPI's test client also needs it |
| segno | backend | QR code SVG; pure Python, no dependencies of its own |
| tzdata | backend | Time zone data for `zoneinfo`; Windows has none built in |
| pytest | backend (dev) | Tests |
| react, react-dom | frontend | Agreed framework |
| react-router-dom | frontend | Pages and routes |
| vite, @vitejs/plugin-react, typescript, @types/react, @types/react-dom | frontend (dev) | Build and type checks |

Not used: an ORM (the standard library's `sqlite3` is enough), a CSS framework, a date library (the browser's `Intl` API is enough), a browser QR library or an icon library (icons are a few inline SVGs). Local tools found: Python 3.13 and Node 24.

## 4. User interface

### 4.1 Screens

| Route | Who | Screen | Main action |
|---|---|---|---|
| `/` (signed out) | anyone | Sign in | Sign in with Microsoft |
| `/` (signed in) | any | Sends organisers and admins to `/sessions` and everyone else to `/my-attendance` | |
| `/check-in` | attendee | Check-in result, or the location step | Share location and mark attendance (location-checked sessions only) |
| `/my-attendance` | attendee | History (S); without HIS-1, a "signed in as" note | |
| `/sessions` | organiser, admin | Dashboard: Taking attendance now, Upcoming and Past (SES-2); admins can switch between Mine and All | New session |
| `/sessions/new`, `/sessions/:id/edit` | organiser, admin | Session form | Save session |
| `/sessions/:id` | owner, admin | Session and attendance list | Show QR code |
| `/sessions/:id/qr` | owner, admin | Lifetime choice, then the code | Generate QR code |
| `/sessions/:id/add` | owner, admin | Add attendee | Add attendee |
| `/sessions/:id/expected` | owner, admin | Expected list (S) | Save list |
| `/admin/people` | admin | Organisers and admins | Add person |

There is a top bar with "QR Attendance" on the left and a menu on the right. The menu holds Sessions (organisers), People (admins), My attendance and Sign out. At 768 px and wider the menu items sit in the top bar; below that they open from a "Menu" button. Deleting a session or removing an entry or a person opens a confirmation dialog.

Every screen has one layout below 768 px (phones) and one at 768 px and wider (desktop). docs/mockups/mockup-a-session-desk.html shows the dashboard, the QR screen, the check-in result and the session page at both 1280 px and 390 px. Where this section and the mockup differ, this section wins.

### 4.2 Key layouts

Dashboard (`/sessions`), desktop:
```
+------------------------------------------------------------------+
| QR Attendance         Sessions  People  My attendance  Sign out  |
|                                                                  |
|   Sessions                       [(check) My sessions | All]     |
|                                                                  |
|   Taking attendance now                                          |
|   +----------------------------------------------------------+   |
|   | [QR code live] [Location check on]        37 of 120      |   |   count in JetBrains Mono, 72 px
|   | Quarterly safety briefing                 attended       |   |
|   | Tue 12 Jan 2027, 09:00-10:30 GMT          [=====-------] |   |   bar plus the words above it
|   | Expected list of 120 people               Valid until    |   |
|   |                                           09:30 GMT,     |   |
|   | Show QR code   Open session               17:12 left     |   |   secondary buttons
|   +----------------------------------------------------------+   |
|                                                                  |
|   Upcoming                                                       |
|   +----------------------------------------------------------+   |
|   | [Wed   ] New starter induction     Expected list of 18 > |   |   date chip on --page
|   | [13 Jan] 14:00-15:30 GMT                                 |   |
|   | [Thu   ] Fire warden training     [Location check on]  > |   |
|   | [14 Jan] 10:00-12:00 GMT                                 |   |
|   +----------------------------------------------------------+   |
|   Past                                                           |
|   +----------------------------------------------------------+   |
|   | [Thu   ] Year-end town hall              142 attended  > |   |
|   | [17 Dec] 2026, 15:00-16:00 GMT                           |   |
|   +----------------------------------------------------------+   |
|                                                                  |
|   [+ New session]                                                |   primary, end of the page
+------------------------------------------------------------------+
```

Dashboard, phone: the same groups in one column. The switch fills the width under the heading. The live card stacks the count under the title, and its buttons shorten to "Show QR" and "Open". Each row puts its note (expected list, location check or count) under the time. "New session" fills the width.
```
+------------------------------------+
| QR Attendance                 Menu |
| Sessions                           |
| [(check) My sessions | All]        |
| Taking attendance now              |
| +--------------------------------+ |
| | [QR code live] [Location on]   | |
| | Quarterly safety briefing      | |
| | Tue 12 Jan 2027, 09:00-10:30   | |
| | 37 of 120  attended            | |
| | [=====---------]               | |
| | Valid until 09:30 GMT, 17:12   | |
| | [Show QR]        [Open]        | |
| +--------------------------------+ |
| Upcoming                           |
| | [13 Jan] New starter induction>| |
| |          14:00-15:30 GMT       | |
| |          Expected list of 18   | |
| ...                                |
| [+ New session]                    |
+------------------------------------+
```

Check-in result, phone:
```
+------------------------------------+
| QR Attendance                 Menu |
|                                    |
| +--------------------------------+ |
| | (check) Attendance recorded    | |   Sea Green tint, icon and words
| |                                | |
| | Quarterly safety briefing      | |
| | Tue 12 Jan 2027                | |
| | 09:00-10:30 GMT                | |
| |                                | |
| | Recorded at 09:04 GMT          | |   time in JetBrains Mono
| | Sam Lee, Contoso Ltd           | |
| +--------------------------------+ |
|                                    |
| My attendance                      |
+------------------------------------+
```

Location step, phone:
```
+------------------------------------+
| +--------------------------------+ |
| | Quarterly safety briefing      | |
| | Tue 12 Jan 2027, 09:00 GMT     | |
| |                                | |
| | This session checks that you   | |
| | are in the room. Your browser  | |
| | will ask for your location. It | |
| | is checked once and not stored.| |
| +--------------------------------+ |
| +--------------------------------+ |
| | Share location and mark        | |   primary: Sea Green, Midnight text
| | attendance                     | |
| +--------------------------------+ |
+------------------------------------+
```

QR screen, laptop or projector:
```
+------------------------------------------------------------------+
| < Quarterly safety briefing                          Full screen |
|                                                                  |
|   +------------------------+    Scan to mark attendance          |
|   |                        |                                     |
|   |   QR code, black on    |    Valid until 09:40 GMT            |
|   |   white, quiet zone    |    09:12 left                       |
|   |                        |                                     |
|   |                        |    37 of 120 attended               |
|   +------------------------+    Location check on                |
|                                                                  |
|   New QR code      Stop QR code                                  |
+------------------------------------------------------------------+
```

QR screen, phone: the heading comes first, then the code across the full width, then the facts in a card, then "New QR code" and "Stop QR code" side by side. "Full screen" is offered only at 768 px and wider, because it is for projection.

Session and attendance, phone:
```
+------------------------------------+
| < Sessions                    Menu |
| Quarterly safety briefing          |
| Tue 12 Jan 2027, 09:00-10:30 GMT   |
| Location check: on                 |
| +--------------------------------+ |
| |          Show QR code          | |   primary
| +--------------------------------+ |
| 37 of 120 attended                 |
| +--------------------------------+ |
| | Sam Lee              09:04 GMT | |
| | sam.lee@contoso.com            | |
| | Contoso Ltd                    | |
| | [Scanned] [Location passed]    | |   tags: tint, icon and label
| |                                | |
| | Ana Ruiz             09:06 GMT | |
| | ana.ruiz@fabrikam.com          | |
| | [Added manually] [Not on list] | |
| +--------------------------------+ |
| Missing (83)                     > |
| Removed (1)                      > |
|                                    |
| Add attendee   Expected list       |
| Download CSV   Edit   Delete       |
+------------------------------------+
```

On screens 768 px and wider:
- "Show QR code" moves to the right of the session heading.
- Under the heading, tags show "QR code live until 09:30 GMT" while a code is valid, and "Location check on" when the check is on.
- The attendance list becomes a table with columns "Name and organisation", "Email", "Recorded" and "Details" (the tags). The organisation sits under the name in muted ink. Alternate rows have a `--page` fill instead of divider lines.
- The actions at the end sit in one row.

On phones the actions form a two-column grid, with "Delete session" as a text button below it.

### 4.3 Visual design (.claude/skills/brand/SKILL.md applied)

**Colour tokens** (CSS custom properties in `tokens.css`; dark mode follows `prefers-color-scheme`)

| Token | Light | Dark | Use |
|---|---|---|---|
| `--page` | #F0F4F5 | #04232E | Page background |
| `--card` | #FFFFFF | #000000 | Cards and dialogs |
| `--ink` | #073B4C Midnight | #CDD8DB Sea Mist | Body text (10.9:1 and 11.2:1 on page) |
| `--ink-muted` | #456B78 | #93A9B0 | Secondary text (at least 5.2:1 and 6.6:1) |
| `--primary` / `--on-primary` | #06D6A0 / #073B4C | same | Primary buttons (6.4:1) |
| `--secondary` | #FFC145 | same | Marigold fills, with Midnight text (7.5:1) |
| `--tertiary` | #F78C6B | same | Coral fills, with Midnight text (5.1:1) |
| `--info` | #118AB2 | same | Focus ring and info icons; white text only when large and bold |
| `--alert` / `--on-alert` | #EF476F / #FFFFFF | same | Delete buttons in confirmation dialogs; large bold text only |
| `--text-green` | #047F5F | #38DEB3 | Small Sea Green text |
| `--text-marigold` | #986500 | #FFD278 | Small Marigold text |
| `--text-coral` | #CD390B | #F9A388 | Small Coral text |
| `--text-info` | #0F789B | #25B9EA | Links and info text |
| `--text-alert` | #DB1343 | #F26D8C | Error text |
| `--tint-green` | #D2F8EE | #012F23 | Tag and banner backgrounds |
| `--tint-marigold` | #FFF4DE | #382A0F | (body ink on any tint is at least 9.5:1) |
| `--tint-coral` | #FEEAE4 | #361F18 | |
| `--tint-info` | #D4EAF1 | #041E27 | |
| `--tint-alert` | #FCDEE5 | #351018 | |

Every text shade reaches at least 4.5:1 on both the page and card colours of its mode. The light shades follow the brand's rule of darker small text on light backgrounds and lighter on dark, and extend it to all five colours.

**Typography** (fonts served by the app, `font-display: swap`)

| Style | Font | Size and line height, phone → desktop | Weight |
|---|---|---|---|
| QR screen heading | Instrument Sans | 32/40 → 48/56 | 600 |
| Page heading | Instrument Sans | 28/34 → 32/40 | 600 |
| Section heading | Instrument Sans | 20/28 | 600 |
| Body | Instrument Sans | 16/24 | 400 |
| Small (nothing smaller) | Instrument Sans | 14/20 | 400 |
| Button | Instrument Sans | 19/24 | 700 |
| Times, counts, countdown | JetBrains Mono, tabular figures | as surrounding text | 500 |
| Sign-in screen line | Instrument Serif | 22/30 | 400 |

All buttons use 19 px bold labels. That size counts as "large text", so white on Raspberry or Cerulean meets the 3:1 large-text minimum wherever it is used. The one serif line, on the sign-in screen, is descriptive rather than a slogan: "Mark attendance by scanning the session's QR code."

**Components**
- **Cards:** rounded 16 px corners, no outline and no shadow. They stand out from the page by surface colour alone. Padding is 20 px on phones and 24 px on desktop.
- **Buttons:**
  - at least 48 px tall, with 12 px corners
  - primary: Sea Green with Midnight text
  - secondary: the opposite surface colour with ink text
  - destructive: a Raspberry fill with white text, used only inside confirmation dialogs; elsewhere, "Delete" is a text button in `--text-alert`
  - links use `--text-info` and are underlined
  - a button may start with a small icon. On phones, buttons that sit two to a row drop their icons so labels stay on one line.
- **Switch:** "My sessions" and "All sessions" (admins only) sit in a white pill. The chosen option has an ink fill and a check icon, so it is not shown by colour alone.
- **Session tags:** the same pill as the status tags.
  - QR code live (Sea Green, QR icon)
  - Location check on (Cerulean, pin)
- **Progress bar:** 12 px, Sea Green on `--page`, with rounded ends. It always sits next to the same figure in words, for example "37 of 120 attended". It appears only when there is an expected list.
- **Session rows:** a date chip with the weekday and date in JetBrains Mono, on `--page`, 72 px square on desktop and 56 px on phones. Then the title, the time, a short note and a chevron. The whole row is one link.
- **Focus:** a 3 px Cerulean outline with a 2 px offset (3.6:1 on the light page and 4.1:1 on the dark page).
- **Status tags:** pills with a tint background, ink text, a small icon and a word. The word is always there. Shown together, they follow the brand order:
  - Scanned (Sea Green, check icon)
  - Added manually (Marigold, pencil)
  - Not on list (Coral, outline diamond)
  - Location passed (Cerulean, pin)
  - Missing (Raspberry, cross)
  - Removed (muted ink on `--page`, return arrow)
- **Messages:** a tinted card with an icon, a short heading and one or two sentences. There is no coloured side stripe or top line (brand "Avoid").
- **Lists:** items inside a card are separated by space, not divider lines.
- **Form fields:** the label sits above the field, which is 48 px tall. An error appears below the field with a cross icon and text in `--text-alert`, never as a colour change alone.
- **QR code:** at least 280 px on phones, and it fills the height in full screen. It always sits on a white square with a 4-module quiet zone.

**Layout**
- Mobile first: single column with 16 px page padding. Width is capped at 560 px for attendee screens and forms, and at 960 px for organiser lists. On desktop, attendee screens show the same card centred.
- One layout change, at 768 px: the top bar menu, the live card and session rows, the QR screen, the attendance table and the action rows all switch there.
- One primary button per screen, placed at the end of the main content. The exception is the session page, where "Show QR code" sits under the heading (section 4.2). Other actions are secondary buttons or links. On phones the primary button fills the width.
- Touch targets are at least 44 × 44 px.
- There are no animations. The countdown changes its text once a second, and nothing else moves.

**Dates and times**
- Formatted with `Intl.DateTimeFormat` in `en-GB` using the 24-hour clock, always in the session's time zone with its short name, for example "Tue 12 Jan 2027, 09:00–10:30 GMT".
- Where a zone has no abbreviation, browsers show an offset, for example "GMT+5:30", which is acceptable.

### 4.4 Messages

The wording follows the brand's tone: plain, short, and without exclamation marks.

| Code or place | Heading | Text |
|---|---|---|
| Recorded | Attendance recorded | *Session title and time.* Recorded at 09:04 GMT. |
| `already_marked` | Already recorded | Your attendance for this session was recorded at 09:02 GMT. |
| `expired` | This QR code has expired | Ask the organiser to show a new one. |
| `invalid` | This link does not work | Scan the QR code again. |
| `scan_timed_out` | Your scan has timed out | Scan the QR code again. |
| `no_scan` | Nothing to check in | Scan the session's QR code to mark attendance. |
| `location_required` | Location needed | This session checks that you are in the room. Allow location access for this site, then try again. |
| `location_imprecise` | Location not precise enough | Turn on precise location for your browser, then try again. |
| `out_of_range` | Too far from the session | Attendance can only be marked within 200 m of the organiser. |
| `personal_account` | Use your work account | Personal Microsoft accounts cannot be used. Sign in with the account you use for work. |
| `sign_in_failed` | Sign-in did not finish | Try again. If your organisation must approve new apps, ask your IT team to approve QR Attendance. |
| Organiser `location_unavailable` / `location_imprecise` | Cannot use your location | Generate the code on a phone with location turned on, or turn off the location check for this session. |
| QR-6 warning | (none) | Codes that last over an hour are easier to pass on to people who are not here. Consider turning on the location check. |
| Expired code on the QR screen | This QR code has expired | Generate a new one to keep taking attendance. |
| Delete session | Delete this session? | This deletes the session and its 37 attendance records. You cannot undo this. |

## 5. Testing

**Backend tests (pytest).** MSAL and Graph are replaced by fakes, and signed-in users are created directly as `browser_sessions` rows. AGENTS.md requires these tests to pass before work is reported as done. The first group proves the success criterion "the server never accepts an expired, duplicate or out-of-range scan".

- **Check-in rules:**
  - a code expired at scan time; a code cancelled at scan time
  - a code valid at scan time but expired before check-in: accepted within 10 minutes and refused after
  - a second check-in by the same account; two simultaneous check-ins produce one record
  - a scan whose verified email matches a manual entry
  - re-marking after removal
  - location: missing, too imprecise, at 199 m and 201 m, and ignored when the code does not need it
  - a deleted session
- **QR codes:**
  - lifetime limits (0, 1, 1,440 and 1,441 minutes)
  - a new code cancels the old one
  - stopping a code
  - generation with location: missing, too imprecise, or accepted
- **Roles and access:**
  - each endpoint for an attendee, a non-owner organiser, the owner and an admin
  - a removed organiser loses access at once
  - binding with and without a verified email; an entry already bound to another account
  - config admins synced; last-admin and config-admin removal refused
  - a personal account refused
  - `Origin` check; `next` redirect check
- **Sessions:**
  - title length, end after start, unknown time zone
  - the session list gives the active code's expiry only while the code is valid, and counts only present entries
  - a daylight-saving date converted correctly
  - delete removes everything in the session
- **Attendance and CSV:**
  - manual add and duplicate refusal; removal kept with who and when
  - CSV columns, byte-order mark, apostrophe prefix for formula characters, times in the session's zone, removed and missing rows
- **Expected list:** extraction from pasted text and CSV text, duplicates, invalid entries, the 2,000 limit, missing and not-on-list results.

**Before the pilot**
- **Timing:** at least five phones, on both iOS and Android, each timed from scan to confirmation while signed out of Microsoft. Each must take under a minute (NFR-1).
- **Load:** a script sends 200 check-ins within 2 minutes to one server process, with no errors and no duplicates (NFR-2).
- **Accessibility:** go through the check-in and QR screens using only the keyboard, and with VoiceOver and TalkBack. Check the colour tokens against section 4.3.

**Frontend:** type checks (`tsc`) plus the manual run-through above. There are no frontend unit tests in the MVP.

## 6. Build order

1. **Foundations.** Backend and frontend skeletons, the schema, the Entra test registration, sign-in and sign-out, `/api/me`, config admins, the HTTPS tunnel for phones.
2. **Core loop.** Create, list, edit and delete sessions. Generate, show and stop QR codes. Scan and check in, without the location check. The attendance list.
   *Ends with:* a real phone check-in through the tunnel.
3. **Admin screen.** Add and remove organisers and admins, binding through a verified email.
4. **Organiser tools.** CSV export, manual add and removal.
5. **Location check.**
6. **Should-haves.** Expected attendee list, attendee history.
7. **Pilot readiness.** Hosting, the privacy notice, publisher verification status, and the timing, load and accessibility checks in section 5.

## 7. Open questions
- Where will the pilot be hosted? This also decides whether SQLite stays (concern 10).
- Which tunnel tool should be used for phone testing?
- Which department runs the pilot, for how long, and what attendance process does it replace?
- When will publisher verification start, and who holds the Partner Center account?
- Who writes the privacy notice, and on what legal basis is attendees' data processed?
- Approve the dependency list (section 3.12).
- Confirm the additions to intent.md listed under Concerns.
