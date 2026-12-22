# App compared with mockup A

Taken 22 Dec 2026 with Playwright. Each image shows three panels side by side:
**Mockup A** (docs/mockups/mockup-a-session-desk.html), **App before** the fixes, and **App after**.

| Screen | Desktop (1280 px) | Phone (390 px) |
|---|---|---|
| Session list | compare-dash-desktop.png | compare-dash-mobile.png |
| QR screen | compare-qr-desktop.png | compare-qr-mobile.png |
| Check-in result | compare-checkin-desktop.png | compare-checkin-mobile.png |
| Session page | compare-session-desktop.png | compare-session-mobile.png |

How they were made: the test server (backend/tests/e2e_app.py) was seeded with the mockup's sessions and
people, with the server and browser clocks set to Tue 12 Jan 2027 09:12:48 GMT. The fake sign-in knows only
Contoso Ltd, Fabrikam Inc and Tailspin Toys, and only five people checked in to the live session, so names,
organisations and counts differ from the mockup. Compare layout, type and spacing, not the numbers.

What was fixed and what was kept on purpose is listed in docs/STATUS.md (22 Dec 2026).
