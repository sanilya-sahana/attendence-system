import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError, type Attendance, type AttendanceEntry, type SessionSummary } from "../api";
import { formatRange, formatTime } from "../format";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { Icon } from "../components/Icon";
import { Message } from "../components/Message";
import { Tag } from "../components/Tag";
import { messageFor } from "../messages";
import { usePoll } from "../usePoll";

function EntryTags({ e }: { e: AttendanceEntry }) {
  return (
    <span className="att-tags tags" role="cell">
      {e.source === "scan" ? <Tag kind="scanned" /> : <Tag kind="manual" />}
      {e.on_list === false && <Tag kind="not_on_list" />}
      {e.location_checked && <Tag kind="location" />}
    </span>
  );
}

export function SessionDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [session, setSession] = useState<SessionSummary | null>(null);
  const [attendance, setAttendance] = useState<Attendance | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [removing, setRemoving] = useState<AttendanceEntry | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [s, a] = await Promise.all([
        api<SessionSummary>(`/api/sessions/${id}`),
        api<Attendance>(`/api/sessions/${id}/attendance`),
      ]);
      setSession(s);
      setAttendance(a);
    } catch (e) {
      if (e instanceof ApiError) setError(e);
    }
  }, [id]);

  useEffect(() => { void load(); }, [load]);
  const live = Boolean(session?.active_qr_expires_at);
  usePoll(load, 10_000, live);

  async function deleteSession() {
    setBusy(true);
    try {
      await api(`/api/sessions/${id}`, { method: "DELETE" });
      navigate("/sessions");
    } catch (e) {
      if (e instanceof ApiError) setError(e);
      setBusy(false);
    }
  }

  async function removeEntry() {
    if (!removing) return;
    setBusy(true);
    try {
      await api(`/api/sessions/${id}/attendance/${removing.id}`, { method: "DELETE" });
      await load();
    } catch (e) {
      if (e instanceof ApiError) setError(e);
    } finally {
      setBusy(false);
      setRemoving(null);
    }
  }

  if (error) {
    const m = messageFor(error.code, error.message);
    return (
      <main className="wrap wrap-narrow stack-16">
        <Message tone="bad" heading={m.heading}><p>{m.text}</p></Message>
        <p><Link to="/sessions">Sessions</Link></p>
      </main>
    );
  }
  if (!session || !attendance) return <main className="wrap"><p role="status">Loading…</p></main>;

  const tz = session.time_zone;
  const { counts } = attendance;
  const countText = counts.expected ? `${counts.expected_present} of ${counts.expected} attended` : `${counts.present} attended`;

  return (
    <main className="wrap">
      <Link className="backlink" to="/sessions"><Icon name="left" />Sessions</Link>
      <div className="sess-head">
        <div>
          <h1 className="page-title">{session.title}</h1>
          <p>{formatRange(session.starts_at, session.ends_at, tz)}</p>
          <div className="tags" style={{ marginTop: 12 }}>
            {session.active_qr_expires_at && (
              <Tag kind="live">QR code live until&nbsp;<span className="mono">{formatTime(session.active_qr_expires_at, tz)}</span></Tag>
            )}
            {session.location_check && <Tag kind="location_on" />}
          </div>
        </div>
        <Link className="btn btn-primary btn-fill" to={`/sessions/${id}/qr`}><Icon name="qr" />Show QR code</Link>
      </div>

      <section className="card" aria-labelledby="att-count">
        <div className="att-top">
          <h2 className="att-count" id="att-count">{countText}</h2>
          {counts.not_on_list > 0 && <span className="muted small">and {counts.not_on_list} not on the list</span>}
          <span className="muted small desk-only">In order of recorded time</span>
        </div>
        {counts.expected && (
          <div className="meter" role="img" aria-label={countText} style={{ marginBottom: 16 }}>
            <i style={{ width: `${Math.min(100, (100 * counts.expected_present) / counts.expected)}%` }} />
          </div>
        )}
        {attendance.present.length === 0 ? (
          <p className="muted">No one has been recorded yet.</p>
        ) : (
          <div className="att-list" role="table" aria-label="Attendance">
            <div className="att-row att-headrow" role="row">
              <span role="columnheader">Name and organisation</span><span role="columnheader">Email</span>
              <span role="columnheader">Recorded</span><span role="columnheader">Details</span><span role="columnheader"><span className="visually-hidden">Actions</span></span>
            </div>
            {attendance.present.map((e) => (
              <div className="att-row" role="row" key={e.id}>
                <span className="att-name" role="cell">{e.name}</span>
                <span className="att-email" role="cell">{e.email}</span>
                <span className="att-org" role="cell">{e.organisation}</span>
                <span className="att-time mono" role="cell">{formatTime(e.recorded_at, tz)}</span>
                <EntryTags e={e} />
                <span className="att-act" role="cell">
                  <button type="button" className="btn btn-text btn-danger-text" onClick={() => setRemoving(e)}
                    aria-label={`Remove ${e.name}`}>Remove</button>
                </span>
              </div>
            ))}
          </div>
        )}
      </section>

      {(attendance.missing.length > 0 || attendance.removed.length > 0) && (
        <div className="groups">
          {attendance.missing.length > 0 && (
            <details className="group">
              <summary>
                <span><Tag kind="missing" /><span className="mono">{attendance.missing.length}</span></span>
                <Icon name="right" className="chev-r" />
              </summary>
              <div className="card">
                <ul className="stack-8" aria-label="Missing people">
                  {attendance.missing.map((email) => <li key={email} style={{ overflowWrap: "anywhere" }}>{email}</li>)}
                </ul>
              </div>
            </details>
          )}
          {attendance.removed.length > 0 && <details className="group">
            <summary>
              <span><Tag kind="removed" /><span className="mono">{attendance.removed.length}</span></span>
              <Icon name="right" className="chev-r" />
            </summary>
            <div className="card">
              <ul className="att-list" aria-label="Removed entries">
                {attendance.removed.map((e) => (
                  <li key={e.id} className="stack-4">
                    <p className="strong">{e.name}</p>
                    <p className="small muted">{e.email}{e.organisation ? `, ${e.organisation}` : ""}</p>
                    <p className="small">Recorded <span className="mono">{formatTime(e.recorded_at, tz)}</span>, removed <span className="mono">{formatTime(e.removed_at!, tz)}</span> by {e.removed_by}</p>
                  </li>
                ))}
              </ul>
            </div>
          </details>}
        </div>
      )}

      <div className="actions">
        <Link className="btn btn-on-page" to={`/sessions/${id}/add`}><Icon name="plus" />Add attendee</Link>
        <Link className="btn btn-on-page" to={`/sessions/${id}/expected`}><Icon name="list" />Expected list</Link>
        <a className="btn btn-on-page" href={`/api/sessions/${id}/attendance.csv`} download><Icon name="download" />Download CSV</a>
        <Link className="btn btn-on-page" to={`/sessions/${id}/edit`}><Icon name="pencil" />Edit</Link>
        <button type="button" className="btn btn-text btn-danger-text" onClick={() => setConfirmDelete(true)}>Delete session</button>
      </div>

      <ConfirmDialog open={confirmDelete} heading="Delete this session?" confirmLabel="Delete session" busy={busy}
        onConfirm={deleteSession} onCancel={() => setConfirmDelete(false)}>
        <p>This deletes the session and its {counts.present + counts.removed} attendance records. You cannot undo this.</p>
      </ConfirmDialog>
      <ConfirmDialog open={!!removing} heading="Remove this entry?" confirmLabel="Remove" busy={busy}
        onConfirm={removeEntry} onCancel={() => setRemoving(null)}>
        <p>{removing?.name} will move to Removed and will not be counted. The entry is kept with your name and the time. They can mark attendance again while the code is valid.</p>
      </ConfirmDialog>
    </main>
  );
}
