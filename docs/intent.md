# MVP intent

Agreed with the project owner on 21 December 2026. Replaces the first draft.

## Goal
People mark attendance at a session by scanning a temporary QR code with their phone and signing in with a Microsoft work account.

## Users and roles
| Role | Who | Can |
|---|---|---|
| Attendee | Anyone with a Microsoft work account, from any organisation | Scan a QR, sign in, mark attendance once per session, see the sessions they attended |
| Organiser | People named by an admin | Create sessions, generate QR codes, see and manage attendance for their own sessions |
| Admin | First admins set in server config; others added in the app | Add and remove organisers and admins; view, edit and delete any session and its records |

Only the session's creator and admins can see its attendance list.

## Must have

### Sign-in
- Microsoft work or school accounts from any organisation (multi-tenant Entra app).

### Sessions
- An organiser creates a session with a title and a scheduled start and end time, shown with the time zone.
- The scheduled time is used for display, sorting and history. Only the QR code decides when attendance can be marked.

### QR codes
- The organiser generates a QR code for a session on request and picks how long it stays valid: up to 24 hours, default 10 minutes.
- The QR code holds a link. Attendees scan it with their phone's own camera; the app has no built-in scanner.
- The server enforces expiry.

### Optional location check
- The organiser can turn on a location check for a session. When it is off, QR expiry is the only check.
- When it is on, the organiser's device location is captured when they generate the QR code. Attendees must be within about 200 m of it.
- Attendees who are too far away, or who do not share their location, are refused.

### Marking attendance
- Scan, sign in, attendance marked.
- Each person can mark attendance once per session. The server rejects duplicates.
- The attendee sees a clear confirmation, or the reason for a refusal (QR expired, already marked, out of range).

### Attendance view (organiser)
- See who attended a session: name, work email, organisation and time.
- Download the list as a CSV file.
- Manual corrections: add someone who could not scan, or remove a wrong entry.

### Admin screen
- Add and remove organisers and admins.
- Full control over all sessions and their records.

## Should have
These are in the MVP, but they move to a later release if time runs short.
- Expected attendee list: the organiser pastes emails or uploads a CSV file. The attendance view shows who is missing. People not on the list can still attend and are marked "not on list".
- Attendee history: attendees see the sessions they have attended.

## Not supported
- Personal Microsoft accounts and other sign-in methods. Exception, added 21 Dec 2026 at the owner's request: a temporary guest sign-in (full name and email, not verified) behind the `GUEST_SIGN_IN` switch, off by default, for testing until Microsoft sign-in works. Guests get the roles listed for the email they type. It is not for production.
- A scanner inside the app, or a native mobile app
- Presence checks other than QR expiry and the optional location check

## Constraints
- Stack: Python FastAPI backend, React frontend.
- Entra: our dev team registers the multi-tenant app in our company tenant and applies for publisher verification, which needs a Microsoft Partner Network account. Until the app is verified, people from companies that block unverified apps cannot sign in. A pilot inside our own tenant does not depend on verification.
- Hosting: not decided. Build it to run locally first.
- Scale: pilot sessions have 50–200 attendees.
- Data: each attendance record stores name, work email, organisation and time. Records are kept until an organiser or admin deletes the session, which also deletes its records.
- Mobile first. Dates and times are always shown with the time zone (see .claude/skills/brand/SKILL.md).
- Deadline: none fixed.

## Success looks like
- A pilot department (50–200 people) takes attendance with the app for a set period.
- The app replaces that department's current attendance process.
- On a phone, check-in takes under a minute from scan to confirmation, including Microsoft sign-in.
- Automated tests show the server never accepts an expired, duplicate or out-of-range scan.

## Working assumptions
These were not asked in the interview. Build to them unless the owner changes them.
1. A session has one active QR code at a time. Generating a new one cancels the previous one.
2. A QR code that is valid when scanned still counts if it expires while the attendee is signing in.
3. Organisers can edit and delete their own sessions.
4. Manual additions and removals record who made them and when, and are marked as manual in the list and the CSV file.
5. The location check stores only the result (in range or not), not the attendee's coordinates.
6. The once-per-session rule uses the person's Microsoft account ID. Organiser lists and expected attendee lists match people by work email.

## Still open
See docs/STATUS.md.
