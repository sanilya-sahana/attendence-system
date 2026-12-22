import { useEffect, useState, type FormEvent } from "react";
import { Navigate, useSearchParams } from "react-router-dom";
import { api, ApiError, microsoftSignInUrl } from "../api";
import { describedBy, Field } from "../components/Field";
import { Message } from "../components/Message";
import { useMe } from "../me";
import { messageFor } from "../messages";

/** /sign-in?next=…: where /auth/login sends people when guest sign-in is on. */
export function SignInRoute() {
  const { me, loading } = useMe();
  const [params] = useSearchParams();
  if (loading) return null;
  if (me) return <Navigate to={params.get("next") ?? "/"} replace />;
  return <SignIn />;
}

export function SignIn() {
  const [params] = useSearchParams();
  const next = params.get("next") ?? "/";
  const error = params.get("error");
  const message = error ? messageFor(error) : null;
  const [guestOn, setGuestOn] = useState(false);

  useEffect(() => {
    api<{ guest: boolean }>("/auth/options").then((o) => setGuestOn(o.guest)).catch(() => setGuestOn(false));
  }, []);

  return (
    <main className="wrap wrap-narrow signin stack-24">
      <h1 className="page-title">Sign in</h1>
      <p className="signin-line">Mark attendance by scanning the session's QR code.</p>
      {message && <Message tone="bad" heading={message.heading}><p>{message.text}</p></Message>}
      <a className="btn btn-primary btn-fill" href={microsoftSignInUrl(next)}>Sign in with Microsoft</a>
      <p className="muted small">Use your work or school account.</p>
      {guestOn && <GuestForm next={next} />}
    </main>
  );
}

function GuestForm({ next }: { next: string }) {
  const [form, setForm] = useState({ name: "", email: "" });
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const local: Record<string, string | undefined> = {};
    if (!form.name.trim()) local.name = "Enter your full name.";
    if (!form.email.trim()) local.email = "Enter an email address, like name@example.com.";
    setErrors(local);
    if (Object.keys(local).length) return;
    setBusy(true);
    try {
      const result = await api<{ next: string }>("/auth/guest", { method: "POST", body: { ...form, next } });
      window.location.assign(result.next);
    } catch (err) {
      if (err instanceof ApiError) setErrors({ ...err.fields, form: Object.keys(err.fields).length ? undefined : err.message });
      setBusy(false);
    }
  }

  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [key]: e.target.value }));
  return (
    <form className="card stack-24" onSubmit={submit} noValidate aria-labelledby="guest-heading">
      <div>
        <h2 id="guest-heading" className="section-title" style={{ margin: "0 0 4px" }}>Continue as guest</h2>
        <p className="muted small">For testing. Your name and email are not checked.</p>
      </div>
      {errors.form && <Message tone="bad" heading="Not signed in"><p>{errors.form}</p></Message>}
      <Field id="guest-name" label="Full name" error={errors.name}>
        <input id="guest-name" value={form.name} onChange={set("name")} autoComplete="name" maxLength={100}
          aria-invalid={!!errors.name} aria-describedby={describedBy("guest-name", errors.name)} />
      </Field>
      <Field id="guest-email" label="Email" error={errors.email}>
        <input id="guest-email" type="email" value={form.email} onChange={set("email")} autoComplete="email"
          aria-invalid={!!errors.email} aria-describedby={describedBy("guest-email", errors.email)} />
      </Field>
      <button type="submit" className="btn btn-on-card btn-fill" disabled={busy}>Continue as guest</button>
    </form>
  );
}
