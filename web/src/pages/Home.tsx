import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { api, niceDay, niceTime, useLoad, type Appointment, type Brief, type User } from "../api";
import { BriefSheet } from "../Brief";
import { Field, Loading, Problem } from "../ui";
import { HealthCard } from "./Sharing";

export function Home({ user, setUser }: { user: User; setUser: (u: User) => void }) {
  const { data: brief, error, reload } = useLoad<Brief>("/patients/me/brief");
  const { data: appts } = useLoad<Appointment[]>("/appointments");
  const [editing, setEditing] = useState(false);
  const [problem, setProblem] = useState("");
  const next = appts?.find((a) => a.status === "booked");
  if (error) return <Problem>{error}</Problem>;
  if (!brief) return <Loading />;

  const save = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    try {
      setUser(await api<User>("/me", Object.fromEntries(new FormData(e.currentTarget)), "PATCH"));
      setProblem(""); setEditing(false); reload();
    } catch (err) { setProblem((err as Error).message); }
  };
  return (
    <>
      <HealthCard user={user} />
      {next && (
        <p className="next">Next appointment: <b>{next.doctor.name}</b>, {niceDay(next.starts_at.slice(0, 10))} at {niceTime(next.starts_at.slice(11))}.{" "}
          {next.shared ? "They can read this page." : <>They <b>cannot</b> read this page yet. <Link to="/appointments">Share it</Link></>}</p>
      )}
      {brief.total === 0 && (
        <div className="panel"><h2>Start with one paper</h2><p>Add a recent prescription or discharge summary. Your summary will fill in from it.</p><Link className="btn main" to="/records">Add a paper</Link></div>
      )}
      <BriefSheet brief={brief} role="patient" reload={reload} />
      {editing ? (
        <form className="panel stack" onSubmit={save}>
          <h2>Your details</h2>
          <Field label="Phone number"><input name="phone" type="tel" defaultValue={user.phone} /></Field>
          <Field label="Date of birth"><input name="dob" type="date" defaultValue={user.dob} /></Field>
          <Field label="Sex"><select name="sex" defaultValue={user.sex}><option value="">Prefer not to say</option><option>Female</option><option>Male</option><option>Other</option></select></Field>
          <Field label="Blood group"><select name="blood_group" defaultValue={user.blood_group}><option value="">Not known</option>{["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"].map((g) => <option key={g}>{g}</option>)}</select></Field>
          <Field label="Food you eat"><select name="food" defaultValue={user.food}><option value="">Not chosen</option><option value="vegetarian">Vegetarian</option><option value="eggs">Vegetarian and eggs</option><option value="non-vegetarian">Non-vegetarian</option></select></Field>
          <Field label="Emergency contact" hint="Name and phone number"><input name="emergency_contact" defaultValue={user.emergency_contact} maxLength={120} /></Field>
          <Problem>{problem}</Problem>
          <div className="row"><button className="btn main">Save</button><button type="button" className="btn" onClick={() => setEditing(false)}>Cancel</button></div>
        </form>
      ) : <button className="btn" onClick={() => setEditing(true)}>Edit your details</button>}
    </>
  );
}
