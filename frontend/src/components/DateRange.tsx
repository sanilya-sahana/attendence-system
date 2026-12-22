import { formatDate, timeRange } from "../format";

/** "Tue 12 Jan 2027, 09:00–10:30 GMT" with the times in JetBrains Mono (spec 4.3). */
export function DateRange({ start, end, timeZone }: { start: string; end: string; timeZone: string }) {
  return <>{formatDate(start, timeZone)}, <span className="mono">{timeRange(start, end, timeZone)}</span></>;
}
