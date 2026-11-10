import { createContext, useContext, useEffect, useState } from "react";

export const RefreshContext = createContext({ version: 0, refresh: () => {} });

// ----------------------------------------------------------------------------
// 1. Send requests to FastAPI and read the result
// ----------------------------------------------------------------------------

export async function api(path, options = {}) {
  const { method = "GET", body, signal, allowAnonymous = false } = options;
  const headers = {};
  // 1.1. Send the custom header that FastAPI checks on protected writes.
  if (method !== "GET") headers["X-RR-Request"] = "1";
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch("/api" + path, {
    method, headers, signal, body: body === undefined ? undefined : JSON.stringify(body),
  });
  // 1.2. A 204 has no body. The session check also accepts 401 for a signed-out visitor.
  if (response.status === 204 || (response.status === 401 && allowAnonymous)) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(typeof detail === "string" ? detail : detail?.[0]?.msg || "Request failed. Try again.");
  }
  if (data === null) return null;
  return data;
}

// ----------------------------------------------------------------------------
// 2. Load data for a page and reload it after a successful write
// ----------------------------------------------------------------------------

export function useData(path, allowAnonymous = false) {
  const { version } = useContext(RefreshContext);
  const [result, setResult] = useState({ path: null, data: null, error: "" });

  useEffect(() => {
    if (!path) return;
    // 2.1. Cancel this request when the path changes or the component closes.
    const controller = new AbortController();
    api(path, { signal: controller.signal, allowAnonymous })
      .then((data) => setResult({ path, data, error: "" }))
      .catch((error) => {
        if (!controller.signal.aborted) setResult({ path, data: null, error: error.message });
      });
    return () => controller.abort();
  }, [path, version, allowAnonymous]);

  // 2.2. Show a loading state for a new path while keeping same-path data during a refresh.
  return result.path === path ? { ...result, loading: false } : { data: null, error: "", loading: Boolean(path) };
}
