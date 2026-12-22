"""API errors as {"error": code, "message": text} (spec section 3.8)."""
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, **extra):
        self.status = status
        self.code = code
        self.message = message
        self.extra = extra


def not_signed_in() -> ApiError:
    return ApiError(401, "not_signed_in", "Sign in to continue.")


def forbidden() -> ApiError:
    return ApiError(403, "forbidden", "You are not allowed to do this.")


def not_found() -> ApiError:
    return ApiError(404, "not_found", "Not found.")


def invalid(fields: dict[str, str]) -> ApiError:
    return ApiError(422, "invalid_input", "Check the highlighted fields.", fields=fields)


async def api_error_handler(_: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse({"error": exc.code, "message": exc.message, **exc.extra}, status_code=exc.status)


async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    fields: dict[str, str] = {}
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
        fields[".".join(loc) or "body"] = err.get("msg", "Invalid value")
    return JSONResponse(
        {"error": "invalid_input", "message": "Check the highlighted fields.", "fields": fields},
        status_code=422,
    )
