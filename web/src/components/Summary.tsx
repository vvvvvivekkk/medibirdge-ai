import type { ReactNode } from "react";
import { Activity, ClipboardList, Pill, Scissors, ShieldAlert, TriangleAlert, type LucideIcon } from "lucide-react";
import { niceMoment } from "../format";
import type { Brief, Fact } from "../types";
import { FactList } from "./Fact";

/** The one-page summary: what a doctor needs before the patient sits down. Patients see the same page. */
export function Summary({ brief: b, role, reload, header }: { brief: Brief; role: "patient" | "doctor"; reload: () => void; header?: ReactNode }) {
  const p = b.patient;
  const section = (title: string, Icon: LucideIcon, facts: Fact[]) => (
    <section className="sum-section" aria-label={title}>
      <h2><Icon aria-hidden />{title}</h2>
      <FactList facts={facts} patientId={p.id} role={role} onChange={reload} empty="None recorded." />
    </section>
  );
  return (
    <article className="summary" data-testid="summary">
      {header}
      {role === "doctor" && (
        <header className="sum-patient">
          <div>
            <h1>{p.name}</h1>
            <p>{[p.age !== null && `${p.age} years`, p.sex, p.blood_group && `Blood group ${p.blood_group}`].filter(Boolean).join(", ")}</p>
            {p.emergency_contact && <p>Emergency contact: {p.emergency_contact}</p>}
          </div>
          {b.access_until && <p className="until">You can open this record until {niceMoment(b.access_until)}</p>}
        </header>
      )}

      <section className={`allergies${b.allergies.length ? "" : " allergies-none"}`} aria-label="Allergies" data-testid="allergies">
        <h2><ShieldAlert aria-hidden />Allergies</h2>
        {b.allergies.length
          ? <FactList facts={b.allergies} patientId={p.id} role={role} onChange={reload} />
          : <p>None recorded. This does not mean there are none.</p>}
      </section>

      {b.flags.length > 0 && (
        <section className="flags" aria-label="Please check">
          <h2><TriangleAlert aria-hidden />Please check</h2>
          <ul>{b.flags.map((f, i) => <li key={i} className={f.level === "high" ? "flag-high" : undefined}>{f.level === "high" && <b>Important: </b>}{role === "patient" ? f.text.replace("Ask whether the patient still takes it.", "Tell your doctor whether you still take it.") : f.text}</li>)}</ul>
        </section>
      )}

      <div className="sum-grid">
        {section("Current medicines", Pill, b.medicines)}
        {section("Health conditions", Activity, b.conditions)}
        {section("Latest test results", ClipboardList, b.labs)}
        {section("Surgeries and procedures", Scissors, b.procedures)}
      </div>

      {b.past_medicines.length > 0 && (
        <details className="disclosure">
          <summary>Past medicines ({b.past_medicines.length})</summary>
          <FactList facts={b.past_medicines} patientId={p.id} role={role} />
        </details>
      )}

      <footer className="sum-foot">
        {b.missing.map((m) => <p key={m}>{m}</p>)}
        <p>This page only covers the papers and visits added to MediBridge. {b.unverified} of {b.total} entries are not checked by a doctor yet.</p>
      </footer>
    </article>
  );
}
