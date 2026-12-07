import { useState } from "react";
import { MODULES } from "../modules.js";
import PageHeader from "../components/PageHeader.jsx";
import ImageUploader from "../components/ImageUploader.jsx";
import StatusBanner from "../components/StatusBanner.jsx";
import SubmitResult from "../components/SubmitResult.jsx";
import RecentSubmissions from "../components/RecentSubmissions.jsx";
import Spinner from "../components/Spinner.jsx";
import Icon from "../components/Icons.jsx";
import { useSubmit } from "../hooks/useSubmit.js";

const MODULE = MODULES.dot_connector;
const ROLES = [
  { value: "before", label: "Before" },
  { value: "after", label: "After" },
  { value: "view", label: "Another view" },
  { value: "schematic", label: "Schematic / diagram" },
  { value: "other", label: "Other" },
];
const SESSION_TYPES = [
  { value: "maintenance", label: "Maintenance: before vs after" },
  { value: "hardware", label: "Hardware prototype vs schematic" },
  { value: "general", label: "General comparison" },
];

export default function DotConnector() {
  const [files, setFiles] = useState([]);
  const [sessionType, setSessionType] = useState("maintenance");
  const [note, setNote] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const { status, error, result, submitting, submit, fail, reset } = useSubmit();

  async function onSubmit(e) {
    e.preventDefault();
    if (files.length < 2) return fail("Add at least two related images to compare.");
    const saved = await submit({
      module: MODULE.key,
      files: files.map((f) => f.file),
      labels: files.map((f) => f.label),
      note: note.trim(),
      options: { session_type: sessionType },
    });
    if (saved) {
      setFiles([]);
      setNote("");
      setRefreshKey((k) => k + 1);
    }
  }

  return (
    <div className="page">
      <PageHeader module={MODULE} />

      <div className="grid-2">
        <section className="card" aria-labelledby="dc-form-title">
          <h2 id="dc-form-title">Build an image set</h2>
          {status === "success" ? (
            <SubmitResult result={result} what="image set" onAnother={reset} />
          ) : (
            <form onSubmit={onSubmit} className="stack" noValidate>
              <div className="field">
                <label className="label" htmlFor="session-type">1. Type of comparison</label>
                <select id="session-type" value={sessionType} disabled={submitting} onChange={(e) => setSessionType(e.target.value)}>
                  {SESSION_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                </select>
              </div>

              <div className="field">
                <span className="label">2. Images (at least two) and their roles</span>
                <ImageUploader
                  multiple
                  files={files}
                  labelOptions={ROLES}
                  disabled={submitting}
                  onChange={(f) => { setFiles(f); if (status === "error") reset(); }}
                />
              </div>

              <div className="field">
                <label className="label" htmlFor="dc-note">3. What should be compared? <span className="muted">(optional)</span></label>
                <textarea id="dc-note" rows={3} maxLength={2000} value={note} disabled={submitting}
                  placeholder="e.g. Check whether the broken window and the projector were fixed."
                  onChange={(e) => setNote(e.target.value)} />
              </div>

              {status === "error" && <StatusBanner kind="error" title="Could not save" onDismiss={reset}>{error}</StatusBanner>}

              <div>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  {submitting ? <><Spinner label="Saving" /> Saving…</> : <><Icon name="layers" size={18} /> Save image set</>}
                </button>
              </div>
            </form>
          )}
        </section>

        <aside className="stack">
          <section className="card card-soft">
            <h2>What happens next</h2>
            <p className="muted">
              Image sets, their roles and your comparison type are stored now. The multi-turn Gemini
              workflow (per-image analysis, comparison, anomalies, conclusion) is a later phase and is not active yet.
            </p>
          </section>
          <section className="card" aria-labelledby="dc-recent">
            <h2 id="dc-recent">Recent image sets</h2>
            <RecentSubmissions module={MODULE.key} refreshKey={refreshKey} />
          </section>
        </aside>
      </div>
    </div>
  );
}
