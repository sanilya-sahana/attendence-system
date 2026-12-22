// Calls to the server. All rules live there; this file only moves JSON.

export class ApiError extends Error {
  status: number;
  code: string;
  data: Record<string, unknown>;
  constructor(status: number, code: string, message: string, data: Record<string, unknown>) {
    super(message);
    this.status = status;
    this.code = code;
    this.data = data;
  }
  get fields(): Record<string, string> {
    return (this.data.fields as Record<string, string>) ?? {};
  }
}

export async function api<T = unknown>(path: string, options: { method?: string; body?: unknown } = {}): Promise<T> {
  const init: RequestInit = { method: options.method ?? "GET", credentials: "same-origin", headers: {} };
  if (options.body !== undefined) {
    init.body = JSON.stringify(options.body);
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
  }
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError(0, "network", "The server could not be reached. Check your connection and try again.", {});
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new ApiError(response.status, data.error ?? "unknown", data.message ?? "Something went wrong.", data);
  }
  return data as T;
}

export function signInUrl(next: string = window.location.pathname + window.location.search): string {
  return `/auth/login?next=${encodeURIComponent(next)}`;
}

/** Straight to Microsoft, skipping the choice page shown when guest sign-in is on. */
export function microsoftSignInUrl(next: string): string {
  return `/auth/login?method=microsoft&next=${encodeURIComponent(next)}`;
}

// ---------- Types returned by the server ----------

export type Me = {
  name: string;
  email: string | null;
  organisation: string | null;
  is_organiser: boolean;
  is_admin: boolean;
};

export type SessionInfo = {
  id: number;
  title: string;
  starts_at: string;
  ends_at: string;
  time_zone: string;
};

export type SessionSummary = SessionInfo & {
  location_check: boolean;
  owner_name: string;
  present_count: number;
  expected_count: number | null;
  expected_present_count: number;
  active_qr_expires_at: string | null;
};

export type SessionList = { live: SessionSummary[]; upcoming: SessionSummary[]; past: SessionSummary[] };

export type QrCode = {
  svg: string;
  expires_at: string;
  location_required: boolean;
  present_count: number;
  expected_count: number | null;
  expected_present_count: number;
};

export type AttendanceEntry = {
  id: number;
  name: string;
  email: string | null;
  organisation: string | null;
  recorded_at: string;
  source: "scan" | "manual";
  location_checked: boolean;
  added_by: string | null;
  on_list: boolean | null;
  removed_at: string | null;
  removed_by: string | null;
};

export type Attendance = {
  present: AttendanceEntry[];
  removed: AttendanceEntry[];
  missing: string[];
  counts: { present: number; removed: number; expected: number | null; expected_present: number; missing: number; not_on_list: number };
};

export type CheckInPending = { session: SessionInfo; location_required: boolean };

export type CheckInResult = { recorded_at: string; session: SessionInfo; name: string; organisation: string | null };

export type Person = {
  id: number;
  email: string;
  role: "organiser" | "admin";
  source: "config" | "app";
  added_by: string | null;
  added_at: string;
  bound: boolean;
  name: string | null;
  organisation: string | null;
};

export type HistoryEntry = { session: SessionInfo; recorded_at: string };

export type Position = { latitude: number; longitude: number; accuracy_m: number };
