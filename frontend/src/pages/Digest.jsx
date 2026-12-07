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

const MODULE = MODULES.digest;
const TYPES = [
  { value: "auto", label: "Auto-detect", help: "Let the model decide" },
  { value: "whiteboard", label: "Whiteboard / handwritten notes", help: "Study notes with formulas" },
  { value: "notice", label: "Notice board", help: "Dates, eligibility, deadlines" },
  { value: "poster", label: "Poster / infographic", help: "Key points and contacts" },
  { value: "lab", label: "Lab result / inspection", help: "Findings and measurements" },
];

export default function Digest() {
  const [files, setFiles] = useState([]);
  const [digestType, setDigestType] = useState("auto");
  const [refreshKey, setRefreshKey] = useState(0);
  const { status, error, result, submitting, submit, fail, reset } = useSubmit();
  const current = TYPES.find((t) => t.value === digestType);

  async function onSubmit(e) {
    e.preventDefault();
    if (!files.length) return fail("Please add an image to summarise.");
    const saved = await submit({
      module: MODULE.key,
      files: files.map((f) => f.file),
      options: { digest_type: digestType },
    });
    if (saved) {
      setFiles([]);
      setRefreshKey((k) => k + 1);
    }
  }

  return (
    <div className="page">
      <PageHeader module={MODULE} />

      <div className="grid-2">
        <section className="card" aria-labelledby="dg-form-title">
          <h2 id="dg-form-title">Create a digest</h2>
          {status === "success" ? (
            <SubmitResult result={result} what="image" onAnother={reset} />
          ) : (
            <form onSubmit={onSubmit} className="stack" noValidate>
              <div className="field">
                <span className="label">1. Image</span>
                <ImageUploader files={files} onChange={(f) => { setFiles(f); if (status === "error") reset(); }} disabled={submitting} />
              </div>

              <div className="field">
                <label className="label" htmlFor="digest-type">2. What is in the image?</label>
                <select id="digest-type" value={digestType} disabled={submitting} onChange={(e) => setDigestType(e.target.value)}>
                  {TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                </select>
                <span className="muted small">{current.help}</span>
              </div>

              {status === "error" && <StatusBanner kind="error" title="Could not save" onDismiss={reset}>{error}</StatusBanner>}

              <div>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  {submitting ? <><Spinner label="Saving" /> Saving…</> : <><Icon name="upload" size={18} /> Save image for digest</>}
                </button>
              </div>
            </form>
          )}
        </section>

        <aside className="stack">
          <section className="card card-soft">
            <h2>What happens next</h2>
            <p className="muted">
              This phase stores validated images and your chosen type. OCR, handwriting recognition and
              structured summaries (dates, deadlines, formulas) are planned for a later phase and are not active yet.
            </p>
          </section>
          <section className="card" aria-labelledby="dg-recent">
            <h2 id="dg-recent">Recent digests</h2>
            <RecentSubmissions module={MODULE.key} refreshKey={refreshKey} />
          </section>
        </aside>
      </div>
    </div>
  );
}
