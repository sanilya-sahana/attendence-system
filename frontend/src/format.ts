// Dates and times, always in the session's time zone with its name (spec 4.3, NFR-5).
const LOCALE = "en-GB";

function parts(iso: string, timeZone: string, options: Intl.DateTimeFormatOptions) {
  const values: Record<string, string> = {};
  for (const p of new Intl.DateTimeFormat(LOCALE, { timeZone, ...options }).formatToParts(new Date(iso))) {
    values[p.type] = p.value;
  }
  return values;
}

export function zoneName(iso: string, timeZone: string): string {
  const name = parts(iso, timeZone, { timeZoneName: "short" }).timeZoneName ?? timeZone;
  // Some browser builds write a zero offset as "GMT+0"; show it as "GMT".
  return /^GMT[+-]0(:00)?$/.test(name) ? "GMT" : name;
}

/** "Tue 12 Jan 2027" */
export function formatDate(iso: string, timeZone: string): string {
  const p = parts(iso, timeZone, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
  return `${p.weekday} ${p.day} ${p.month} ${p.year}`;
}

/** "09:04" */
export function clockTime(iso: string, timeZone: string): string {
  const p = parts(iso, timeZone, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
  return `${p.hour}:${p.minute}`;
}

/** "09:04 GMT" */
export function formatTime(iso: string, timeZone: string): string {
  return `${clockTime(iso, timeZone)} ${zoneName(iso, timeZone)}`;
}

/** "09:00–10:30 GMT" */
export function timeRange(startIso: string, endIso: string, timeZone: string): string {
  return `${clockTime(startIso, timeZone)}–${clockTime(endIso, timeZone)} ${zoneName(startIso, timeZone)}`;
}

/** "Tue 12 Jan 2027, 09:00–10:30 GMT" */
export function formatRange(startIso: string, endIso: string, timeZone: string): string {
  return `${formatDate(startIso, timeZone)}, ${timeRange(startIso, endIso, timeZone)}`;
}

/** Weekday and "12 Jan" for the date chip */
export function chip(iso: string, timeZone: string): { weekday: string; day: string; year: string } {
  const p = parts(iso, timeZone, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
  return { weekday: p.weekday, day: `${p.day} ${p.month}`, year: p.year };
}

/** Wall-clock date and time in a zone, for editing: { date: "2027-01-12", time: "09:00" } */
export function localParts(iso: string, timeZone: string): { date: string; time: string } {
  const p = parts(iso, timeZone, { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
  return { date: `${p.year}-${p.month}-${p.day}`, time: `${p.hour}:${p.minute}` };
}

/** "17:12" or "3:05:09" */
export function countdown(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  const two = (n: number) => String(n).padStart(2, "0");
  return h > 0 ? `${h}:${two(m)}:${two(s)}` : `${two(m)}:${two(s)}`;
}

export function browserTimeZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
}

export function timeZones(): string[] {
  const list = typeof Intl.supportedValuesOf === "function" ? Intl.supportedValuesOf("timeZone") : [];
  return list.includes("UTC") ? list : ["UTC", ...list];
}
