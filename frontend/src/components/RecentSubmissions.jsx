import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { MODULES, STATUS_LABELS } from "../modules.js";
import Icon from "./Icons.jsx";
import Spinner from "./Spinner.jsx";
import StatusBanner from "./StatusBanner.jsx";

const fmtDate = (iso) =>
  new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

/** Live list from /api/history. Pass `module` to filter; change `refreshKey` to reload. */
export default function RecentSubmissions({ module, limit = 5, refreshKey = 0, onChanged, showModule = false }) {
  const [state, setState] = useState({ loading: true, error: null, items: [], total: 0 });
  const [busyId, setBusyId] = useState(null);

  const load = useCallback(async () => {
    try {
      const page = await api.history({ module, limit });
      setState({ loading: false, error: null, items: page.items, total: page.total });
    } catch (e) {
      setState((s) => ({ ...s, loading: false, error: e.message }));
    }
  }, [module, limit]);

  useEffect(() => { load(); }, [load, refreshKey]);

  async function remove(id) {
    setBusyId(id);
    try {
      await api.deleteHistory(id);
      await load();
      onChanged?.();
    } catch (e) {
      setState((s) => ({ ...s, error: e.message }));
    } finally {
      setBusyId(null);
    }
  }

  if (state.loading) return <p className="muted"><Spinner label="Loading history" /> Loading…</p>;
  if (state.error) return <StatusBanner kind="error" title="Could not load history">{state.error}</StatusBanner>;
  if (!state.items.length) return <p className="muted empty">Nothing here yet. Submissions you save will appear in this list.</p>;

  return (
    <ul className="history-list">
      {state.items.map((item) => {
        const mod = MODULES[item.module];
        return (
          <li key={item.id} className="history-item">
            <div className="thumbs" aria-hidden="true">
              {item.uploads.slice(0, 3).map((u) => (
                <img key={u.id} src={api.imageUrl(u.id)} alt="" loading="lazy" />
              ))}
              {item.uploads.length > 3 && <span className="thumb-more">+{item.uploads.length - 3}</span>}
            </div>
            <div className="history-main">
              <p className="history-title">
                {showModule && mod && <Link to={mod.path} className={`chip chip-${mod.accent}`}>{mod.title}</Link>}
                <span>{item.note ? item.note : `${item.uploads.length} image${item.uploads.length === 1 ? "" : "s"}`}</span>
              </p>
              <p className="muted small">
                #{item.id} · {fmtDate(item.created_at)} · {item.uploads.length} image{item.uploads.length === 1 ? "" : "s"}
              </p>
            </div>
            <span className={`status status-${item.status}`}>{STATUS_LABELS[item.status] || item.status}</span>
            <button
              type="button"
              className="icon-btn danger"
              onClick={() => remove(item.id)}
              disabled={busyId === item.id}
              aria-label={`Delete submission ${item.id}`}
            >
              {busyId === item.id ? <Spinner label="Deleting" size={16} /> : <Icon name="trash" size={18} />}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
