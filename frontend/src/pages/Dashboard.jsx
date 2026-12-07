import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { MODULE_LIST } from "../modules.js";
import { useAppInfo } from "../hooks/useAppInfo.jsx";
import Icon from "../components/Icons.jsx";
import RecentSubmissions from "../components/RecentSubmissions.jsx";
import StatusBanner from "../components/StatusBanner.jsx";

function Stat({ label, value, loading }) {
  return (
    <div className="stat">
      <span className="stat-value">{loading ? "–" : value}</span>
      <span className="stat-label">{label}</span>
    </div>
  );
}

function StatusRow({ label, value, tone }) {
  return (
    <li className="status-row">
      <span>{label}</span>
      <span className={`pill pill-${tone}`}>{value}</span>
    </li>
  );
}

export default function Dashboard() {
  const { health, state, refresh } = useAppInfo();
  const [stats, setStats] = useState(null);
  const [statsError, setStatsError] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const loadStats = useCallback(async () => {
    try {
      setStats(await api.stats());
      setStatsError(null);
    } catch (e) {
      setStatsError(e.message);
    }
  }, []);

  useEffect(() => { loadStats(); }, [loadStats, refreshKey]);

  return (
    <div className="page">
      <section className="hero">
        <div>
          <p className="eyebrow eyebrow-light">Track 1 · Visual Intelligence (Image + Text)</p>
          <h1>See it. Ask it. Understand your campus.</h1>
          <p className="lead lead-light">
            CampusLens brings three image-understanding tools together: ask questions about a photo,
            digest messy notices and whiteboards, and compare related images to find what changed.
          </p>
        </div>
      </section>

      {statsError && state !== "offline" && (
        <StatusBanner kind="error" title="Could not load statistics">{statsError}</StatusBanner>
      )}

      <section aria-labelledby="modules-title">
        <h2 id="modules-title" className="section-title">Modules</h2>
        <div className="module-grid">
          {MODULE_LIST.map((m) => (
            <Link key={m.key} to={m.path} className={`module-card accent-${m.accent}`}>
              <span className="module-icon" aria-hidden="true"><Icon name={m.icon} size={24} /></span>
              <span className="module-num">Module {m.number}</span>
              <h3>{m.title}</h3>
              <p>{m.tagline}</p>
              <span className="module-approach">{m.approach}</span>
              <span className="module-cta">
                Open <Icon name="arrow" size={16} />
                {stats && <span className="module-count">{stats.by_module[m.key]} saved</span>}
              </span>
            </Link>
          ))}
        </div>
      </section>

      <div className="grid-2 grid-2-wide-left">
        <section className="card" aria-labelledby="activity-title">
          <h2 id="activity-title">Recent activity</h2>
          <RecentSubmissions limit={6} showModule refreshKey={refreshKey} onChanged={() => setRefreshKey((k) => k + 1)} />
        </section>

        <aside className="stack">
          <section className="card" aria-labelledby="stats-title">
            <h2 id="stats-title">Workspace</h2>
            <div className="stats">
              <Stat label="Submissions" value={stats?.submissions} loading={!stats} />
              <Stat label="Images stored" value={stats?.images} loading={!stats} />
              <Stat label="Documents" value={stats?.documents} loading={!stats} />
            </div>
          </section>

          <section className="card" aria-labelledby="system-title">
            <div className="card-head">
              <h2 id="system-title">System status</h2>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => { refresh(); setRefreshKey((k) => k + 1); }}>Refresh</button>
            </div>
            <ul className="status-list">
              <StatusRow label="API server" value={state === "online" ? "Online" : state === "checking" ? "Checking" : state === "degraded" ? "Degraded" : "Offline"}
                tone={state === "online" ? "good" : state === "checking" ? "neutral" : "bad"} />
              <StatusRow label="Database" value={health ? (health.database === "ok" ? "Connected" : "Error") : "Unknown"}
                tone={health?.database === "ok" ? "good" : health ? "bad" : "neutral"} />
              <StatusRow label="Gemini API key" value={health ? (health.gemini_configured ? "Configured" : "Not set yet") : "Unknown"}
                tone={health?.gemini_configured ? "good" : "neutral"} />
              <StatusRow label="Version" value={health?.version || "–"} tone="neutral" />
            </ul>
          </section>

          <section className="card card-soft" aria-labelledby="roadmap-title">
            <h2 id="roadmap-title">Build progress</h2>
            <ul className="roadmap">
              <li className="done">Project scaffold, database and image uploads</li>
              <li>Knowledge base ingestion and retrieval (RAG)</li>
              <li>Gemini: Visual Q&amp;A, Digest, Dot-Connector</li>
            </ul>
          </section>
        </aside>
      </div>
    </div>
  );
}
