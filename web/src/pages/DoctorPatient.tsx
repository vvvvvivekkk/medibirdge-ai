import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { api, ApiError, useLoad, type Brief, type TimelineItem } from "../api";
import { BriefSheet } from "../Brief";
import { Timeline } from "../Timeline";
import { factDetail, Field, Loading, Problem } from "../ui";

type Med = { name: string; dose: string; frequency: string; duration_days: string };
const NO_MED: Med = { name: "", dose: "", frequency: "", duration_days: "" };
const split = (s: string) => s.split(/[,\n]/).map((x) => x.trim()).filter(Boolean);

export function DoctorPatient() {
  const id = Number(useParams().id);
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") ?? "summary";
  const { data: brief, error, reload } = useLoad<Brief>(`/patients/${id}/brief`);
  if (error) return <><Problem>{error}</Problem><Link to="/">Back to appointments</Link></>;
  if (!brief) return <Loading />;
  const show = (t: string) => { params.set("tab", t); setParams(params, { replace: true }); window.scrollTo(0, 0); };
  return (
    <>
      <div className="tabs" role="group" aria-label="Parts of the record">
        {[["summary", "Summary"], ["history", "Full history"], ["visit", "Add today's visit"]].map(([t, label]) =>
          <button key={t} aria-pressed={tab === t} onClick={() => show(t)}>{label}</button>)}
      </div>
      {tab === "summary" && <BriefSheet brief={brief} role="doctor" reload={reload} />}
      {tab === "history" && <History id={id} name={brief.patient.name} onChange={reload} />}
      <div hidden={tab !== "visit"}><VisitForm brief={brief} appointment={Number(params.get("appointment")) || null} /></div>
    </>
  );
}

function History({ id, name, onChange }: { id: number; name: string; onChange: () => void }) {
  const { data, error, reload } = useLoad<TimelineItem[]>(`/patients/${id}/timeline`);
  return <><h1>{name}: full history</h1><Problem>{error}</Problem>
    {data ? <Timeline items={data} patientId={id} role="doctor" onChange={() => { reload(); onChange(); }} /> : !error && <Loading />}</>;
}

function VisitForm({ brief, appointment }: { brief: Brief; appointment: number | null }) {
  const [text, setText] = useState({ complaint: "", diagnoses: "", allergies: "", diet: "", notes: "" });
  const [meds, setMeds] = useState<Med[]>([NO_MED]);
  const [stop, setStop] = useState<number[]>([]);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const go = useNavigate();
  const change = () => { setWarnings([]); setError(""); };
  const setMed = (i: number, key: keyof Med, v: string) => { change(); setMeds(meds.map((m, j) => j === i ? { ...m, [key]: v } : m)); };

  const save = async (seen: boolean) => {
    setBusy(true); setError("");
    try {
      await api(`/patients/${brief.patient.id}/visits`, {
        appointment_id: appointment, complaint: text.complaint, notes: text.notes, diet: text.diet, warnings_seen: seen,
        diagnoses: split(text.diagnoses), allergies: split(text.allergies), stop_ids: stop,
        medicines: meds.filter((m) => m.name.trim()).map((m) => ({ ...m, duration_days: Number(m.duration_days) || 0 })),
      });
      go("/");
    } catch (e) {
      const err = e as ApiError;
      if (err.warnings?.length) setWarnings(err.warnings); else setError(err.message);
      setBusy(false);
    }
  };
  const input = (key: keyof typeof text, label: string, hint?: string) =>
    <Field label={label} hint={hint}><textarea rows={2} value={text[key]} onChange={(e) => { change(); setText({ ...text, [key]: e.target.value }); }} /></Field>;
  return (
    <form className="panel stack" onSubmit={(e) => { e.preventDefault(); save(false); }}>
      <h1>Today's visit for {brief.patient.name}</h1>
      <p className={brief.allergies.length ? "problem" : "notice"}>{brief.allergies.length ? `Allergies: ${brief.allergies.map((a) => a.name).join(", ")}` : "No allergy is recorded. Ask the patient."}</p>
      {input("complaint", "Why did they come?")}
      {input("diagnoses", "Diagnosis", "Separate more than one with a comma")}
      {input("allergies", "New allergy, if any")}
      <fieldset className="options"><legend>Current medicines: tick any to stop</legend>
        {brief.medicines.map((m) => { const ids = m.ids ?? [m.id]; return (
          <label key={m.id}><input type="checkbox" checked={stop.includes(ids[0])} onChange={(e) => setStop(e.target.checked ? [...stop, ...ids] : stop.filter((x) => !ids.includes(x)))} />
            <span><b>{m.name}</b> {factDetail(m)}</span></label>); })}
        {!brief.medicines.length && <p className="quiet">None recorded.</p>}
      </fieldset>
      <fieldset className="meds"><legend>New medicines</legend>
        {meds.map((m, i) => (
          <div key={i} className="med">
            <Field label="Medicine"><input value={m.name} onChange={(e) => setMed(i, "name", e.target.value)} /></Field>
            <Field label="Dose"><input value={m.dose} placeholder="500 mg" onChange={(e) => setMed(i, "dose", e.target.value)} /></Field>
            <Field label="How often"><input value={m.frequency} placeholder="Twice a day" onChange={(e) => setMed(i, "frequency", e.target.value)} /></Field>
            <Field label="Days"><input value={m.duration_days} inputMode="numeric" placeholder="5" onChange={(e) => setMed(i, "duration_days", e.target.value.replace(/\D/g, ""))} /></Field>
          </div>
        ))}
        <button type="button" className="btn" onClick={() => setMeds([...meds, NO_MED])}>Add another medicine</button>
      </fieldset>
      {input("diet", "Food advice", "The patient sees this on their Daily page")}
      {input("notes", "Other advice and notes")}
      <Problem>{error}</Problem>
      {warnings.length > 0
        ? <div className="problem" role="alert"><b>Stop and check</b><ul>{warnings.map((w) => <li key={w}>{w}</li>)}</ul>
            <div className="row"><button type="button" className="btn" onClick={() => setWarnings([])}>Go back and change it</button>
              <button type="button" className="btn danger" disabled={busy} onClick={() => save(true)}>I have checked, save anyway</button></div></div>
        : <button className="btn main" disabled={busy}>{busy ? "Saving…" : "Save visit and update the record"}</button>}
    </form>
  );
}
