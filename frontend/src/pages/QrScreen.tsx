import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError, type QrCode, type SessionSummary } from "../api";
import { countdown, formatTime } from "../format";
import { getPosition } from "../geolocation";
import { Icon } from "../components/Icon";
import { Message, Note } from "../components/Message";
import { Tag } from "../components/Tag";
import { MESSAGES, messageFor } from "../messages";
import { useNow, usePoll } from "../usePoll";

const PRESETS = [5, 10, 30, 60, 240, 1440];
const presetLabel = (m: number) => (m < 60 ? `${m} min` : `${m / 60} h`);

type View = "loading" | "choose" | "code" | "expired";

export function QrScreen() {
  const { id } = useParams();
  const [session, setSession] = useState<SessionSummary | null>(null);
  const [code, setCode] = useState<QrCode | null>(null);
  const [view, setView] = useState<View>("loading");
  const [minutes, setMinutes] = useState<number | "custom">(10);
  const [custom, setCustom] = useState("90");
  const [error, setError] = useState<ApiError | null>(null);
  const [genError, setGenError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const screen = useRef<HTMLDivElement>(null);

  const refresh = useCallback(async (initial = false) => {
    try {
      setCode(await api<QrCode>(`/api/sessions/${id}/qr`));
      setView("code");
    } catch (e) {
      if (e instanceof ApiError && e.code === "no_active_qr") {
        setCode(null);
        setView((v) => (initial || v === "choose" ? "choose" : "expired"));
      } else if (e instanceof ApiError) {
        setError(e);
      }
    }
  }, [id]);

  useEffect(() => {
    api<SessionSummary>(`/api/sessions/${id}`).then(setSession).catch((e) => e instanceof ApiError && setError(e));
    void refresh(true);
  }, [id, refresh]);

  usePoll(() => void refresh(), 5_000, view === "code");
  const now = useNow(view === "code");
  const left = code ? new Date(code.expires_at).getTime() - now : 0;
  useEffect(() => {
    if (view === "code" && code && left <= 0) setView("expired");
  }, [view, code, left]);

  const chosenMinutes = minutes === "custom" ? Number(custom) : minutes;
  const customValid = Number.isInteger(chosenMinutes) && chosenMinutes >= 1 && chosenMinutes <= 1440;

  async function generate() {
    if (!session || !customValid) return;
    setBusy(true);
    setGenError(null);
    try {
      let position = {};
      if (session.location_check) {
        try {
          position = await getPosition();
        } catch {
          setGenError("organiser_location");
          return;
        }
      }
      setCode(await api<QrCode>(`/api/sessions/${id}/qr`, { method: "POST", body: { minutes: chosenMinutes, ...position } }));
      setView("code");
    } catch (e) {
      if (e instanceof ApiError) {
        setGenError(e.code === "location_unavailable" || e.code === "location_imprecise" ? "organiser_location" : e.message);
      }
    } finally {
      setBusy(false);
    }
  }

  async function stop() {
    await api(`/api/sessions/${id}/qr`, { method: "DELETE" }).catch(() => undefined);
    setCode(null);
    setView("choose");
  }

  function fullScreen() {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void screen.current?.requestFullscreen();
  }

  if (error) {
    const m = messageFor(error.code, error.message);
    return <main className="wrap wrap-narrow"><Message tone="bad" heading={m.heading}><p>{m.text}</p></Message></main>;
  }
  if (!session || view === "loading") return <main className="wrap"><p role="status">Loading…</p></main>;

  const back = <Link className="backlink" to={`/sessions/${id}`}><Icon name="left" />{session.title}</Link>;

  if (view === "choose" || view === "expired") {
    const genMessage = genError ? (MESSAGES[genError] ?? { heading: "Not generated", text: genError }) : null;
    return (
      <main className="wrap wrap-narrow stack-16">
        {back}
        {view === "expired" && (
          <Message tone="warn" heading={MESSAGES.qr_expired.heading}><p>{MESSAGES.qr_expired.text}</p></Message>
        )}
        <h1 className="page-title">{view === "expired" ? "Generate a new QR code" : "Generate QR code"}</h1>
        <form className="card stack-24" onSubmit={(e) => { e.preventDefault(); void generate(); }}>
          <fieldset className="field">
            <legend>How long should the code work?</legend>
            <div className="chips" style={{ marginTop: 8 }}>
              {PRESETS.map((m) => (
                <label key={m}>
                  <input type="radio" name="lifetime" checked={minutes === m} onChange={() => setMinutes(m)} />
                  {presetLabel(m)}
                </label>
              ))}
              <label>
                <input type="radio" name="lifetime" checked={minutes === "custom"} onChange={() => setMinutes("custom")} />
                Custom
              </label>
            </div>
          </fieldset>
          {minutes === "custom" && (
            <div className="field">
              <label htmlFor="custom-minutes">Minutes (1 to 1,440)</label>
              <input id="custom-minutes" type="number" inputMode="numeric" min={1} max={1440} value={custom}
                onChange={(e) => setCustom(e.target.value)} aria-invalid={!customValid}
                aria-describedby={customValid ? undefined : "custom-error"} />
              {!customValid && <p className="field-error" id="custom-error"><Icon name="cross" />Enter a whole number of minutes from 1 to 1,440.</p>}
            </div>
          )}
          {!session.location_check && customValid && chosenMinutes > 60 && <Note tone="warn">{MESSAGES.long_code.text}</Note>}
          {session.location_check && (
            <Note tone="info">This session has the location check on. Your location is captured when you generate the code, so do it in the room, on a phone.</Note>
          )}
          {genMessage && (
            <Message tone="bad" heading={genMessage.heading || "Not generated"}><p>{genMessage.text}</p></Message>
          )}
          <button type="submit" className="btn btn-primary btn-fill" disabled={busy || !customValid}>
            <Icon name="qr" />{busy ? "Generating…" : "Generate QR code"}
          </button>
        </form>
      </main>
    );
  }

  const c = code!;
  const tz = session.time_zone;
  const attended = c.expected_count ? `${c.expected_present_count} of ${c.expected_count}` : `${c.present_count}`;
  return (
    <div className="qr-screen" ref={screen}>
      <div className="qr-top">
        {back}
        <button type="button" className="btn btn-on-page desk-only" onClick={fullScreen}><Icon name="expand" />Full screen</button>
      </div>
      <main className="qr-body">
        <h1 className="qr-title">Scan to mark attendance</h1>
        <div className="qr"><img src={c.svg} alt={`QR code for ${session.title}`} /></div>
        <div className="facts" aria-live="polite">
          <div>
            <div className="fact-label">Valid until</div>
            <div className="fact-value">{formatTime(c.expires_at, tz)}</div>
            <div><span className="mono" aria-hidden="true">{countdown(left)}</span><span aria-hidden="true"> left</span></div>
          </div>
          <div>
            <div className="fact-label">Attended</div>
            <div className="fact-value" data-testid="attended">{attended}</div>
          </div>
          {c.location_required && <div><Tag kind="location_on" /></div>}
        </div>
      </main>
      <div className="qr-foot">
        <button type="button" className="btn btn-on-page" onClick={() => setView("choose")}><Icon name="qr" />New QR code</button>
        <button type="button" className="btn btn-on-page" onClick={stop}><Icon name="stop" />Stop QR code</button>
      </div>
    </div>
  );
}
