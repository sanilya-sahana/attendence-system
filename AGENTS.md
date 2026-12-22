# AGENTS.md

QR attendance app for company employees. Backend: Python FastAPI. Frontend: React.

## Read when needed
- docs/intent.md: what to build (read before any feature work)
- docs/TECH_STACK.md: before adding code or dependencies
- docs/mockups/mockup-a-session-desk.html (and .png): the chosen UI design, desktop and mobile; spec.md section 4 wins where they differ
- docs/STATUS.md: at the start of a session

## Rules
- Build only what intent.md describes. If it is silent or unclear, ask.
- Keep it simple: smallest change that works, no speculative features.
- Ask before adding a dependency.
- The server enforces QR expiry and duplicate checks; never trust the client.
- Never commit secrets. Keep them in .env and list the names in .env.example.
- Add tests for backend logic and run them before reporting work as done.
- Before reporting work as done, run `npm test` in frontend/ and make sure it passes. It runs the backend unit and API tests (pytest), the type check and the end-to-end tests (Playwright), and fails if any of them fails.
- Update docs/STATUS.md after each completed task.