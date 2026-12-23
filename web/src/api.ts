import { useCallback, useEffect, useState } from "react";

export type User = {
  id: number; role: "patient" | "doctor" | "staff"; name: string; email: string; ai: boolean;
  health_id?: string; phone?: string; food?: string; dob?: string; sex?: string; blood_group?: string; emergency_contact?: string;
  speciality?: string; hospital?: string; approved?: boolean;
};
export type Source = { kind: "document" | "visit" | "patient"; id: number | null; label: string };
export type Fact = {
  id: number; type: "allergy" | "condition" | "medicine" | "lab" | "procedure"; name: string;
  detail: { dose?: string; frequency?: string; duration_days?: number; value?: string; unit?: string };
  date: string; trust: "unverified" | "verified" | "disputed"; unclear: boolean; quote: string; stopped_on: string;
  source: Source; ids?: number[]; sources?: Source[]; last_seen?: string;
  earlier?: { date: string; value: string; unit: string }[];
};
export type Flag = { level: "high" | "check"; text: string; fact_ids: number[] };
export type Brief = {
  patient: { id: number; name: string; age: number | null; sex: string; blood_group: string; emergency_contact: string };
  allergies: Fact[]; conditions: Fact[]; medicines: Fact[]; past_medicines: Fact[]; labs: Fact[]; procedures: Fact[];
  flags: Flag[]; missing: string[]; unverified: number; total: number; access_until?: string;
};
export type TimelineItem = {
  kind: "document" | "visit" | "told"; id: number; date: string; title: string; subtitle: string;
  doc_kind?: string; status?: string; complaint?: string; notes?: string; diet?: string; facts: Fact[];
};
export type Doc = {
  id: number; patient_id: number; title: string; kind: string; provider: string; date: string; mime: string;
  status: "reading" | "read" | "needs_typing" | "failed" | "wrong_name"; note: string; facts: Fact[];
};
export type Appointment = {
  id: number; starts_at: string; reason: string; status: "booked" | "completed" | "cancelled"; shared: boolean;
  doctor: { id: number; name: string; speciality: string; hospital: string }; patient: { id: number; name: string };
  preview?: { age: number | null; sex: string; allergies: string[]; conditions: string[]; medicines: string[]; flags: Flag[] };
};

export class ApiError extends Error {
  constructor(message: string, public status: number, public warnings: string[] = []) { super(message); }
}

export async function api<T = unknown>(path: string, body?: unknown, method?: string): Promise<T> {
  const form = body instanceof FormData;
  let res: Response;
  try {
    res = await fetch("/api" + path, {
      method: method ?? (body === undefined ? "GET" : "POST"),
      headers: body === undefined || form ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : form ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("No connection. Check your internet and try again.", 0);
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const d = data?.detail;
    const text = typeof d === "string" ? d : d?.message
      ?? (Array.isArray(d) ? "Check the form: " + d.map((e) => String(e.loc?.at(-1)).replace("_", " ")).join(", ") + "." : "The server had a problem. Try again.");
    throw new ApiError(text, res.status, d?.warnings);
  }
  return data as T;
}

/** Load something when a page opens. Call reload() after changing it. */
export function useLoad<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [count, setCount] = useState(0);
  useEffect(() => {
    if (!path) return;
    let live = true;
    api<T>(path).then((d) => live && (setData(d), setError("")), (e) => live && setError(e.message));
    return () => { live = false; };
  }, [path, count]);
  return { data, error, reload: useCallback(() => setCount((c) => c + 1), []) };
}

// ---------- dates ----------
const fmt = (o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("en-IN", o);
export const niceDate = (d?: string) =>
  d ? fmt({ day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(d + "T00:00:00Z")) : "No date";
export const niceDay = (d: string) =>
  fmt({ weekday: "long", day: "numeric", month: "long", timeZone: "UTC" }).format(new Date(d + "T00:00:00Z"));
export const niceTime = (hhmm: string) => {
  const [h, m] = hhmm.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "am" : "pm"}`;
};
export const niceMoment = (iso: string) =>
  fmt({ day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(iso));
/** Today in India, plus some days, as YYYY-MM-DD. */
export const indiaDay = (plus = 0) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date(Date.now() + plus * 864e5));
