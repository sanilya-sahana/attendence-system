import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, ApiError, type Person } from "../api";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { describedBy, Field } from "../components/Field";
import { Icon } from "../components/Icon";
import { Message } from "../components/Message";
import { useMe } from "../me";

function PersonRow({ p, onRemove }: { p: Person; onRemove: (p: Person) => void }) {
  return (
    <li className="person">
      <div className="stack-4">
        <p className="strong" style={{ overflowWrap: "anywhere" }}>{p.email}</p>
        {p.bound ? (
          <p className="small">{p.name}{p.organisation ? `, ${p.organisation}` : ""}</p>
        ) : (
          <p className="small muted">Waiting for first sign-in</p>
        )}
        {p.source === "config" && <p className="small muted">Set in the server configuration</p>}
      </div>
      {p.source === "app" && (
        <button type="button" className="btn btn-text btn-danger-text" onClick={() => onRemove(p)}
          aria-label={`Remove ${p.email} as ${p.role}`}>Remove</button>
      )}
    </li>
  );
}

export function AdminPeople() {
  const { reload: reloadMe } = useMe();
  const [people, setPeople] = useState<Person[] | null>(null);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<"organiser" | "admin">("organiser");
  const [errors, setErrors] = useState<{ email?: string; form?: string }>({});
  const [notice, setNotice] = useState<string | null>(null);
  const [removing, setRemoving] = useState<Person | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setPeople((await api<{ people: Person[] }>("/api/admin/people")).people);
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function add(e: FormEvent) {
    e.preventDefault();
    setNotice(null);
    if (!email.trim()) { setErrors({ email: "Enter a work email address." }); return; }
    setBusy(true);
    try {
      const added = await api<Person>("/api/admin/people", { method: "POST", body: { email, role } });
      setErrors({});
      setEmail("");
      setNotice(`${added.email} added as ${added.role}.`);
      await load();
    } catch (err) {
      if (err instanceof ApiError) setErrors(err.fields.email ? { email: err.fields.email } : { form: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!removing) return;
    setBusy(true);
    try {
      await api(`/api/admin/people/${removing.id}`, { method: "DELETE" });
      setNotice(`${removing.email} is no longer ${removing.role === "admin" ? "an admin" : "an organiser"}.`);
      setErrors({});
      await load();
      await reloadMe();
    } catch (err) {
      if (err instanceof ApiError) setErrors({ form: err.message });
    } finally {
      setBusy(false);
      setRemoving(null);
    }
  }

  const admins = people?.filter((p) => p.role === "admin") ?? [];
  const organisers = people?.filter((p) => p.role === "organiser") ?? [];

  return (
    <main className="wrap wrap-narrow">
      <h1 className="page-title">People</h1>
      <p className="muted" style={{ marginTop: 8 }}>
        Organisers create sessions and take attendance. Admins also manage people and every session.
        A person gets their role when they first sign in with this email.
      </p>
      {notice && <div style={{ marginTop: 16 }}><Message tone="ok" heading={notice} /></div>}
      {errors.form && <div style={{ marginTop: 16 }}><Message tone="bad" heading="Not changed"><p>{errors.form}</p></Message></div>}

      <h2 className="section-title">Admins</h2>
      <ul className="card people" aria-label="Admins">{admins.map((p) => <PersonRow key={p.id} p={p} onRemove={setRemoving} />)}</ul>
      <h2 className="section-title">Organisers</h2>
      {organisers.length ? (
        <ul className="card people" aria-label="Organisers">{organisers.map((p) => <PersonRow key={p.id} p={p} onRemove={setRemoving} />)}</ul>
      ) : <p className="muted">No organisers yet.</p>}

      <h2 className="section-title">Add a person</h2>
      <form className="card stack-24" onSubmit={add} noValidate>
        <Field id="person-email" label="Work email" error={errors.email}>
          <input id="person-email" type="email" autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)}
            aria-invalid={!!errors.email} aria-describedby={describedBy("person-email", errors.email)} />
        </Field>
        <fieldset className="field">
          <legend>Role</legend>
          <div className="chips" style={{ marginTop: 8 }}>
            <label><input type="radio" name="role" checked={role === "organiser"} onChange={() => setRole("organiser")} />Organiser</label>
            <label><input type="radio" name="role" checked={role === "admin"} onChange={() => setRole("admin")} />Admin</label>
          </div>
        </fieldset>
        <button type="submit" className="btn btn-primary btn-fill" disabled={busy}><Icon name="plus" />Add person</button>
      </form>

      <ConfirmDialog open={!!removing} heading={`Remove ${removing?.role === "admin" ? "admin" : "organiser"}?`}
        confirmLabel="Remove" busy={busy} onConfirm={remove} onCancel={() => setRemoving(null)}>
        <p>{removing?.email} will lose this role on their next action. Their sessions stay, and admins can still manage them.</p>
      </ConfirmDialog>
    </main>
  );
}
