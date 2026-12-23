import { useState } from "react";
import { api, indiaDay, niceDay, niceTime, useLoad, type Appointment } from "../api";
import { Action, Field, Loading, Problem } from "../ui";

type Doctor = { id: number; name: string; speciality: string; hospital: string };

export function Appointments() {
  const { data, error, reload } = useLoad<Appointment[]>("/appointments");
  const [booking, setBooking] = useState(false);
  if (error) return <Problem>{error}</Problem>;
  if (!data) return <Loading />;
  const coming = data.filter((a) => a.status === "booked");
  const past = data.filter((a) => a.status !== "booked").reverse();
  return (
    <>
      <h1>Doctors and appointments</h1>
      {booking ? <Book onClose={() => { setBooking(false); reload(); }} /> : <button className="btn main" onClick={() => setBooking(true)}>Book an appointment</button>}
      <h2>Coming up</h2>
      {!coming.length && <p className="quiet">No appointments booked.</p>}
      {coming.map((a) => (
        <div className="panel" key={a.id}>
          <h3>{a.doctor.name}</h3>
          <p>{a.doctor.speciality}, {a.doctor.hospital}</p>
          <p><b>{niceDay(a.starts_at.slice(0, 10))}, {niceTime(a.starts_at.slice(11))}</b>{a.reason && ` for ${a.reason.toLowerCase()}`}</p>
          <p className={a.shared ? "yes" : "notice"}>{a.shared ? "This doctor can read your history before you arrive." : "This doctor cannot see your history yet."}</p>
          <div className="row">
            {!a.shared && <Action kind="main" run={() => api(`/appointments/${a.id}/share`, {}).then(reload)}>Share my history</Action>}
            <Action run={() => api(`/appointments/${a.id}/cancel`, {}).then(reload)} confirm="Cancel this appointment?">Cancel appointment</Action>
          </div>
        </div>
      ))}
      {past.length > 0 && <><h2>Earlier</h2><ul className="plain">{past.map((a) => <li key={a.id}><b>{a.doctor.name}</b>, {niceDay(a.starts_at.slice(0, 10))} <span className="quiet">{a.status}</span></li>)}</ul></>}
    </>
  );
}

function Book({ onClose }: { onClose: () => void }) {
  const { data: doctors, error } = useLoad<Doctor[]>("/doctors");
  const [doctor, setDoctor] = useState<Doctor | null>(null);
  const [day, setDay] = useState(indiaDay(1));
  const [time, setTime] = useState("");
  const [reason, setReason] = useState("");
  const [share, setShare] = useState<boolean | null>(null);
  const { data: slots, reload } = useLoad<string[]>(doctor && day ? `/doctors/${doctor.id}/slots?day=${day}` : null);
  return (
    <div className="panel stack">
      <h2>Book an appointment</h2>
      <Problem>{error}</Problem>
      <fieldset className="options"><legend>Choose a doctor</legend>
        {doctors?.map((d) => <label key={d.id}><input type="radio" name="doctor" checked={doctor?.id === d.id} onChange={() => { setDoctor(d); setTime(""); }} />
          <span><b>{d.name}</b><br />{d.speciality}, {d.hospital}</span></label>)}
        {doctors?.length === 0 && <p>No doctors have joined yet.</p>}
      </fieldset>
      {doctor && <>
        <Field label="Day"><input type="date" value={day} min={indiaDay()} max={indiaDay(60)} onChange={(e) => { setDay(e.target.value); setTime(""); }} /></Field>
        <fieldset className="times"><legend>Time</legend>
          {slots?.map((s) => <label key={s}><input type="radio" name="time" checked={time === s} onChange={() => setTime(s)} /><span>{niceTime(s)}</span></label>)}
          {slots?.length === 0 && <p>No free times on this day. Try another day.</p>}
        </fieldset>
        <Field label="Why do you need the doctor?"><input value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} placeholder="Fever for three days" /></Field>
        <fieldset className="options"><legend>Can {doctor.name} read your medical history?</legend>
          <label><input type="radio" name="share" checked={share === true} onChange={() => setShare(true)} /><span><b>Yes, share it</b><br />From now until 24 hours after the appointment. You can stop it at any time.</span></label>
          <label><input type="radio" name="share" checked={share === false} onChange={() => setShare(false)} /><span><b>Not now</b><br />You can share it later, or with an OTP at the hospital.</span></label>
        </fieldset>
      </>}
      <div className="row">
        {doctor && <Action kind="main" run={async () => {
          if (!time) throw new Error("Choose a time.");
          if (share === null) throw new Error("Choose whether to share your history.");
          try { await api("/appointments", { doctor_id: doctor.id, starts_at: `${day}T${time}`, reason, share }); } catch (e) { reload(); throw e; }
          onClose();
        }}>Book</Action>}
        <button className="btn" onClick={onClose}>Close</button>
      </div>
    </div>
  );
}
