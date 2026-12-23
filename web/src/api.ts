import { useCallback, useEffect, useRef, useState } from "react";
import { API_BASE, clearToken, getToken, setToken, usesToken } from "./platform";
import type { Session, User } from "./types";

type Detail = string | { message?: string; warnings?: string[] } | { loc?: (string | number)[] }[] | undefined;

export class ApiError extends Error {
  constructor(message: string, public status: number, public warnings: string[] = []) { super(message); }
}

export const messageOf = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong. Try again.");

function problemFrom(status: number, detail: Detail): ApiError {
  if (typeof detail === "string") return new ApiError(detail, status);
  if (Array.isArray(detail)) {
    const fields = detail.map((d) => String(d.loc?.at(-1) ?? "").replaceAll("_", " ")).filter(Boolean);
    return new ApiError(fields.length ? `Check the form: ${fields.join(", ")}.` : "Check the form and try again.", status);
  }
  if (detail?.message) return new ApiError(detail.message, status, detail.warnings);
  return new ApiError(status === 404 ? "This is not available yet. Try again later." : "The server had a problem. Try again.", status);
}

/** The one place a request leaves the app. Adds the server address and, in the Android app, the token. */
async function request(path: string, body?: unknown, method?: string): Promise<Response> {
  const form = body instanceof FormData;
  const headers: Record<string, string> = {};
  if (body !== undefined && !form) headers["Content-Type"] = "application/json";
  const token = usesToken ? getToken() : null;
  if (token) headers.Authorization = `Bearer ${token}`;
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api${path}`, {
      method: method ?? (body === undefined ? "GET" : "POST"),
      headers,
      body: body === undefined ? undefined : form ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("No connection. Check your internet and try again.", 0);
  }
  if (!res.ok) {
    const data = (await res.json().catch(() => null)) as { detail?: Detail } | null;
    throw problemFrom(res.status, data?.detail);
  }
  return res;
}

export async function api<T = unknown>(path: string, body?: unknown, method?: string): Promise<T> {
  const res = await request(path, body, method);
  return (await res.json().catch(() => null)) as T;
}

// ---------- signing in and out ----------
export async function signIn(path: "/auth/login" | "/auth/register", fields: Record<string, unknown>): Promise<User> {
  const { user, token } = await api<Session>(path, usesToken ? { ...fields, client: "mobile" } : fields);
  if (usesToken && token) setToken(token);
  return user;
}

export async function signOut(): Promise<void> {
  try { await api("/auth/logout", {}); } finally { clearToken(); }
}

// ---------- files: always fetched with the login, never linked by address ----------
export const fetchBlob = async (path: string): Promise<Blob> => (await request(path)).blob();

/** Save a file from the server to the device. */
export async function download(path: string, fallbackName: string): Promise<void> {
  const res = await request(path);
  const named = /filename="?([^";]+)"?/.exec(res.headers.get("Content-Disposition") ?? "")?.[1];
  const url = URL.createObjectURL(await res.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = named ?? fallbackName;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export type LoadedFile = { url: string; text: string | null };

/** Fetch a private file and hand back a temporary address for it (and its words, for text files). */
export function useFile(path: string | null, asText = false) {
  const [file, setFile] = useState<LoadedFile | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!path) return;
    let live = true;
    let url = "";
    setFile(null);
    setError("");
    fetchBlob(path)
      .then(async (blob) => {
        const text = asText ? await blob.text() : null;
        if (!live) return;
        url = URL.createObjectURL(blob);
        setFile({ url, text });
      })
      .catch((e: unknown) => { if (live) setError(messageOf(e)); });
    return () => { live = false; if (url) URL.revokeObjectURL(url); };
  }, [path, asText]);
  return { file, error };
}

// ---------- loading data ----------
/** Load something when a screen opens. Call reload() after changing it. */
export function useLoad<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [count, setCount] = useState(0);
  useEffect(() => {
    if (!path) { setData(null); return; }
    let live = true;
    api<T>(path).then(
      (d) => { if (live) { setData(d); setError(""); } },
      (e: unknown) => { if (live) setError(messageOf(e)); },
    );
    return () => { live = false; };
  }, [path, count]);
  const reload = useCallback(() => setCount((c) => c + 1), []);
  return { data, error, reload, loading: path !== null && data === null && !error };
}

/** Call again every few seconds while the screen is visible. */
export function usePolling(work: () => void, ms: number, on = true) {
  const saved = useRef(work);
  saved.current = work;
  useEffect(() => {
    if (!on) return;
    const look = () => { if (!document.hidden) saved.current(); };
    const timer = setInterval(look, ms);
    document.addEventListener("visibilitychange", look);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", look); };
  }, [ms, on]);
}

/** Run one action at a time: blocks double taps, keeps the error, never leaves a spinner behind. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);
  const run = useCallback(async (work: () => Promise<unknown>): Promise<boolean> => {
    if (lock.current) return false;
    lock.current = true;
    setBusy(true);
    setError("");
    try { await work(); return true; }
    catch (e) { setError(messageOf(e)); return false; }
    finally { lock.current = false; setBusy(false); }
  }, []);
  return { busy, error, run, setError };
}
