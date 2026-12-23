import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { api, indiaDay, niceDay, niceTime, useLoad, type Appointment } from "../api";
import { Field, Loading, Problem } from "../ui";

export function DoctorDay() {
  const { data, error } = useLoad<Appointment[]>("/appointments");
  const [code, setCode] = useState("");
  const [problem, setProblem] = useState("");
  const go = useNavigate();
  const useCode = async (e: FormEvent) => {
    e.preventDefault();
    try { go(`/patient/${(await api<{ patient_id: number }>("/share-codes/redeem", { code: code.replace(/\D/g, "") })).patient_id}`); }
    catch (err) { setProblem((err as Error).message); }
  };
  const booked = data?.filter((a) => a.status === "booked" && a.starts_at.slice(0, 10) >= indiaDay()) ?? [];
  const days = [...new Set(booked.map((a) => a.starts_at.slice(0, 10)))];
  return (
    <>
      <h1>Your appointments</h1>
      <Problem>{error}</Problem>
      {!data && !error && <Loading />}
      {data && !booked.length && <p className="quiet">No appointments coming up.</p>}
      {days.map((d) => (
        <section key={d}>
          <h2>{d === indiaDay() ? "Today, " : d === indiaDay(1) ? "Tomorrow, " : ""}{niceDay(d)}</h2>
          <ul className="queue">{booked.filter((a) => a.starts_at.startsWith(d)).map((a) => <Patient key={a.id} a={a} />)}</ul>
        </section>
      ))}
      <form className="panel" onSubmit={useCode}>
        <h2>Patient without an appointment</h2>
        <p>Ask them to open Sharing in their app and show you the code.</p>
        <div className="pair"><Field label="6-digit code"><input value={code} inputMode="numeric" autoComplete="off" maxLength={7} onChange={(e) => setCode(e.target.value)} required /></Field>
          <button className="btn main">Open record</button></div>
        <Problem>{problem}</Problem>
      </form>
    </>
  );
}

function Patient({ a }: { a: Appointment }) {
  const p = a.preview;
  return (
    <li>
      <time>{niceTime(a.starts_at.slice(11))}</time>
      <div>
        <h3>{a.patient.name}{p && <span>{[p.age !== null && `${p.age} years`, p.sex].filter(Boolean).join(", ")}</span>}</h3>
        {a.reason && <p>{a.reason}</p>}
        {p ? <>
          <dl>
            <div className={p.allergies.length ? "alert" : ""}><dt>Allergies</dt><dd>{p.allergies.join(", ") || "None recorded. Ask the patient."}</dd></div>
            <div><dt>Takes now</dt><dd>{p.medicines.join(", ") || "None recorded"}</dd></div>
            <div><dt>Conditions</dt><dd>{p.conditions.join(", ") || "None recorded"}</dd></div>
          </dl>
          {p.flags.length > 0 && <p className="notice">{p.flags.length === 1 ? "1 thing" : `${p.flags.length} things`} to check in the record</p>}
          <Link className="btn main" to={`/patient/${a.patient.id}?appointment=${a.id}`}>Open record</Link>
        </> : <p className="notice">This patient has not shared their history. Ask them for a code when they arrive.</p>}
      </div>
    </li>
  );
}
