import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError, signInUrl, type CheckInPending, type CheckInResult, type SessionInfo } from "../api";
import { formatDate, formatTime, timeRange } from "../format";
import { getPosition, platform, type LocationFailure } from "../geolocation";
import { Icon } from "../components/Icon";
import { Message } from "../components/Message";
import { locationHelp, messageFor } from "../messages";

type State =
  | { kind: "loading" }
  | { kind: "location"; pending: CheckInPending; busy: boolean; problem?: LocationFailure }
  | { kind: "recorded"; result: CheckInResult }
  | { kind: "already"; recordedAt: string; session: SessionInfo | null }
  | { kind: "refused"; code: string; message?: string; retry: boolean; session?: SessionInfo };

const RETRYABLE = new Set(["location_required", "location_imprecise", "out_of_range", "network"]);

function SessionLines({ session }: { session: SessionInfo }) {
  return (
    <>
      <p className="strong">{session.title}</p>
      <p>{formatDate(session.starts_at, session.time_zone)}<br />
        <span className="mono">{timeRange(session.starts_at, session.ends_at, session.time_zone)}</span></p>
    </>
  );
}

export function CheckIn() {
  const [params] = useSearchParams();
  const linkError = params.get("error");
  const [state, setState] = useState<State>({ kind: "loading" });
  const started = useRef(false);

  const fail = useCallback((e: unknown, session?: SessionInfo) => {
    if (!(e instanceof ApiError)) throw e;
    if (e.status === 401) {
      window.location.assign(signInUrl("/check-in"));
      return;
    }
    if (e.code === "already_marked") {
      setState({ kind: "already", recordedAt: String(e.data.recorded_at ?? ""), session: (e.data.session as SessionInfo) ?? null });
      return;
    }
    setState({ kind: "refused", code: e.code, message: e.message, retry: RETRYABLE.has(e.code), session });
  }, []);

  const submit = useCallback(async (pending: CheckInPending | null) => {
    let body = {};
    if (pending?.location_required) {
      setState({ kind: "location", pending, busy: true });
      try {
        body = await getPosition();
      } catch (failure) {
        // Location is off or blocked: explain how to turn it on, then Try again asks again.
        setState({ kind: "location", pending, busy: false, problem: failure as LocationFailure });
        return;
      }
    }
    try {
      setState({ kind: "recorded", result: await api<CheckInResult>("/api/check-in", { method: "POST", body }) });
    } catch (e) {
      fail(e, pending?.session);
    }
  }, [fail]);

  const start = useCallback(async () => {
    setState({ kind: "loading" });
    try {
      const pending = await api<CheckInPending>("/api/check-in");
      if (pending.location_required) setState({ kind: "location", pending, busy: false });
      else await submit(pending);
    } catch (e) {
      fail(e);
    }
  }, [fail, submit]);

  useEffect(() => {
    if (linkError || started.current) return;
    started.current = true; // React's strict mode runs effects twice in development
    void start();
  }, [linkError, start]);

  let content;
  if (linkError) {
    const m = messageFor(linkError);
    content = <Message tone="bad" heading={m.heading}><p>{m.text}</p></Message>;
  } else if (state.kind === "loading") {
    content = <p role="status">Checking in…</p>;
  } else if (state.kind === "recorded") {
    const { result } = state;
    content = (
      <Message tone="ok" heading="Attendance recorded">
        <SessionLines session={result.session} />
        <p style={{ marginTop: 16 }}>Recorded at <span className="mono">{formatTime(result.recorded_at, result.session.time_zone)}</span></p>
        <p>{result.name}{result.organisation ? `, ${result.organisation}` : ""}</p>
      </Message>
    );
  } else if (state.kind === "already") {
    const tz = state.session?.time_zone ?? "UTC";
    content = (
      <Message tone="info" heading="Already recorded">
        {state.session && <SessionLines session={state.session} />}
        <p>Your attendance for this session was recorded at <span className="mono">{formatTime(state.recordedAt, tz)}</span>.</p>
      </Message>
    );
  } else if (state.kind === "location" && state.problem) {
    const help = locationHelp(state.problem, platform());
    content = (
      <>
        <Message tone="bad" heading={help.heading}>
          <p className="strong">{state.pending.session.title}</p>
          <p>{help.text}</p>
          <ol className="steps">{help.steps.map((step) => <li key={step}>{step}</li>)}</ol>
        </Message>
        <button type="button" className="btn btn-primary btn-fill" disabled={state.busy} onClick={() => submit(state.pending)}>
          <Icon name="retry" />Try again
        </button>
      </>
    );
  } else if (state.kind === "location") {
    const { session } = state.pending;
    content = (
      <>
        <div className="card stack-8">
          <SessionLines session={session} />
          <p style={{ marginTop: 16 }}>This session checks that you are in the room. Your browser will ask for your location. It is checked once and not stored.</p>
        </div>
        <button type="button" className="btn btn-primary btn-fill" disabled={state.busy} onClick={() => submit(state.pending)}>
          <Icon name="check" />Share location and mark attendance
        </button>
      </>
    );
  } else {
    const m = messageFor(state.code, state.message);
    content = (
      <>
        <Message tone="bad" heading={m.heading}>
          {state.session && <p className="strong">{state.session.title}</p>}
          <p>{m.text}</p>
        </Message>
        {state.retry && (
          <button type="button" className="btn btn-primary btn-fill" onClick={() => start()}>
            <Icon name="retry" />Try again
          </button>
        )}
      </>
    );
  }

  return (
    <main className="wrap wrap-narrow stack-16" style={{ paddingTop: 16 }}>
      <h1 className="visually-hidden">Check in</h1>
      {content}
      <p><Link to="/my-attendance">My attendance</Link></p>
    </main>
  );
}
