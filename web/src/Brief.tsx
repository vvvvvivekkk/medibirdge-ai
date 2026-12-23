import { niceMoment, type Brief, type Fact } from "./api";
import { FactRow } from "./ui";

/** The front sheet: everything a doctor needs before the patient sits down. Patients see the same page. */
export function BriefSheet({ brief: b, role, reload }: { brief: Brief; role: "patient" | "doctor"; reload: () => void }) {
  const p = b.patient;
  const list = (title: string, facts: Fact[], empty: string) => (
    <section>
      <h2>{title}</h2>
      {facts.length ? facts.map((f) => <FactRow key={f.id} fact={f} patientId={p.id} role={role} onChange={reload} />) : <p className="quiet">{empty}</p>}
    </section>
  );
  return (
    <article className="sheet">
      <header className="sheet-head">
        <div>
          <h1>{p.name}</h1>
          <p>{[p.age !== null && `${p.age} years`, p.sex, p.blood_group && `Blood group ${p.blood_group}`].filter(Boolean).join(", ")}</p>
          {p.emergency_contact && <p>Emergency contact: {p.emergency_contact}</p>}
        </div>
        {b.access_until && <p className="until">You can open this record until {niceMoment(b.access_until)}</p>}
      </header>

      <section className={b.allergies.length ? "allergy" : "allergy none"}>
        <h2>Allergies</h2>
        {b.allergies.length
          ? b.allergies.map((f) => <FactRow key={f.id} fact={f} patientId={p.id} role={role} onChange={reload} />)
          : <p>None recorded. This does not mean there are none.</p>}
      </section>

      {b.flags.length > 0 && (
        <section className="flags">
          <h2>Please check</h2>
          <ul>{b.flags.map((f, i) => <li key={i} className={f.level}>{f.text}</li>)}</ul>
        </section>
      )}

      <div className="columns">
        {list("Current medicines", b.medicines, "None recorded.")}
        {list("Health conditions", b.conditions, "None recorded.")}
        {list("Latest test results", b.labs, "None recorded.")}
        {list("Surgeries and procedures", b.procedures, "None recorded.")}
      </div>
      {b.past_medicines.length > 0 && (
        <details className="past"><summary>Past medicines ({b.past_medicines.length})</summary>
          {b.past_medicines.map((f) => <FactRow key={f.id} fact={f} patientId={p.id} role={role} />)}</details>
      )}
      <footer>
        {b.missing.map((m) => <p key={m}>{m}</p>)}
        <p>This page only covers the papers and visits added to MediBridge. {b.unverified} of {b.total} entries are not checked by a doctor yet.</p>
      </footer>
    </article>
  );
}
