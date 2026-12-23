import { useEffect } from "react";
import { Link } from "react-router";
import { indiaDay, niceDay, niceTime, useLoad, type Appointment } from "../api";
import { Loading, Problem } from "../ui";
import { OpenWithOtp } from "./Hospital";

export function DoctorDay() {
  const { data, error, reload } = useLoad<Appointment[]>("/appointments");
  // New patients sent by reception appear without refreshing the page.
  useEffect(() => { const t = setInterval(() => { if (!document.hidden) reload(); }, 15000); return () => clearInterval(t); }, [reload]);
  const booked = data?.filter((a) => a.status === "booked" && a.starts_at.slice(0, 10) >= indiaDay()) ?? [];
  const days = [...new Set(booked.map((a) => a.starts_at.slice(0, 10)))];
  return (
    <>
      <h1>Your patients</h1>
      <OpenWithOtp />
      <Problem>{error}</Problem>
      {!data && !error && <Loading />}
      {data && !booked.length && <p className="quiet">No appointments coming up.</p>}
      {days.map((d) => (
        <section key={d}>
          <h2>{d === indiaDay() ? "Today, " : d === indiaDay(1) ? "Tomorrow, " : ""}{niceDay(d)}</h2>
          <ul className="queue">{booked.filter((a) => a.starts_at.startsWith(d)).map((a) => <Patient key={a.id} a={a} />)}</ul>
        </section>
      ))}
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
        </> : <p className="notice">This patient has not shared their history. Open it with their OTP when they arrive.</p>}
      </div>
    </li>
  );
}
