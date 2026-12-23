import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";
import { KeyRound, UserCheck } from "lucide-react";
import { api, useAction, useLoad } from "../api";
import { niceDate } from "../format";
import type { HospitalDoctor, Opened, RecordRequest } from "../types";
import { Button, Field, LoadProblem, Notice, Problem, Skeleton } from "./ui";

/** Hospital side: write the patient's ID, ask them for the OTP, open the record. Used by doctors and reception. */
export function OpenWithOtp({ onOpened }: { onOpened?: () => void }) {
  const doctors = useLoad<HospitalDoctor[]>("/hospital/doctors");
  const [patient, setPatient] = useState("");
  const [doctor, setDoctor] = useState("");
  const [request, setRequest] = useState<RecordRequest | null>(null);
  const [otp, setOtp] = useState("");
  const [opened, setOpened] = useState<Opened | null>(null);
  const action = useAction();
  const go = useNavigate();
  const chosen = Number(doctor) || doctors.data?.[0]?.id;

  const reset = () => { setRequest(null); setOtp(""); action.setError(""); };
  const ask = (e: FormEvent) => {
    e.preventDefault();
    void action.run(async () => { setOpened(null); setRequest(await api<RecordRequest>("/hospital/requests", { patient, doctor_id: chosen })); });
  };
  const enter = (e: FormEvent) => {
    e.preventDefault();
    if (!request) return;
    void action.run(async () => {
      const o = await api<Opened>(`/hospital/requests/${request.id}/otp`, { otp: otp.replace(/\D/g, "") });
      if (o.patient_id) return void go(`/patient/${o.patient_id}?appointment=${o.appointment_id}`);
      setOpened(o); setPatient(""); setRequest(null); setOtp(""); onOpened?.();
    });
  };

  return (
    <section className="panel desk" aria-labelledby="desk-title" data-testid="open-with-otp">
      <h2 id="desk-title"><KeyRound aria-hidden />Open a patient's record</h2>
      <ol className="desk-steps" aria-hidden="true">
        <li className={!request ? "on" : "done"}>Health ID</li>
        <li className={request ? "on" : ""}>OTP</li>
        <li>Record opens</li>
      </ol>
      <LoadProblem message={doctors.error} retry={doctors.reload} />
      {doctors.loading && <Skeleton lines={2} />}
      {doctors.data?.length === 0 && <Notice tone="warn">No approved doctor at your hospital has joined yet. The hospital name must be written the same way in every account.</Notice>}
      {opened && (
        <div className="opened" role="status" data-testid="opened">
          <UserCheck aria-hidden />
          <div>
            <p className="opened-name">{opened.patient}</p>
            <p>{[opened.sex, opened.dob && `born ${niceDate(opened.dob)}`].filter(Boolean).join(", ")}</p>
            <p><b>Check that this is the person in front of you.</b></p>
            <p>{opened.doctor} can now see the history.</p>
          </div>
        </div>
      )}
      {doctors.data && doctors.data.length > 0 && (!request ? (
        <form className="stack" onSubmit={ask}>
          <Field label="Patient's health ID or phone number" hint="The 12-digit ID is on the card at the top of the patient's app">
            <input value={patient} inputMode="numeric" autoComplete="off" required onChange={(e) => setPatient(e.target.value)} />
          </Field>
          {doctors.data.length > 1 && (
            <Field label="Which doctor will they see?">
              <select value={chosen} onChange={(e) => setDoctor(e.target.value)}>
                {doctors.data.map((d) => <option key={d.id} value={d.id}>{d.name}, {d.speciality}</option>)}
              </select>
            </Field>
          )}
          <Problem>{action.error}</Problem>
          <Button type="submit" variant="primary" busy={action.busy} disabled={!chosen} block>Send OTP to the patient</Button>
        </form>
      ) : (
        <form className="stack" onSubmit={enter}>
          <p>If this number has an account, the OTP is now showing in the patient's app. Ask them to read it to you. It works for {request.minutes} minutes.</p>
          <Field label="OTP from the patient">
            <input className="otp-input" value={otp} inputMode="numeric" autoComplete="one-time-code" maxLength={7} required autoFocus placeholder="000 000" onChange={(e) => setOtp(e.target.value)} />
          </Field>
          <Problem>{action.error}</Problem>
          <div className="actions">
            <Button onClick={reset}>Start again</Button>
            <Button type="submit" variant="primary" busy={action.busy}>Open record</Button>
          </div>
        </form>
      ))}
    </section>
  );
}
