"""Settings from the environment, with values from a .env file filling any gaps."""
import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


def read_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE lines. A '#' after whitespace starts a comment."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        for marker in (" #", "\t#"):
            if marker in value:
                value = value.split(marker, 1)[0]
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


@dataclass(frozen=True)
class Settings:
    app_base_url: str
    entra_client_id: str = ""
    entra_client_secret: str = ""
    admin_emails: tuple[str, ...] = ()
    database_path: str = "data/attendance.db"
    guest_sign_in: bool = False  # temporary: name and email, not verified
    frontend_dist: Path = field(default=REPO_DIR / "frontend" / "dist")

    @property
    def secure_cookies(self) -> bool:
        return self.app_base_url.startswith("https://")

    @property
    def redirect_uri(self) -> str:
        return f"{self.app_base_url}/auth/callback"


def parse_admin_emails(value: str) -> tuple[str, ...]:
    emails = [e.strip().lower() for e in value.replace(";", ",").split(",")]
    return tuple(sorted({e for e in emails if e}))


def load_settings() -> Settings:
    file_values = read_env_file(REPO_DIR / ".env")
    file_values.update(read_env_file(BACKEND_DIR / ".env"))

    def get(name: str, default: str = "") -> str:
        return os.environ.get(name, file_values.get(name, default))

    database_path = get("DATABASE_PATH", "data/attendance.db")
    if not Path(database_path).is_absolute():
        database_path = str(REPO_DIR / database_path)
    return Settings(
        app_base_url=get("APP_BASE_URL", "http://localhost:5173").rstrip("/"),
        entra_client_id=get("ENTRA_CLIENT_ID"),
        entra_client_secret=get("ENTRA_CLIENT_SECRET"),
        admin_emails=parse_admin_emails(get("ADMIN_EMAILS")),
        database_path=database_path,
        guest_sign_in=get("GUEST_SIGN_IN").strip().lower() in ("1", "true", "yes"),
    )
