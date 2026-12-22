"""QR code tokens, validity and images (spec 3.5)."""
import secrets
from datetime import datetime

import segno

from . import clock


def new_token() -> str:
    """128 random bits, 22 URL-safe characters."""
    return secrets.token_urlsafe(16)


def link_for(base_url: str, token: str) -> str:
    return f"{base_url}/s/{token}"


def is_valid_at(code, t: datetime) -> bool:
    """created_at <= t < expires_at, and t is before revoked_at if the code was stopped or replaced."""
    if t < clock.parse(code["created_at"]) or t >= clock.parse(code["expires_at"]):
        return False
    return code["revoked_at"] is None or t < clock.parse(code["revoked_at"])


def svg_data_uri(link: str) -> str:
    """Black modules on white, error correction M, 4-module quiet zone."""
    code = segno.make_qr(link, error="m", boost_error=False)
    return code.svg_data_uri(border=4, dark="#000", light="#fff", omitsize=True)
