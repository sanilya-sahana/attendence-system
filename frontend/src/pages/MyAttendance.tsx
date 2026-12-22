import { useEffect, useState } from "react";
import { api, type HistoryEntry } from "../api";
import { chip, formatTime, timeRange } from "../format";
import { useMe } from "../me";

export function MyAttendance() {
  const { me } = useMe();
  const [history, setHistory] = useState<HistoryEntry[] | null>(null);

  useEffect(() => {
    api<{ attended: HistoryEntry[] }>("/api/me/attendance").then((r) => setHistory(r.attended)).catch(() => setHistory([]));
  }, []);

  if (!me) return null;
  return (
    <main className="wrap wrap-narrow">
      <h1 className="page-title">My attendance</h1>
      <p style={{ marginTop: 8 }}>Signed in as <span className="strong">{me.name}</span>{me.organisation ? `, ${me.organisation}` : ""}.</p>
      {me.email && <p className="muted">{me.email}</p>}

      <h2 className="section-title">Sessions you attended</h2>
      {history && history.length === 0 && (
        <p className="muted">None yet. To mark attendance, scan the session's QR code with your phone's camera.</p>
      )}
      {history && history.length > 0 && (
        <ul className="card rows" aria-label="Sessions you attended">
          {history.map((h, i) => {
            const c = chip(h.session.starts_at, h.session.time_zone);
            return (
              <li className="row history" key={`${h.session.id}-${i}`}>
                <span className="chip" aria-hidden="true"><span>{c.weekday}</span><b>{c.day}</b></span>
                <span className="row-main">
                  <h3 style={{ font: "600 17px/24px var(--sans)" }}>{h.session.title}</h3>
                  <span className="muted">{c.weekday} {c.day} {c.year}, <span className="mono">{timeRange(h.session.starts_at, h.session.ends_at, h.session.time_zone)}</span></span>
                </span>
                <span className="row-side small">Recorded at&nbsp;<span className="mono">{formatTime(h.recorded_at, h.session.time_zone)}</span></span>
              </li>
            );
          })}
        </ul>
      )}
    </main>
  );
}
