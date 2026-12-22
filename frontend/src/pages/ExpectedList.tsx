import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError, type SessionSummary } from "../api";
import { Icon } from "../components/Icon";
import { Message } from "../components/Message";
import { messageFor } from "../messages";

type Result = { saved: number; invalid: string[] };

export function ExpectedList() {
  const { id } = useParams();
  const [session, setSession] = useState<SessionSummary | null>(null);
  const [text, setText] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    Promise.all([
      api<SessionSummary>(`/api/sessions/${id}`),
      api<{ emails: string[] }>(`/api/sessions/${id}/expected`),
    ]).then(([s, list]) => {
      setSession(s);
      setText(list.emails.join("\n"));
    }).catch((e) => e instanceof ApiError && setLoadError(e));
  }, [id]);

  async function chooseFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setText(await file.text());
    setResult(null);
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const saved = await api<Result>(`/api/sessions/${id}/expected`, { method: "PUT", body: { emails: [text] } });
      setResult(saved);
    } catch (err) {
      if (err instanceof ApiError) setError(err.fields.emails ?? err.message);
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
      <Link className="backlink" to={`/sessions/${id}`}><Icon name="left" />{session?.title ?? "Session"}</Link>
      <h1 className="page-title" style={{ margin: "8px 0 8px" }}>Expected list</h1>
      <p className="muted" style={{ marginBottom: 24 }}>
        Paste the emails of the people you expect, with any separators, or choose a CSV file. Saving replaces the whole list.
        People not on the list can still attend and are marked "Not on list".
      </p>
      {/* Disabled until the saved list loads, so the load cannot overwrite what is typed. */}
      <form className="card stack-24" onSubmit={save} aria-busy={!session}>
        {result && (
          <Message tone={result.invalid.length ? "warn" : "ok"}
            heading={result.saved === 0 ? "The list is empty" : `${result.saved} ${result.saved === 1 ? "email" : "emails"} found and saved`}>
            {result.invalid.length > 0 && (
              <p>{result.invalid.length} {result.invalid.length === 1 ? "entry" : "entries"} could not be read: {result.invalid.join(", ")}</p>
            )}
          </Message>
        )}
        {error && <Message tone="bad" heading="Not saved"><p>{error}</p></Message>}
        <div className="field">
          <label htmlFor="emails">Emails</label>
          <textarea id="emails" value={text} onChange={(e) => { setText(e.target.value); setResult(null); }}
            spellCheck={false} autoComplete="off" disabled={!session} />
        </div>
        <div className="field">
          <label htmlFor="csv-file">Or choose a CSV file</label>
          <input id="csv-file" type="file" accept=".csv,text/csv,text/plain" onChange={chooseFile} disabled={!session} />
        </div>
        <button type="submit" className="btn btn-primary btn-fill" disabled={busy || !session}>Save list</button>
      </form>
      {result && <p style={{ marginTop: 16 }}><Link to={`/sessions/${id}`}>Back to the session</Link></p>}
    </main>
  );
}
