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

const MODULE = MODULES.visual_qa;
const MAX_CHARS = 2000;
const EXAMPLES = [
  "Where do I submit a scholarship form, and is this office open?",
  "What component looks like it is missing from this circuit board?",
  "Can you explain this diagram in simple words?",
];

export default function VisualQA() {
  const [files, setFiles] = useState([]);
  const [question, setQuestion] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const { status, error, result, submitting, submit, fail, reset } = useSubmit();

  async function onSubmit(e) {
    e.preventDefault();
    if (!files.length) return fail("Please add a photo first.");
    if (!question.trim()) return fail("Please type a question about the photo.");
    const saved = await submit({ module: MODULE.key, files: files.map((f) => f.file), note: question.trim() });
    if (saved) {
      setFiles([]);
      setQuestion("");
      setRefreshKey((k) => k + 1);
    }
  }

  return (
    <div className="page">
      <PageHeader module={MODULE} />

      <div className="grid-2">
        <section className="card" aria-labelledby="qa-form-title">
          <h2 id="qa-form-title">Ask about a photo</h2>
          {status === "success" ? (
            <SubmitResult result={result} what="photo and question" onAnother={reset} />
          ) : (
            <form onSubmit={onSubmit} className="stack" noValidate>
              <div className="field">
                <span className="label" id="photo-label">1. Photo</span>
                <ImageUploader files={files} onChange={(f) => { setFiles(f); if (status === "error") reset(); }} disabled={submitting} />
              </div>

              <div className="field">
                <label className="label" htmlFor="question">2. Your question</label>
                <textarea
                  id="question"
                  rows={4}
                  maxLength={MAX_CHARS}
                  value={question}
                  disabled={submitting}
                  placeholder="e.g. Where do I submit a scholarship form?"
                  onChange={(e) => setQuestion(e.target.value)}
                />
                <div className="field-foot">
                  <div className="chips" aria-label="Example questions">
                    {EXAMPLES.map((ex) => (
                      <button key={ex} type="button" className="chip-btn" disabled={submitting} onClick={() => setQuestion(ex)}>
                        {ex.length > 38 ? `${ex.slice(0, 36)}…` : ex}
                      </button>
                    ))}
                  </div>
                  <span className="muted small">{question.length}/{MAX_CHARS}</span>
                </div>
              </div>

              {status === "error" && <StatusBanner kind="error" title="Could not save" onDismiss={reset}>{error}</StatusBanner>}

              <div>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  {submitting ? <><Spinner label="Saving" /> Saving…</> : <><Icon name="send" size={18} /> Save photo &amp; question</>}
                </button>
              </div>
            </form>
          )}
        </section>

        <aside className="stack">
          <section className="card card-soft">
            <h2>What happens next</h2>
            <p className="muted">
              Right now this page validates your photo, stores it with your question and keeps a history.
              In upcoming phases, Gemini will read the photo and a campus knowledge base (RAG over PDFs)
              will ground the answer with sources.
            </p>
          </section>
          <section className="card" aria-labelledby="qa-recent">
            <h2 id="qa-recent">Recent questions</h2>
            <RecentSubmissions module={MODULE.key} refreshKey={refreshKey} />
          </section>
        </aside>
      </div>
    </div>
  );
}
