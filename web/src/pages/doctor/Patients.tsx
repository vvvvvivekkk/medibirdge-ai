import { Link } from "react-router";
import { CalendarClock, EyeOff, ShieldAlert, TriangleAlert } from "lucide-react";
import { useLoad, usePolling } from "../../api";
import { indiaDay, niceDay, niceTime, relativeDay } from "../../format";
import type { Appointment } from "../../types";
import { OpenWithOtp } from "../../components/OpenWithOtp";
import { EmptyState, LoadProblem, PageHeader, Skeleton, buttonClass } from "../../components/ui";

export function Patients() {
  const { data, error, reload, loading } = useLoad<Appointment[]>("/appointments");
  // New patients sent by reception appear without refreshing the page.
  usePolling(reload, 15000);
  const booked = data?.filter((a) => a.status === "booked" && a.starts_at.slice(0, 10) >= indiaDay()) ?? [];
  const days = [...new Set(booked.map((a) => a.starts_at.slice(0, 10)))];
  return (
    <>
      <PageHeader title="Your patients" lead="Read the short summary before each patient sits down. This list updates by itself." />
      <div className="two-pane">
        <OpenWithOtp />
        <div className="queue-days">
          <LoadProblem message={error} retry={reload} />
          {loading && <section className="panel"><Skeleton lines={5} /></section>}
          {data && !booked.length && <section className="panel"><EmptyState icon={CalendarClock} title="No patients coming up">Patients appear here when they book you, or when reception opens their record for you.</EmptyState></section>}
          {days.map((d) => (
            <section key={d} aria-label={niceDay(d)}>
              <h2 className="section-title">{relativeDay(d) && `${relativeDay(d)}, `}{niceDay(d)}</h2>
              <ul className="queue" data-testid="queue">{booked.filter((a) => a.starts_at.startsWith(d)).map((a) => <PatientCard key={a.id} a={a} />)}</ul>
            </section>
          ))}
        </div>
      </div>
    </>
  );
}

function PatientCard({ a }: { a: Appointment }) {
  const p = a.preview;
  return (
    <li className="panel patient" data-testid="patient-card">
      <header>
        <time>{niceTime(a.starts_at.slice(11))}</time>
        <div>
          <h3>{a.patient.name}</h3>
          <p className="muted">{[p && p.age !== null && `${p.age} years`, p?.sex, a.reason].filter(Boolean).join(", ")}</p>
        </div>
      </header>
      {p ? <>
        <dl className="preview">
          <div className={p.allergies.length ? "preview-allergy" : undefined}>
            <dt>{p.allergies.length > 0 && <ShieldAlert aria-hidden />}Allergies</dt>
            <dd>{p.allergies.join(", ") || "None recorded. Ask the patient."}</dd>
          </div>
          <div><dt>Takes now</dt><dd>{p.medicines.join(", ") || "None recorded"}</dd></div>
          <div><dt>Conditions</dt><dd>{p.conditions.join(", ") || "None recorded"}</dd></div>
        </dl>
        {p.flags.length > 0 && <p className="to-check"><TriangleAlert aria-hidden />{p.flags.length === 1 ? "1 thing" : `${p.flags.length} things`} to check in the record</p>}
        <Link className={buttonClass("primary", true)} to={`/patient/${a.patient.id}?appointment=${a.id}`}>Open record</Link>
      </> : (
        <p className="not-shared"><EyeOff aria-hidden />This patient has not shared their history. Open it with their OTP when they arrive.</p>
      )}
    </li>
  );
}
