import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import { api, niceDate, type Fact } from "./api";

export function Logo() {
  return (
    <span className="logo">
      <svg viewBox="0 0 48 34" aria-hidden="true"><path d="M6 27v-4a18 18 0 0 1 36 0v4M2 29h44M24 11v12M18 17h12" /></svg>
      MediBridge
    </span>
  );
}

export const Problem = ({ children }: { children: ReactNode }) => children ? <p className="problem" role="alert">{children}</p> : null;
export const Loading = () => <p className="quiet" role="status">Loading…</p>;

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{hint && <small>{hint}</small>}{children}</label>;
}

/** A button that waits for its action, blocks double taps and shows what went wrong. */
export function Action({ run, children, kind = "plain", confirm }: {
  run: () => Promise<unknown>; children: ReactNode; kind?: "main" | "plain" | "danger"; confirm?: string;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [asking, setAsking] = useState(false);
  const go = async () => {
    setBusy(true); setError(""); setAsking(false);
    try { await run(); } catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  if (asking) return (
    <span className="asking">{confirm}
      <button className="btn danger" onClick={go}>Yes</button><button className="btn" onClick={() => setAsking(false)}>No</button>
    </span>
  );
  return (
    <>
      <button type="button" className={`btn ${kind}`} disabled={busy} onClick={() => confirm ? setAsking(true) : go()}>{busy ? "Please wait…" : children}</button>
      <Problem>{error}</Problem>
    </>
  );
}

export const TRUST = { verified: "Checked by a doctor", unverified: "Not checked yet", disputed: "Patient says this is wrong" };
export const DOC_KIND: Record<string, string> = {
  prescription: "Prescription", lab_report: "Lab report", discharge_summary: "Discharge summary", scan_report: "Scan report", other: "Document",
};

export function factDetail(f: Fact) {
  const d = f.detail;
  if (f.type === "lab") return [d.value, d.unit].filter(Boolean).join(" ");
  if (f.type === "condition" || f.type === "procedure") return f.date ? `recorded ${f.date.slice(0, 4)}` : "";
  return [d.dose, d.frequency, d.duration_days ? `for ${d.duration_days} days` : ""].filter(Boolean).join(", ");
}

/** One medical fact. Tap it to see where it came from and to check it. */
export function FactRow({ fact, patientId, role, onChange }: {
  fact: Fact; patientId: number; role: "patient" | "doctor"; onChange?: () => void;
}) {
  const [fixing, setFixing] = useState(false);
  const [form, setForm] = useState({ name: fact.name, dose: fact.detail.dose ?? "", frequency: fact.detail.frequency ?? "", value: fact.detail.value ?? "", unit: fact.detail.unit ?? "" });
  const check = async (action: string, extra = {}) => {
    await api(`/patients/${patientId}/facts/check`, { ids: fact.ids ?? [fact.id], action, ...extra });
    setFixing(false);
    onChange?.();
  };
  const input = (key: keyof typeof form, label: string) =>
    <Field label={label}><input value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} /></Field>;
  return (
    <details className={`fact ${fact.trust}`}>
      <summary>
        <span className="fact-main"><b>{fact.name}</b> {factDetail(fact)}</span>
        <span className="fact-trust">{TRUST[fact.trust]}{fact.unclear && ", hard to read"}</span>
      </summary>
      <div className="fact-more">
        {(fact.sources ?? [fact.source]).map((s, i) => (
          <p key={i}>From: {s.kind === "document"
            ? <Link to={`/document/${s.id}`}>{s.label}</Link> : s.label}</p>
        ))}
        <p>Date: {niceDate(fact.date)}{fact.stopped_on && `. Stopped on ${niceDate(fact.stopped_on)}`}</p>
        {fact.quote && <p>Written as: “{fact.quote}”</p>}
        {fact.earlier?.length ? <p>Earlier: {fact.earlier.map((e) => `${e.value} ${e.unit} on ${niceDate(e.date)}`).join("; ")}</p> : null}
        {onChange && role === "doctor" && !fixing && (
          <div className="row">
            {fact.trust !== "verified" && <Action kind="main" run={() => check("confirm")}>This is correct</Action>}
            <button type="button" className="btn" onClick={() => setFixing(true)}>Correct it</button>
            <Action run={() => check("reject")} confirm={`Remove ${fact.name} from the record?`}>Not true</Action>
          </div>
        )}
        {fixing && (
          <div className="stack">
            {input("name", "Name")}
            {fact.type === "medicine" && <>{input("dose", "Dose")}{input("frequency", "How often")}</>}
            {fact.type === "lab" && <>{input("value", "Value")}{input("unit", "Unit")}</>}
            <div className="row"><Action kind="main" run={() => check("correct", form)}>Save correction</Action>
              <button type="button" className="btn" onClick={() => setFixing(false)}>Cancel</button></div>
          </div>
        )}
        {onChange && role === "patient" && fact.trust !== "disputed" && (
          <Action run={() => check("dispute")} confirm="Tell doctors this is wrong? They will still see it until one of them corrects it.">This is wrong</Action>
        )}
      </div>
    </details>
  );
}
