import { useState } from "react";
import { CalendarDays, CalendarPlus, Check, EyeOff, ShieldCheck } from "lucide-react";
import { api, useAction, useLoad } from "../api";
import { dayNumber, indiaDay, monthName, niceDay, niceTime, weekday } from "../format";
import type { Appointment, DoctorCard } from "../types";
import { ConfirmSheet } from "../components/ConfirmSheet";
import { Sheet } from "../components/Sheet";
import { useToast } from "../components/Toast";
import { ActionButton, Button, EmptyState, Field, LoadProblem, PageHeader, Problem, Skeleton } from "../components/ui";

const when = (a: Appointment) => `${niceDay(a.starts_at.slice(0, 10))}, ${niceTime(a.starts_at.slice(11))}`;
const STATUS_WORD = { booked: "Booked", completed: "Seen by the doctor", cancelled: "Cancelled" } as const;

export function Appointments() {
  const { data, error, reload, loading } = useLoad<Appointment[]>("/appointments");
  const [booking, setBooking] = useState(false);
  const [cancelling, setCancelling] = useState<Appointment | null>(null);
  const toast = useToast();
  const coming = data?.filter((a) => a.status === "booked") ?? [];
  const past = data?.filter((a) => a.status !== "booked").reverse() ?? [];
  return (
    <>
      <PageHeader title="Doctors and appointments" lead="Book a visit and choose whether the doctor can read your history before you arrive."
        action={<Button variant="primary" icon={CalendarPlus} onClick={() => setBooking(true)}>Book an appointment</Button>} />
      <LoadProblem message={error} retry={reload} />
      {loading && <section className="panel"><Skeleton lines={4} /></section>}
      {data && (
        <section aria-labelledby="coming-title">
          <h2 id="coming-title" className="section-title">Coming up</h2>
          {!coming.length && <div className="panel"><EmptyState icon={CalendarDays} title="No appointments booked">Choose a doctor, a day and a time. It takes a minute.</EmptyState></div>}
          <ul className="appointments">
            {coming.map((a) => (
              <li className="panel appointment" key={a.id} data-testid="appointment">
                <div className="date-tile" aria-hidden><span>{monthName(a.starts_at.slice(0, 10))}</span><b>{dayNumber(a.starts_at.slice(0, 10))}</b></div>
                <div className="appointment-body">
                  <h3>{a.doctor.name}</h3>
                  <p className="muted">{a.doctor.speciality}, {a.doctor.hospital}</p>
                  <p><b>{when(a)}</b>{a.reason && ` for ${a.reason.toLowerCase()}`}</p>
                  <p className={a.shared ? "share-state share-yes" : "share-state share-no"}>
                    {a.shared ? <><ShieldCheck aria-hidden />This doctor can read your history before you arrive.</> : <><EyeOff aria-hidden />This doctor cannot see your history yet.</>}
                  </p>
                  <div className="actions actions-start">
                    {!a.shared && <ActionButton variant="primary" small run={async () => { await api(`/appointments/${a.id}/share`, {}); toast(`Shared with ${a.doctor.name}`); reload(); }}>Share my history</ActionButton>}
                    <Button small onClick={() => setCancelling(a)}>Cancel appointment</Button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}
      {past.length > 0 && (
        <section aria-labelledby="earlier-title">
          <h2 id="earlier-title" className="section-title">Earlier</h2>
          <ul className="rows panel">
            {past.map((a) => <li key={a.id}><div><p><b>{a.doctor.name}</b></p><p className="muted">{niceDay(a.starts_at.slice(0, 10))}</p></div><span className="tag">{STATUS_WORD[a.status]}</span></li>)}
          </ul>
        </section>
      )}
      {booking && <BookingSheet onClose={() => setBooking(false)} onBooked={reload} />}
      {cancelling && (
        <ConfirmSheet title="Cancel this appointment?" confirm="Cancel appointment" danger onClose={() => setCancelling(null)}
          run={async () => { await api(`/appointments/${cancelling.id}/cancel`, {}); toast("Appointment cancelled"); reload(); }}>
          <p>{cancelling.doctor.name}, {when(cancelling)}.</p>
        </ConfirmSheet>
      )}
    </>
  );
}

const DAYS_AHEAD = 14;
const STEPS = ["Doctor", "Day and time", "Reason and sharing"] as const;

function BookingSheet({ onClose, onBooked }: { onClose: () => void; onBooked: () => void }) {
  const doctors = useLoad<DoctorCard[]>("/doctors");
  const [step, setStep] = useState(0);
  const [doctor, setDoctor] = useState<DoctorCard | null>(null);
  const [day, setDay] = useState(indiaDay(1));
  const [time, setTime] = useState("");
  const [reason, setReason] = useState("");
  const [share, setShare] = useState<boolean | null>(null);
  const slots = useLoad<string[]>(doctor ? `/doctors/${doctor.id}/slots?day=${day}` : null);
  const action = useAction();
  const toast = useToast();

  const next = () => {
    if (step === 0 && !doctor) return action.setError("Choose a doctor.");
    if (step === 1 && !time) return action.setError("Choose a time.");
    action.setError("");
    setStep(step + 1);
  };
  const book = () => action.run(async () => {
    if (!doctor) return;
    if (share === null) throw new Error("Choose whether to share your history.");
    try {
      await api("/appointments", { doctor_id: doctor.id, starts_at: `${day}T${time}`, reason, share });
    } catch (e) {
      slots.reload();
      throw e;
    }
    toast(`Booked with ${doctor.name}`);
    onBooked();
    onClose();
  });

  return (
    <Sheet title="Book an appointment" onClose={onClose} testId="booking-sheet" wide
      footer={<>
        {step > 0 && <Button onClick={() => { action.setError(""); setStep(step - 1); }}>Back</Button>}
        {step < 2 ? <Button variant="primary" onClick={next}>Next</Button> : <Button variant="primary" busy={action.busy} onClick={book}>Book appointment</Button>}
      </>}>
      <ol className="stepper" aria-label="Steps">
        {STEPS.map((s, i) => <li key={s} className={i === step ? "on" : i < step ? "done" : ""} aria-current={i === step ? "step" : undefined}><span>{i < step ? <Check aria-hidden /> : i + 1}</span>{s}</li>)}
      </ol>

      {step === 0 && (
        <fieldset className="options">
          <legend>Choose a doctor</legend>
          <LoadProblem message={doctors.error} retry={doctors.reload} />
          {doctors.loading && <Skeleton lines={3} />}
          {doctors.data?.map((d) => (
            <label key={d.id}>
              <input type="radio" name="doctor" checked={doctor?.id === d.id} onChange={() => { setDoctor(d); setTime(""); action.setError(""); }} />
              <span><b>{d.name}</b><small>{d.speciality}, {d.hospital}</small></span>
            </label>
          ))}
          {doctors.data?.length === 0 && <p className="muted">No doctors have joined yet.</p>}
        </fieldset>
      )}

      {step === 1 && doctor && <>
        <fieldset className="day-strip">
          <legend>Day</legend>
          <div>
            {Array.from({ length: DAYS_AHEAD }, (_, i) => indiaDay(i)).map((d) => (
              <label key={d}>
                <input type="radio" name="day" checked={day === d} onChange={() => { setDay(d); setTime(""); }} />
                <span aria-label={niceDay(d)}><small aria-hidden>{d === indiaDay() ? "Today" : weekday(d)}</small><b aria-hidden>{dayNumber(d)}</b><small aria-hidden>{monthName(d)}</small></span>
              </label>
            ))}
          </div>
        </fieldset>
        <fieldset className="slots">
          <legend>Time on {niceDay(day)}</legend>
          <LoadProblem message={slots.error} retry={slots.reload} />
          {slots.loading && <Skeleton lines={2} />}
          <div>
            {slots.data?.map((s) => (
              <label key={s}><input type="radio" name="time" checked={time === s} onChange={() => { setTime(s); action.setError(""); }} /><span>{niceTime(s)}</span></label>
            ))}
          </div>
          {slots.data?.length === 0 && <p className="muted">No free times on this day. Try another day.</p>}
        </fieldset>
      </>}

      {step === 2 && doctor && <>
        <p className="booking-summary"><CalendarDays aria-hidden /><span><b>{doctor.name}</b><br />{niceDay(day)}, {niceTime(time)}</span></p>
        <Field label="Why do you need the doctor?"><input value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} placeholder="Fever for three days" /></Field>
        <fieldset className="options">
          <legend>Can {doctor.name} read your medical history?</legend>
          <label>
            <input type="radio" name="share" checked={share === true} onChange={() => { setShare(true); action.setError(""); }} />
            <span><b>Yes, share it</b><small>From now until 24 hours after the appointment. You can stop it at any time.</small></span>
          </label>
          <label>
            <input type="radio" name="share" checked={share === false} onChange={() => { setShare(false); action.setError(""); }} />
            <span><b>Not now</b><small>You can share it later, or with an OTP at the hospital.</small></span>
          </label>
        </fieldset>
      </>}
      <Problem>{action.error}</Problem>
    </Sheet>
  );
}
