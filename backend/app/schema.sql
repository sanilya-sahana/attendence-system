-- QR Attendance schema (spec section 3.7). Times are UTC ISO 8601 text.

CREATE TABLE IF NOT EXISTS tenants (
  tenant_id        TEXT PRIMARY KEY,
  display_name     TEXT,
  verified_domains TEXT NOT NULL,          -- JSON array of lower-case domains
  fetched_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS people (        -- organisers and admins
  id           INTEGER PRIMARY KEY,
  email        TEXT NOT NULL,              -- lower-case
  role         TEXT NOT NULL CHECK (role IN ('organiser', 'admin')),
  source       TEXT NOT NULL CHECK (source IN ('config', 'app')),
  added_by     TEXT,                       -- "Name <email>"; NULL for config
  added_at     TEXT NOT NULL,
  tenant_id    TEXT,                       -- set on first matching sign-in
  object_id    TEXT,
  name         TEXT,
  organisation TEXT,
  bound_at     TEXT,
  UNIQUE (email, role)
);
CREATE INDEX IF NOT EXISTS people_account ON people (tenant_id, object_id);

CREATE TABLE IF NOT EXISTS sessions (
  id              INTEGER PRIMARY KEY,
  title           TEXT NOT NULL,
  starts_at       TEXT NOT NULL,           -- UTC
  ends_at         TEXT NOT NULL,           -- UTC
  time_zone       TEXT NOT NULL,           -- IANA name, e.g. Europe/London
  location_check  INTEGER NOT NULL DEFAULT 0,
  owner_tenant_id TEXT NOT NULL,
  owner_object_id TEXT NOT NULL,
  owner_name      TEXT NOT NULL,
  owner_email     TEXT,
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_owner ON sessions (owner_tenant_id, owner_object_id);

CREATE TABLE IF NOT EXISTS qr_codes (
  id                INTEGER PRIMARY KEY,
  session_id        INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  token             TEXT NOT NULL UNIQUE,
  created_at        TEXT NOT NULL,
  expires_at        TEXT NOT NULL,
  revoked_at        TEXT,
  location_required INTEGER NOT NULL,
  latitude          REAL,                  -- organiser's position, only if required
  longitude         REAL,
  accuracy_m        REAL
);
CREATE INDEX IF NOT EXISTS qr_codes_session ON qr_codes (session_id);

CREATE TABLE IF NOT EXISTS browser_sessions (
  id_hash            TEXT PRIMARY KEY,     -- SHA-256 of the cookie value
  tenant_id          TEXT,                 -- NULL until signed in
  object_id          TEXT,
  name               TEXT,
  email              TEXT,                 -- for display
  match_email        TEXT,                 -- verified email, or NULL
  organisation       TEXT,
  auth_flow          TEXT,                 -- MSAL flow state while signing in (JSON)
  next_path          TEXT,
  pending_qr_id      INTEGER,              -- no foreign key: a deleted session must answer "expired"
  pending_scanned_at TEXT,
  created_at         TEXT NOT NULL,
  expires_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS attendance (
  id               INTEGER PRIMARY KEY,
  session_id       INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  source           TEXT NOT NULL CHECK (source IN ('scan', 'manual')),
  tenant_id        TEXT,                   -- NULL for manual entries
  object_id        TEXT,
  name             TEXT NOT NULL,
  email            TEXT,                   -- as shown
  match_email      TEXT,                   -- verified email (scan) or entered email (manual)
  organisation     TEXT,
  recorded_at      TEXT NOT NULL,
  qr_id            INTEGER REFERENCES qr_codes(id) ON DELETE SET NULL,
  location_checked INTEGER NOT NULL DEFAULT 0, -- 1 = passed the location check
  added_by         TEXT,                   -- manual entries: "Name <email>"
  removed_at       TEXT,
  removed_by       TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS attendance_one_per_account
  ON attendance (session_id, tenant_id, object_id)
  WHERE removed_at IS NULL AND object_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS attendance_one_per_email
  ON attendance (session_id, match_email)
  WHERE removed_at IS NULL AND match_email IS NOT NULL;

CREATE TABLE IF NOT EXISTS expected_attendees (
  session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  email      TEXT NOT NULL,                -- lower-case
  PRIMARY KEY (session_id, email)
);
