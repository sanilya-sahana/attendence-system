"""The one source of the current time. Tests replace it with set_now()."""
from datetime import datetime, timezone
from typing import Callable


def _system_now() -> datetime:
    return datetime.now(timezone.utc)


_now: Callable[[], datetime] = _system_now


def now() -> datetime:
    return _now()


def set_now(fn: Callable[[], datetime] | None) -> None:
    """Replace the clock (tests only). None restores the system clock."""
    global _now
    _now = fn or _system_now


def iso(dt: datetime) -> str:
    """UTC text that sorts and compares correctly, e.g. 2027-01-12T09:04:00.000000Z."""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def now_iso() -> str:
    return iso(now())
