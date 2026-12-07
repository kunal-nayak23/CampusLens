import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="page">
      <section className="card center-card">
        <h1>Page not found</h1>
        <p className="muted">That address does not exist in CampusLens.</p>
        <Link to="/" className="btn btn-primary">Back to dashboard</Link>
      </section>
    </div>
  );
}
