import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { api, indiaDay, niceDate, niceTime, useLoad, type User } from "../api";
import { Field, Loading, Problem } from "../ui";

type Doctor = { id: number; name: string; speciality: string };
type Opened = { patient: string; dob: string; sex: string; doctor: string; patient_id?: number; appointment_id?: number };
type Row = { id: number; starts_at: string; status: string; patient: { name: string }; doctor: { name: string } };

/** Hospital side: write the patient's ID, ask them for the OTP, open the record. Used by doctors and reception. */
export function OpenWithOtp({ onOpened }: { onOpened?: () => void }) {
  const { data: doctors, error: noDoctors } = useLoad<Doctor[]>("/hospital/doctors");
  const [patient, setPatient] = useState("");
  const [doctor, setDoctor] = useState("");
  const [request, setRequest] = useState<{ id: number; minutes: number } | null>(null);
  const [otp, setOtp] = useState("");
  const [opened, setOpened] = useState<Opened | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const go = useNavigate();
  const chosen = Number(doctor) || doctors?.[0]?.id;

  const run = (work: () => Promise<void>) => async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setError("");
    try { await work(); } catch (err) { setError((err as Error).message); }
    setBusy(false);
  };
  const reset = () => { setRequest(null); setOtp(""); setError(""); };
  const ask = run(async () => { setOpened(null); setRequest(await api("/hospital/requests", { patient, doctor_id: chosen })); });
  const enter = run(async () => {
    const o = await api<Opened>(`/hospital/requests/${request!.id}/otp`, { otp: otp.replace(/\D/g, "") });
    if (o.patient_id) return void go(`/patient/${o.patient_id}?appointment=${o.appointment_id}`);
    setOpened(o); setPatient(""); reset(); onOpened?.();
  });

  if (noDoctors) return <Problem>{noDoctors}</Problem>;
  if (doctors?.length === 0) return <p className="notice">No approved doctor at your hospital has joined yet. The hospital name must be written the same way in every account.</p>;
  return (
    <section className="panel desk">
      <h2>Open a patient's record</h2>
      {opened && <div className="done" role="status"><b>{opened.patient}</b>
        <p>{[opened.sex, opened.dob && `born ${niceDate(opened.dob)}`].filter(Boolean).join(", ")}. Check that this is the person in front of you.</p>
        <p>{opened.doctor} can now see the history.</p></div>}
      {!request ? (
        <form className="stack" onSubmit={ask}>
          <Field label="Patient's health ID or phone number" hint="The 12-digit ID is at the top of the patient's app">
            <input value={patient} inputMode="numeric" autoComplete="off" required onChange={(e) => setPatient(e.target.value)} /></Field>
          {(doctors?.length ?? 0) > 1 && <Field label="Which doctor will they see?"><select value={chosen} onChange={(e) => setDoctor(e.target.value)}>
            {doctors!.map((d) => <option key={d.id} value={d.id}>{d.name}, {d.speciality}</option>)}</select></Field>}
          <button className="btn main" disabled={busy || !chosen}>Send OTP to the patient</button>
        </form>
      ) : (
        <form className="stack" onSubmit={enter}>
          <p>If this number has an account, the OTP is now showing in the patient's app. Ask them to read it to you. It works for {request.minutes} minutes.</p>
          <Field label="OTP from the patient"><input className="otp" value={otp} inputMode="numeric" autoComplete="off" maxLength={7} required autoFocus onChange={(e) => setOtp(e.target.value)} /></Field>
          <div className="row"><button className="btn main" disabled={busy}>Open record</button><button type="button" className="btn" onClick={reset}>Start again</button></div>
        </form>
      )}
      <Problem>{error}</Problem>
    </section>
  );
}

export function Reception({ user }: { user: User }) {
  const { data, error, reload } = useLoad<Row[]>("/appointments");
  useEffect(() => { const t = setInterval(reload, 30000); return () => clearInterval(t); }, [reload]);
  const today = data?.filter((r) => r.starts_at.startsWith(indiaDay()) && r.status !== "cancelled");
  return (
    <>
      <h1>{user.hospital} reception</h1>
      <OpenWithOtp onOpened={reload} />
      <h2>Today's patients</h2>
      <Problem>{error}</Problem>
      {!data && !error && <Loading />}
      {today?.length === 0 && <p className="quiet">Nobody yet today.</p>}
      <ul className="plain">{today?.map((r) => <li key={r.id}><b>{niceTime(r.starts_at.slice(11))} {r.patient.name}</b> with {r.doctor.name}
        <span className="quiet">{r.status === "completed" ? "Seen by the doctor" : "Waiting or expected"}</span></li>)}</ul>
      <p className="quiet">Reception sees names and times only. Medical details open for the doctor.</p>
    </>
  );
}
