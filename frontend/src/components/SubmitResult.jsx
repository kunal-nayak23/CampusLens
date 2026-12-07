import StatusBanner from "./StatusBanner.jsx";

/** Honest success message: the data is stored, the AI step is not built yet. */
export default function SubmitResult({ result, what, onAnother }) {
  return (
    <div className="stack">
      <StatusBanner kind="success" title={`Saved as submission #${result.id}`}>
        Your {what} was validated and stored. It is now listed under recent submissions with the status
        “Saved - awaiting AI”. Gemini analysis for this module has not been built yet, so no answer is generated.
      </StatusBanner>
      <div>
        <button type="button" className="btn btn-secondary" onClick={onAnother}>Add another</button>
      </div>
    </div>
  );
}
