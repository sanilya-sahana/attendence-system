import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, type SessionList, type SessionSummary } from "../api";
import { chip, countdown, formatTime, timeRange } from "../format";
import { DateRange } from "../components/DateRange";
import { Icon } from "../components/Icon";
import { Message } from "../components/Message";
import { Tag } from "../components/Tag";
import { useMe } from "../me";
import { messageFor } from "../messages";
import { useNow, usePoll } from "../usePoll";

function Attended({ s }: { s: SessionSummary }) {
  if (s.expected_count) {
    return <span><span className="mono">{s.expected_present_count}</span> of <span className="mono">{s.expected_count}</span> attended</span>;
  }
  return <span><span className="mono">{s.present_count}</span> attended</span>;
}

function LiveCard({ s, now, showOwner }: { s: SessionSummary; now: number; showOwner: boolean }) {
  const left = new Date(s.active_qr_expires_at!).getTime() - now;
  const big = s.expected_count ? s.expected_present_count : s.present_count;
  const label = s.expected_count ? `${big} of ${s.expected_count} attended` : `${big} attended`;
  return (
    <article className="card live" aria-label={s.title}>
      <div>
        <div className="tags">
          <Tag kind="live" />
          {s.location_check && <Tag kind="location_on" />}
        </div>
        <h3>{s.title}</h3>
        <p><DateRange start={s.starts_at} end={s.ends_at} timeZone={s.time_zone} /></p>
        {s.expected_count && <p className="muted small" style={{ marginTop: 4 }}>Expected list of {s.expected_count} people</p>}
        {showOwner && <p className="muted small">Organiser: {s.owner_name}</p>}
        <div className="live-actions desk-only">
          <Link className="btn btn-on-card" to={`/sessions/${s.id}/qr`}><Icon name="qr" />Show QR code</Link>
          <Link className="btn btn-on-card" to={`/sessions/${s.id}`}>Open session</Link>
        </div>
      </div>
      <div>
        <div className="count" aria-label={label}>
          <span className="count-big">{big}</span>
          {s.expected_count && <span className="count-of">of {s.expected_count}</span>}
        </div>
        <p className="muted">attended</p>
        {s.expected_count && (
          <div className="meter" role="img" aria-label={label}>
            <i style={{ width: `${Math.min(100, (100 * big) / s.expected_count)}%` }} />
          </div>
        )}
        <p className="expiry">
          <Icon name="clock" />
          <span>Valid until <span className="mono">{formatTime(s.active_qr_expires_at!, s.time_zone)}</span>, <span className="mono">{countdown(left)}</span> left</span>
        </p>
      </div>
      <div className="live-actions mobile-only">
        <Link className="btn btn-on-card" to={`/sessions/${s.id}/qr`}>Show QR</Link>
        <Link className="btn btn-on-card" to={`/sessions/${s.id}`}>Open</Link>
      </div>
    </article>
  );
}

function Row({ s, past, showOwner }: { s: SessionSummary; past: boolean; showOwner: boolean }) {
  const c = chip(s.starts_at, s.time_zone);
  return (
    <Link className="row" to={`/sessions/${s.id}`}>
      <span className="chip" aria-hidden="true"><span>{c.weekday}</span><b>{c.day}</b></span>
      <span className="row-main">
        <h4>{s.title}</h4>
        <span className="muted">
          <span className="visually-hidden">{c.weekday} {c.day} </span>
          {past && `${c.year}, `}<span className="mono">{timeRange(s.starts_at, s.ends_at, s.time_zone)}</span>
          {showOwner && <span className="small">, {s.owner_name}</span>}
        </span>
      </span>
      <span className="row-side">
        {past ? <Attended s={s} /> : (
          <>
            {s.location_check && <Tag kind="location_on" />}
            {s.expected_count && <span className="muted small">Expected list of {s.expected_count}</span>}
            {!s.location_check && !s.expected_count && <span className="muted small">No QR code yet</span>}
          </>
        )}
      </span>
      <Icon name="right" className="chev" />
    </Link>
  );
}

export function Sessions() {
  const { me } = useMe();
  const [scope, setScope] = useState<"mine" | "all">("mine");
  const [data, setData] = useState<SessionList | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const load = useCallback(async () => {
    try {
      setData(await api<SessionList>(`/api/sessions?scope=${scope}`));
      setError(null);
    } catch (e) {
      if (e instanceof ApiError) setError(e);
    }
  }, [scope]);

  useEffect(() => { void load(); }, [load]);
  const live = (data?.live.length ?? 0) > 0;
  usePoll(load, 10_000, live);
  const now = useNow(live);
  // Reload as soon as a live code runs out, so the session moves to its group.
  useEffect(() => {
    if (data?.live.some((s) => new Date(s.active_qr_expires_at!).getTime() <= now)) void load();
  }, [now, data, load]);

  const showOwner = scope === "all";
  const empty = data && !data.live.length && !data.upcoming.length && !data.past.length;
  return (
    <main className="wrap">
      <div className="dash-head">
        <h1 className="page-title">Sessions</h1>
        {me?.is_admin && (
          <div className="segmented" role="group" aria-label="Show sessions">
            {(["mine", "all"] as const).map((value) => (
              <button key={value} type="button" aria-pressed={scope === value} onClick={() => setScope(value)}>
                {scope === value && <Icon name="check" />}{value === "mine" ? "My sessions" : "All sessions"}
              </button>
            ))}
          </div>
        )}
      </div>

      {error && <Message tone="bad" heading={messageFor(error.code, error.message).heading}><p>{error.message}</p></Message>}
      {empty && <p className="muted" style={{ marginTop: 24 }}>No sessions yet. Create one to start taking attendance.</p>}

      {data && data.live.length > 0 && (
        <section aria-labelledby="live-heading">
          <h2 id="live-heading" className="section-title">Taking attendance now</h2>
          {data.live.map((s) => <LiveCard key={s.id} s={s} now={now} showOwner={showOwner} />)}
        </section>
      )}
      {data && data.upcoming.length > 0 && (
        <section aria-labelledby="upcoming-heading">
          <h2 id="upcoming-heading" className="section-title">Upcoming</h2>
          <div className="card rows">{data.upcoming.map((s) => <Row key={s.id} s={s} past={false} showOwner={showOwner} />)}</div>
        </section>
      )}
      {data && data.past.length > 0 && (
        <section aria-labelledby="past-heading">
          <h2 id="past-heading" className="section-title">Past</h2>
          <div className="card rows">{data.past.map((s) => <Row key={s.id} s={s} past showOwner={showOwner} />)}</div>
        </section>
      )}

      <div className="page-end">
        <Link className="btn btn-primary btn-fill" to="/sessions/new"><Icon name="plus" />New session</Link>
      </div>
    </main>
  );
}
