import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { OctagonAlert, Plus, ShieldAlert, Trash2 } from "lucide-react";
import { ApiError, api, messageOf } from "../../api";
import { factDetail } from "../../format";
import type { Brief, VisitInput } from "../../types";
import { Sheet } from "../../components/Sheet";
import { useToast } from "../../components/Toast";
import { Button, Field, Problem } from "../../components/ui";

type MedRow = { name: string; dose: string; frequency: string; duration_days: string };
type TextKey = "complaint" | "diagnoses" | "allergies" | "diet" | "notes";
const NO_MED: MedRow = { name: "", dose: "", frequency: "", duration_days: "" };
const split = (s: string) => s.split(/[,\n]/).map((x) => x.trim()).filter(Boolean);

/** Today's visit. Saving it updates the record, and stops if a new medicine matches a recorded allergy. */
export function VisitForm({ brief, appointment }: { brief: Brief; appointment: number | null }) {
  const [text, setText] = useState<Record<TextKey, string>>({ complaint: "", diagnoses: "", allergies: "", diet: "", notes: "" });
  const [meds, setMeds] = useState<MedRow[]>([NO_MED]);
  const [stop, setStop] = useState<number[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const go = useNavigate();
  const toast = useToast();
  const setMed = (i: number, key: keyof MedRow, v: string) => { setError(""); setMeds(meds.map((m, j) => (j === i ? { ...m, [key]: v } : m))); };

  const save = async (seen: boolean) => {
    if (busy) return;
    setBusy(true);
    setError("");
    const body: VisitInput = {
      appointment_id: appointment, complaint: text.complaint, notes: text.notes, diet: text.diet, warnings_seen: seen,
      diagnoses: split(text.diagnoses), allergies: split(text.allergies), stop_ids: stop,
      medicines: meds.filter((m) => m.name.trim()).map((m) => ({ ...m, duration_days: Number(m.duration_days) || 0 })),
    };
    try {
      await api(`/patients/${brief.patient.id}/visits`, body);
      toast(`Visit saved for ${brief.patient.name}`);
      go("/");
    } catch (e) {
      if (e instanceof ApiError && e.warnings.length) setWarnings(e.warnings);
      else { setWarnings([]); setError(messageOf(e)); }
      setBusy(false);
    }
  };
  const area = (key: TextKey, label: string, hint?: string, required = false) => (
    <Field label={label} hint={hint}>
      <textarea rows={2} value={text[key]} required={required} onChange={(e) => { setError(""); setText({ ...text, [key]: e.target.value }); }} />
    </Field>
  );

  return (
    <div className="visit">
      <form className="panel stack" data-testid="visit-form" onSubmit={(e: FormEvent) => { e.preventDefault(); void save(false); }}>
        <h1>Today's visit for {brief.patient.name}</h1>
        {area("complaint", "Why did they come?", undefined, true)}
        {area("diagnoses", "Diagnosis", "Separate more than one with a comma")}
        {area("allergies", "New allergy, if any")}
        <fieldset className="options">
          <legend>Current medicines: tick any to stop</legend>
          {brief.medicines.map((m) => {
            const ids = m.ids ?? [m.id];
            return (
              <label key={m.id}>
                <input type="checkbox" checked={stop.includes(ids[0]!)} onChange={(e) => setStop(e.target.checked ? [...stop, ...ids] : stop.filter((x) => !ids.includes(x)))} />
                <span><b>{m.name}</b><small>{factDetail(m) || "No dose written"}</small></span>
              </label>
            );
          })}
          {!brief.medicines.length && <p className="muted">None recorded.</p>}
        </fieldset>
        <fieldset className="med-rows">
          <legend>New medicines</legend>
          {meds.map((m, i) => (
            <div key={i} className="med-row" role="group" aria-label={`New medicine ${i + 1}`}>
              <Field label="Medicine"><input value={m.name} onChange={(e) => setMed(i, "name", e.target.value)} /></Field>
              <Field label="Dose"><input value={m.dose} placeholder="500 mg" onChange={(e) => setMed(i, "dose", e.target.value)} /></Field>
              <Field label="How often"><input value={m.frequency} placeholder="Twice a day" onChange={(e) => setMed(i, "frequency", e.target.value)} /></Field>
              <Field label="Days"><input value={m.duration_days} inputMode="numeric" placeholder="5" onChange={(e) => setMed(i, "duration_days", e.target.value.replace(/\D/g, ""))} /></Field>
              {meds.length > 1 && <button type="button" className="icon-btn" aria-label={`Remove medicine ${i + 1}`} onClick={() => setMeds(meds.filter((_, j) => j !== i))}><Trash2 aria-hidden /></button>}
            </div>
          ))}
          <Button icon={Plus} onClick={() => setMeds([...meds, NO_MED])}>Add another medicine</Button>
        </fieldset>
        {area("diet", "Food advice", "The patient sees this on their Daily page")}
        {area("notes", "Other advice and notes")}
        <Problem>{error}</Problem>
        <Button type="submit" variant="primary" busy={busy && !warnings.length} block>Save visit and update the record</Button>
      </form>

      <aside className="visit-aside" aria-label="In the record now">
        <section className={`allergies${brief.allergies.length ? "" : " allergies-none"}`}>
          <h2><ShieldAlert aria-hidden />Allergies</h2>
          {brief.allergies.length ? <ul>{brief.allergies.map((a) => <li key={a.id}>{a.name}</li>)}</ul> : <p>No allergy is recorded. Ask the patient.</p>}
        </section>
        <section className="panel">
          <h2>Takes now</h2>
          {brief.medicines.length ? <ul className="plain">{brief.medicines.map((m) => <li key={m.id}><b>{m.name}</b> {m.detail.dose}</li>)}</ul> : <p className="muted">None recorded.</p>}
          <h2>Conditions</h2>
          {brief.conditions.length ? <ul className="plain">{brief.conditions.map((c) => <li key={c.id}>{c.name}</li>)}</ul> : <p className="muted">None recorded.</p>}
        </section>
      </aside>

      {warnings.length > 0 && (
        <Sheet title="Stop and check" tone="danger" testId="allergy-stop" onClose={() => setWarnings([])}
          footer={<>
            <Button variant="danger-quiet" busy={busy} onClick={() => save(true)}>I have checked, save anyway</Button>
            <Button variant="primary" onClick={() => setWarnings([])}>Go back and change it</Button>
          </>}>
          <div className="stop-box" role="alert">
            <OctagonAlert aria-hidden />
            <ul>{warnings.map((w) => <li key={w}>{w}</li>)}</ul>
          </div>
          <p>The visit has not been saved. Change the medicine, or save only if you have checked this with the patient.</p>
        </Sheet>
      )}
    </div>
  );
}
