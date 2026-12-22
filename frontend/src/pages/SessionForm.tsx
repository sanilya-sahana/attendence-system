import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError, type SessionSummary } from "../api";
import { browserTimeZone, localParts, timeZones } from "../format";
import { describedBy, Field } from "../components/Field";
import { Icon } from "../components/Icon";
import { Message } from "../components/Message";
import { messageFor } from "../messages";

type Form = { title: string; date: string; start: string; end: string; time_zone: string; location_check: boolean };

export function SessionForm() {
  const { id } = useParams();
  const editing = Boolean(id);
  const navigate = useNavigate();
  const zones = useMemo(timeZones, []);
  const [form, setForm] = useState<Form>({
    title: "", date: "", start: "", end: "", time_zone: browserTimeZone(), location_check: false,
  });
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!id) return;
    api<SessionSummary>(`/api/sessions/${id}`).then((s) => {
      const start = localParts(s.starts_at, s.time_zone);
      const end = localParts(s.ends_at, s.time_zone);
      setForm({ title: s.title, date: start.date, start: start.time, end: end.time, time_zone: s.time_zone, location_check: s.location_check });
    }).catch((e) => e instanceof ApiError && setLoadError(e));
  }, [id]);

  const set = <K extends keyof Form>(key: K, value: Form[K]) => setForm((f) => ({ ...f, [key]: value }));

  async function save(e: FormEvent) {
    e.preventDefault();
    const local: Record<string, string | undefined> = {};
    if (!form.title.trim()) local.title = "Enter a title.";
    if (!form.date) local.date = "Enter a date.";
    if (!form.start) local.start = "Enter a start time.";
    if (!form.end) local.end = "Enter an end time.";
    setErrors(local);
    if (Object.keys(local).length) return;
    setBusy(true);
    try {
      const body = {
        title: form.title, starts_at: `${form.date}T${form.start}`, ends_at: `${form.date}T${form.end}`,
        time_zone: form.time_zone, location_check: form.location_check,
      };
      const saved = await api<SessionSummary>(editing ? `/api/sessions/${id}` : "/api/sessions",
        { method: editing ? "PATCH" : "POST", body });
      navigate(`/sessions/${saved.id}`);
    } catch (err) {
      if (err instanceof ApiError) {
        const f = err.fields;
        setErrors({ title: f.title, date: f.starts_at, end: f.ends_at, time_zone: f.time_zone,
          form: Object.keys(f).length ? undefined : err.message });
      }
    } finally {
      setBusy(false);
    }
  }

  if (loadError) {
    const m = messageFor(loadError.code, loadError.message);
    return <main className="wrap wrap-narrow"><Message tone="bad" heading={m.heading}><p>{m.text}</p></Message></main>;
  }

  return (
    <main className="wrap wrap-narrow">
      <Link className="backlink" to={editing ? `/sessions/${id}` : "/sessions"}><Icon name="left" />{editing ? "Session" : "Sessions"}</Link>
      <h1 className="page-title" style={{ margin: "8px 0 24px" }}>{editing ? "Edit session" : "New session"}</h1>
      <form className="card stack-24" onSubmit={save} noValidate>
        {errors.form && <Message tone="bad" heading="Not saved"><p>{errors.form}</p></Message>}
        <Field id="title" label="Title" error={errors.title}>
          <input id="title" value={form.title} maxLength={120} onChange={(e) => set("title", e.target.value)}
            aria-invalid={!!errors.title} aria-describedby={describedBy("title", errors.title)} />
        </Field>
        <div className="field-row">
          <Field id="date" label="Date" error={errors.date}>
            <input id="date" type="date" value={form.date} onChange={(e) => set("date", e.target.value)}
              aria-invalid={!!errors.date} aria-describedby={describedBy("date", errors.date)} />
          </Field>
          <Field id="start" label="Start" error={errors.start}>
            <input id="start" type="time" value={form.start} onChange={(e) => set("start", e.target.value)}
              aria-invalid={!!errors.start} aria-describedby={describedBy("start", errors.start)} />
          </Field>
          <Field id="end" label="End" error={errors.end}>
            <input id="end" type="time" value={form.end} onChange={(e) => set("end", e.target.value)}
              aria-invalid={!!errors.end} aria-describedby={describedBy("end", errors.end)} />
          </Field>
        </div>
        <Field id="time_zone" label="Time zone" error={errors.time_zone}>
          <select id="time_zone" value={form.time_zone} onChange={(e) => set("time_zone", e.target.value)}
            aria-invalid={!!errors.time_zone} aria-describedby={describedBy("time_zone", errors.time_zone)}>
            {!zones.includes(form.time_zone) && <option value={form.time_zone}>{form.time_zone}</option>}
            {zones.map((z) => <option key={z} value={z}>{z.replaceAll("_", " ")}</option>)}
          </select>
        </Field>
        <div className="field">
          <label className="check">
            <input type="checkbox" checked={form.location_check} onChange={(e) => set("location_check", e.target.checked)}
              aria-describedby="location-hint" />
            <span><span className="strong">Location check</span><br />
              <span className="field-hint" id="location-hint">Attendees must be within 200 m of where you generate the QR code. Generate the code on a phone with location turned on.</span>
            </span>
          </label>
        </div>
        <button type="submit" className="btn btn-primary btn-fill" disabled={busy}>Save session</button>
      </form>
    </main>
  );
}
