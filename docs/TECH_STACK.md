# Tech stack

Approved by the owner on 21 December 2026 (spec section 3.12, plus Playwright from docs/plan.md). Ask before adding anything else (AGENTS.md).

## Backend (`backend/`)
- Python 3.13, FastAPI, run with uvicorn.
- SQLite through the standard library's `sqlite3`. No ORM. The schema is `app/schema.sql`, run at startup.
- Packages:

| Package | Why |
|---|---|
| fastapi | Web framework |
| uvicorn | Runs the app |
| msal | Microsoft sign-in: auth code flow, PKCE, state and nonce checks |
| httpx | Microsoft Graph call; FastAPI's test client also needs it |
| segno | QR code SVG |
| tzdata | Time zone data for `zoneinfo` (Windows has none built in) |
| pytest (dev) | Tests |

## Frontend (`frontend/`)
- React with TypeScript, built with Vite.
- Packages: react, react-dom, react-router-dom. Dev: vite, @vitejs/plugin-react, typescript, @types/react, @types/react-dom, @playwright/test.
- Not used: a CSS framework, a date library (the browser's `Intl` API), a QR library in the browser, an icon library (inline SVGs).
- Fonts (Instrument Sans, Instrument Serif, JetBrains Mono) are served from `frontend/public/fonts`, under the SIL Open Font Licence.

## Container
- `Dockerfile`: builds the frontend on `node:24-alpine`, then runs uvicorn on `python:3.13-slim` as a non-root
  user, serving the API and `frontend/dist` on port 8000. The SQLite database is on a volume at `/app/data`.
- `compose.yaml` runs it with settings from `.env`. `.dockerignore` keeps `.env`, tests, `node_modules` and
  local data out of the build.

## Conventions
- Times are stored in UTC as ISO 8601 text and always shown with a time zone.
- The server enforces every rule. The browser only displays results.
- Secrets live in `.env`; `.env.example` lists the names.
- Fixed values live in `backend/app/rules.py`. Code that needs the time calls `app.clock.now()`.
- Backend tests: `pytest` in `backend/`. End-to-end tests: `npx playwright test` in `frontend/`. Types: `npx tsc --noEmit`.
