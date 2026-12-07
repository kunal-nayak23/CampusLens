import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api } from "../api/client.js";

const DEFAULT_LIMITS = {
  max_upload_mb: 10,
  max_files_per_request: 8,
  allowed_mime_types: ["image/jpeg", "image/png", "image/webp"],
};

const AppInfoContext = createContext(null);

/** Polls /api/health so every page knows whether the backend is reachable. */
export function AppInfoProvider({ children }) {
  const [health, setHealth] = useState(null);
  const [state, setState] = useState("checking"); // checking | online | degraded | offline

  const refresh = useCallback(async () => {
    try {
      const h = await api.health();
      setHealth(h);
      setState(h.status === "ok" ? "online" : "degraded");
    } catch {
      setState("offline");
    }
  }, []);

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 30000);
    return () => clearInterval(id);
  }, [refresh]);

  const value = useMemo(
    () => ({ health, state, refresh, limits: health?.limits || DEFAULT_LIMITS }),
    [health, state, refresh]
  );
  return <AppInfoContext.Provider value={value}>{children}</AppInfoContext.Provider>;
}

export function useAppInfo() {
  const ctx = useContext(AppInfoContext);
  if (!ctx) throw new Error("useAppInfo must be used inside <AppInfoProvider>");
  return ctx;
}
