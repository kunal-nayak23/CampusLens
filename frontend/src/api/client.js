// Thin fetch wrapper. In development the Vite proxy forwards /api to FastAPI.
// No secrets live here - the Gemini key stays on the server.
const BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(message, { status = 0, code = "unknown", details = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(`${BASE}${path}`, options);
  } catch (e) {
    if (e?.name === "TimeoutError" || e?.name === "AbortError") {
      throw new ApiError("The request took too long and was cancelled. Please try again.", { code: "client_timeout" });
    }
    throw new ApiError(
      "Cannot reach the CampusLens server. Make sure the backend is running.",
      { code: "network_error" }
    );
  }
  if (res.status === 204) return null;

  let body = null;
  try {
    body = await res.json();
  } catch {
    /* non-JSON response */
  }
  if (!res.ok) {
    const err = body?.error;
    throw new ApiError(err?.message || `Request failed (${res.status}).`, {
      status: res.status,
      code: err?.code || "http_error",
      details: err?.details ?? null,
    });
  }
  return body;
}

export const api = {
  health: () => request("/api/health"),
  stats: () => request("/api/stats"),
  history: ({ module, limit = 10, offset = 0 } = {}) => {
    const q = new URLSearchParams({ limit, offset });
    if (module) q.set("module", module);
    return request(`/api/history?${q}`);
  },
  deleteHistory: (id) => request(`/api/history/${id}`, { method: "DELETE" }),
  submit: ({ module, files, labels, note, options }) => {
    const form = new FormData();
    form.append("module", module);
    files.forEach((f) => form.append("files", f));
    if (note) form.append("note", note);
    if (labels?.length) form.append("labels", JSON.stringify(labels));
    if (options) form.append("options", JSON.stringify(options));
    return request("/api/submissions", { method: "POST", body: form });
  },
  // Gemini developer test (the API key lives only on the server)
  geminiStatus: () => request("/api/gemini/status"),
  geminiTest: ({ question, files = [], structured = false }) => {
    const form = new FormData();
    form.append("question", question);
    form.append("structured", structured ? "true" : "false");
    files.forEach((f) => form.append("files", f));
    return request("/api/gemini/test", { method: "POST", body: form, signal: AbortSignal.timeout(150000) });
  },
  imageUrl: (uploadId) => `${BASE}/api/uploads/${uploadId}/file`,
};
