"""The attendance CSV file (ATT-2, EXP-3, spec 3.9)."""
import csv
import io
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from . import clock

HEADER = [
    "Name", "Email", "Organisation", "Status", "Recorded at", "Time zone", "How recorded",
    "Added by", "Location check", "On expected list", "Removed by", "Removed at",
]
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value) -> str:
    """Neutralise text a spreadsheet would run as a formula: names come from other organisations."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(FORMULA_START) else text


def local_time(iso: str | None, zone: ZoneInfo) -> str:
    if not iso:
        return ""
    return clock.parse(iso).astimezone(zone).strftime("%Y-%m-%d %H:%M")


def file_name(session) -> str:
    date = clock.parse(session["starts_at"]).astimezone(ZoneInfo(session["time_zone"])).strftime("%Y-%m-%d")
    slug = re.sub(r"[^a-z0-9]+", "-", session["title"].lower()).strip("-")[:50].strip("-") or "session"
    return f"attendance-{date}-{slug}.csv"


def build_csv(session, lists: dict) -> str:
    zone = ZoneInfo(session["time_zone"])
    has_list = lists["counts"]["expected"] is not None

    def on_list(entry) -> str:
        return "" if not has_list else ("Yes" if entry["on_list"] else "No")

    def row_for(entry, status: str) -> list:
        return [
            entry["name"], entry["email"], entry["organisation"], status,
            local_time(entry["recorded_at"], zone), session["time_zone"],
            "Scan" if entry["source"] == "scan" else "Added manually",
            entry["added_by"] or "", "Passed" if entry["location_checked"] else "Not checked",
            on_list(entry), entry["removed_by"] or "", local_time(entry["removed_at"], zone),
        ]

    rows = [HEADER]
    rows += [row_for(e, "Present") for e in lists["present"]]
    rows += [row_for(e, "Removed") for e in lists["removed"]]
    rows += [["", email, "", "Missing", "", session["time_zone"], "", "", "", "Yes", "", ""] for email in lists["missing"]]

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    for row in rows:
        writer.writerow([safe_cell(c) for c in row])
    return "\ufeff" + out.getvalue()
