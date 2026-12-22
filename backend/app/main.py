"""App set-up: routers, security headers, the Origin check, and the built React app."""
import logging
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

from . import db, errors, identity
from .auth import EntraClient
from .config import Settings, load_settings
from .identity import GraphClient
from .routes import admin, attendance, auth as auth_routes, checkin, expected, me, qr as qr_routes, scan, sessions

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(self), camera=()",
}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def create_app(settings: Settings | None = None, entra=None, graph=None) -> FastAPI:
    settings = settings or load_settings()
    db.init_db(settings.database_path)
    conn = db.connect(settings.database_path)
    try:
        identity.sync_config_admins(conn, settings.admin_emails)
    finally:
        conn.close()

    if settings.guest_sign_in:
        logging.getLogger(__name__).warning(
            "GUEST_SIGN_IN is on: anyone can sign in with any name and email, including an admin's. "
            "Use it for testing only."
        )

    app = FastAPI(title="QR Attendance", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.entra = entra or EntraClient(settings)
    app.state.graph = graph or GraphClient()

    app.add_exception_handler(errors.ApiError, errors.api_error_handler)
    app.add_exception_handler(RequestValidationError, errors.validation_error_handler)

    @app.middleware("http")
    async def origin_check_and_headers(request: Request, call_next):
        path = request.url.path
        needs_origin = request.method not in SAFE_METHODS and (
            path.startswith("/api/") or path in ("/auth/logout", "/auth/guest")
        )
        if needs_origin and not origin_ok(request, settings):
            response = JSONResponse(
                {"error": "bad_origin", "message": "This request came from another site."}, status_code=403
            )
        else:
            response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers[name] = value
        return response

    for router in (auth_routes.router, me.router, sessions.router, qr_routes.router, scan.router,
                   checkin.router, attendance.router, admin.router, expected.router):
        app.include_router(router)

    _serve_frontend(app, Path(settings.frontend_dist))
    return app


def origin_ok(request: Request, settings: Settings) -> bool:
    """The request comes from our own pages (spec 3.10).

    Some HTTPS tunnels, such as Microsoft dev tunnels, rewrite our own Origin to the local address they
    forward to (http://localhost:5173), and keep our address in X-Forwarded-Host. Other sites' Origins
    pass through unchanged, so accepting exactly that rewrite still refuses them.
    """
    origin = request.headers.get("origin")
    if origin == settings.app_base_url:
        return True
    forwarded_host = request.headers.get("x-forwarded-host", "").split(",")[0].strip()
    host = request.headers.get("host", "")
    return bool(origin and host and forwarded_host == urlsplit(settings.app_base_url).netloc
                and origin == f"http://{host}")


def _serve_frontend(app: FastAPI, dist: Path) -> None:
    """Serve frontend/dist, sending index.html for the app's own routes."""

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path.startswith(("api/", "auth/", "s/")) or path in ("api", "auth", "s"):
            raise errors.not_found()
        root = dist.resolve()
        if path:
            file = (root / path).resolve()
            if file.is_file() and root in file.parents:
                return FileResponse(file)
        index = root / "index.html"
        if index.is_file():
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
        return PlainTextResponse("The frontend is not built. Run npm run build in frontend/.", status_code=404)


logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def __getattr__(name: str):
    """`uvicorn app.main:app` creates the app on first use, so importing this module has no side effects."""
    if name == "app":
        globals()["app"] = application = create_app()
        return application
    raise AttributeError(name)
