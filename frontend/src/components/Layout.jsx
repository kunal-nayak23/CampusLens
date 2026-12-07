import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { MODULE_LIST } from "../modules.js";
import { useAppInfo } from "../hooks/useAppInfo.jsx";
import Icon from "./Icons.jsx";

const STATE_TEXT = {
  checking: "Checking server…",
  online: "Server online",
  degraded: "Server degraded",
  offline: "Server offline",
};

function Brand() {
  return (
    <div className="brand">
      <svg width="34" height="34" viewBox="0 0 64 64" aria-hidden="true">
        <rect width="64" height="64" rx="14" fill="#2ec4b6" />
        <circle cx="32" cy="32" r="14" fill="none" stroke="#14213d" strokeWidth="5" />
        <circle cx="32" cy="32" r="5" fill="#14213d" />
      </svg>
      <div>
        <span className="brand-name">CampusLens</span>
        <span className="brand-sub">Visual Q&amp;A Assistant</span>
      </div>
    </div>
  );
}

export default function Layout() {
  const [open, setOpen] = useState(false);
  const { state } = useAppInfo();
  const location = useLocation();

  useEffect(() => setOpen(false), [location.pathname]);
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="shell">
      <a href="#main" className="skip-link">Skip to content</a>

      <header className="topbar">
        <button type="button" className="icon-btn on-dark" onClick={() => setOpen(true)} aria-label="Open navigation" aria-expanded={open} aria-controls="sidebar">
          <Icon name="menu" />
        </button>
        <Brand />
      </header>

      {open && <div className="scrim" onClick={() => setOpen(false)} aria-hidden="true" />}

      <aside id="sidebar" className={`sidebar${open ? " is-open" : ""}`} aria-label="Primary">
        <div className="sidebar-head">
          <Brand />
          <button type="button" className="icon-btn on-dark sidebar-close" onClick={() => setOpen(false)} aria-label="Close navigation">
            <Icon name="close" />
          </button>
        </div>

        <nav>
          <p className="nav-label">Overview</p>
          <NavLink to="/" end className="nav-link"><Icon name="grid" /> Dashboard</NavLink>
          <p className="nav-label">Modules</p>
          {MODULE_LIST.map((m) => (
            <NavLink key={m.key} to={m.path} className="nav-link">
              <Icon name={m.icon} /> <span>{m.title}</span>
            </NavLink>
          ))}
          <p className="nav-label">Developer</p>
          <NavLink to="/gemini-test" className="nav-link"><Icon name="bolt" /> <span>Gemini Test</span></NavLink>
        </nav>

        <div className={`server-state state-${state}`} role="status">
          <span className="dot" aria-hidden="true" /> {STATE_TEXT[state]}
        </div>
      </aside>

      <main id="main" className="content" tabIndex={-1}>
        {state === "offline" && (
          <div className="offline-bar" role="alert">
            Cannot reach the backend. Start it with <code>uvicorn app.main:app --reload</code> from the <code>backend</code> folder.
          </div>
        )}
        <Outlet />
      </main>
    </div>
  );
}
