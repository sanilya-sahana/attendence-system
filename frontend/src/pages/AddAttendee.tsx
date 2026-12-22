import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError, type SessionSummary } from "../api";
import { formatTime } from "../format";
import { describedBy, Field } from "../components/Field";
import { Icon } from "../components/Icon";
import { Message } from "../components/Message";
import { messageFor } from "../messages";

export function AddAttendee() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [session, setSession] = useState<SessionSummary | null>(null);
  const [form, setForm] = useState({ name: "", email: "", organisation: "" });
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<SessionSummary>(`/api/sessions/${id}`).then(setSession).catch((e) => e instanceof ApiError && setLoadError(e));
  }, [id]);

  async function save(e: FormEvent) {
    e.preventDefault();
    const local: Record<string, string | undefined> = {};
    if (!form.name.trim()) local.name = "Enter the person's name.";
    if (!form.email.trim()) local.email = "Enter a work email address.";
    setErrors(local);
    if (Object.keys(local).length) return;
    setBusy(true);
    try {
      await api(`/api/sessions/${id}/attendance`, { method: "POST", body: { ...form, organisation: form.organisation || null } });
      navigate(`/sessions/${id}`);
    } catch (err) {
      if (!(err instanceof ApiError)) return;
      if (err.code === "already_marked") {
        const when = err.data.recorded_at && session ? ` at ${formatTime(String(err.data.recorded_at), session.time_zone)}` : "";
        setErrors({ email: `This person is already recorded${when}.` });
      } else {
        setErrors({ ...err.fields, form: Object.keys(err.fields).length ? undefined : err.message });
      }
    } finally {
      setBusy(false);
    }
  }

  if (loadError) {
    const m = messageFor(loadError.code, loadError.message);
    return <main className="wrap wrap-narrow"><Message tone="bad" heading={m.heading}><p>{m.text}</p></Message></main>;
  }
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [key]: e.target.value }));

  return (
    <main className="wrap wrap-narrow">
      <Link className="backlink" to={`/sessions/${id}`}><Icon name="left" />{session?.title ?? "Session"}</Link>
      <h1 className="page-title" style={{ margin: "8px 0 8px" }}>Add attendee</h1>
      <p className="muted" style={{ marginBottom: 24 }}>For someone who could not scan. The entry is marked as added manually, with your name and the time.</p>
      <form className="card stack-24" onSubmit={save} noValidate>
        {errors.form && <Message tone="bad" heading="Not added"><p>{errors.form}</p></Message>}
        <Field id="att-name" label="Name" error={errors.name}>
          <input id="att-name" value={form.name} onChange={set("name")} autoComplete="off" maxLength={200}
            aria-invalid={!!errors.name} aria-describedby={describedBy("att-name", errors.name)} />
        </Field>
        <Field id="att-email" label="Work email" error={errors.email}>
          <input id="att-email" type="email" value={form.email} onChange={set("email")} autoComplete="off"
            aria-invalid={!!errors.email} aria-describedby={describedBy("att-email", errors.email)} />
        </Field>
        <Field id="att-org" label="Organisation (optional)" error={errors.organisation}>
          <input id="att-org" value={form.organisation} onChange={set("organisation")} autoComplete="off" maxLength={200}
            aria-invalid={!!errors.organisation} aria-describedby={describedBy("att-org", errors.organisation)} />
        </Field>
        <button type="submit" className="btn btn-primary btn-fill" disabled={busy}><Icon name="plus" />Add attendee</button>
      </form>
    </main>
  );
}
