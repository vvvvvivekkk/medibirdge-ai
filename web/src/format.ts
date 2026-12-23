import type { Fact } from "./types";

const fmt = (o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("en-IN", o);
const asUtc = (day: string) => new Date(day + "T00:00:00Z");

export const niceDate = (d?: string) =>
  d ? fmt({ day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(asUtc(d)) : "No date";
export const niceDay = (d: string) => fmt({ weekday: "long", day: "numeric", month: "long", timeZone: "UTC" }).format(asUtc(d));
export const shortDay = (d: string) => fmt({ weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(asUtc(d));
export const weekday = (d: string) => fmt({ weekday: "short", timeZone: "UTC" }).format(asUtc(d));
export const dayNumber = (d: string) => String(Number(d.slice(8, 10)));
export const monthName = (d: string) => fmt({ month: "short", timeZone: "UTC" }).format(asUtc(d));
export const niceTime = (hhmm: string) => {
  const [h, m] = hhmm.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "am" : "pm"}`;
};
export const niceMoment = (iso: string) =>
  fmt({ day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(iso));
export const clockTime = (iso: string) =>
  fmt({ hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(iso));
/** Today in India, plus some days, as YYYY-MM-DD. */
export const indiaDay = (plus = 0) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date(Date.now() + plus * 864e5));
export const relativeDay = (d: string) => (d === indiaDay() ? "Today" : d === indiaDay(1) ? "Tomorrow" : "");

export const showHealthId = (id = "") => id.replace(/(\d{4})(?=\d)/g, "$1 ");
export const lowerFirst = (s: string) => s.charAt(0).toLowerCase() + s.slice(1);
export const initials = (name: string) =>
  name.replace(/^Dr\.?\s+/i, "").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]!.toUpperCase()).join("");

export const TRUST_LABEL = { verified: "Checked by a doctor", unverified: "Not checked yet", disputed: "Patient says this is wrong" } as const;
export const DOC_KIND: Record<string, string> = {
  prescription: "Prescription", lab_report: "Lab report", discharge_summary: "Discharge summary", scan_report: "Scan report", other: "Document",
};
export const FACT_KIND: Record<Fact["type"], string> = {
  allergy: "Allergy", condition: "Health condition", medicine: "Medicine", lab: "Test result", procedure: "Surgery or procedure",
};

/** The short line after a fact's name: dose and timing, a test value, or the year it was recorded. */
export function factDetail(f: Fact): string {
  const d = f.detail;
  if (f.type === "lab") return [d.value, d.unit].filter(Boolean).join(" ");
  if (f.type === "condition" || f.type === "procedure") return f.date ? `Recorded ${f.date.slice(0, 4)}` : "";
  return [d.dose, d.frequency, d.duration_days ? `for ${d.duration_days} days` : ""].filter(Boolean).join(", ");
}
