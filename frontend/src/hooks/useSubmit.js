import { useCallback, useState } from "react";
import { api } from "../api/client.js";

/** idle -> submitting -> success | error */
export function useSubmit() {
  const [state, setState] = useState({ status: "idle", error: null, result: null });

  const submit = useCallback(async (payload) => {
    setState({ status: "submitting", error: null, result: null });
    try {
      const result = await api.submit(payload);
      setState({ status: "success", error: null, result });
      return result;
    } catch (e) {
      setState({ status: "error", error: e.message, result: null });
      return null;
    }
  }, []);

  const fail = useCallback((message) => setState({ status: "error", error: message, result: null }), []);
  const reset = useCallback(() => setState({ status: "idle", error: null, result: null }), []);

  return { ...state, submitting: state.status === "submitting", submit, fail, reset };
}
