# QR Attendance: one container that serves the API and the built React app on port 8000.
# Settings come from environment variables (see .env.example); .env is never copied into the image.

# ---- 1. Build the frontend (type check + Vite build) ----
FROM node:24-alpine AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/tsconfig.json frontend/vite.config.ts frontend/index.html ./
COPY frontend/public ./public
COPY frontend/src ./src
RUN npm run build

# ---- 2. Runtime: FastAPI serves the API and frontend/dist ----
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
# Only the app: the tests and the test-only server with fake sign-in stay out of the image.
COPY backend/app ./app
COPY --from=frontend /build/frontend/dist /app/frontend/dist

# The app looks for frontend/dist and data/ next to backend/ (/app), so the layout matches the repo.
RUN useradd --uid 10001 --no-create-home --home-dir /app app \
 && mkdir -p /app/data \
 && chown app /app/data
USER app
VOLUME /app/data
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=4)"

# --no-access-log: request lines would carry QR tokens and sign-in codes (spec 3.10: logs never contain tokens).
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
