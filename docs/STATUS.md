# Status

## Done
- Initial docs
- Intent interview (21 Dec 2026): docs/intent.md rewritten; the earlier open questions are answered there
- docs/spec.md drafted (21 Dec 2026): requirements, design and UI, with concerns at the top
- UI mockups (21 Dec 2026): three designs in docs/mockups/, each at desktop and mobile width with a screenshot. The owner chose mockup A, "Session desk". Spec section 4 and SES-2 were updated to match. Mockups B and C are kept for reference only.
- Colour shades approved (21 Dec 2026): the text shades, tints and the large-text rule for white on Cerulean and Raspberry are in docs/BRAND.md ("Accessible shades")
- docs/plan.md drafted (21 Dec 2026): files, phased order of work, risks, and proof (unit, end-to-end and real-device tests). The owner approved its three additions to the spec: Playwright end-to-end tests, `backend/app/clock.py`, and the test-only fake sign-in server `backend/tests/e2e_app.py`
- AGENT.md renamed to AGENTS.md (21 Dec 2026)

## Next
- Owner confirms the new item in the spec's "Additions to intent.md": live sessions listed first under "Taking attendance now"
- Owner reviews docs/spec.md: the concerns, and the "Additions to intent.md" list
- Approve the dependency list (spec section 3.12), then fill in docs/TECH_STACK.md (add Playwright, already approved)
- Fix stale references: docs/BRAND.md is now .claude/skills/brand/SKILL.md, and spec.md still says AGENT.md
- Dev team: Entra test registration (spec section 3.2); start publisher verification
- Build step 1 of the spec's build order: foundations

## Open questions
- Where will the app be hosted? This also decides whether SQLite stays.
- Which HTTPS tunnel tool should be used to test with phones?
- Which department runs the pilot, for how long, and what attendance process does it replace today?
- When will publisher verification start, and who holds the Partner Center account? Until the app is verified, people from companies that block unverified apps cannot sign in.
- Who writes the privacy notice, and on what legal basis is attendees' data processed?
