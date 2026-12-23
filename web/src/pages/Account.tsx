import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { api, type User } from "../api";
import { Field, Logo, Problem } from "../ui";

type Props = { onDone: (u: User) => void };

function Form({ title, path, extra, button, children, after, onDone }: Props & {
  title: string; path: string; extra?: object; button: string; children: ReactNode; after: ReactNode;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const go = useNavigate();
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      const { user } = await api<{ user: User }>(path, { ...Object.fromEntries(new FormData(e.currentTarget)), ...extra });
      onDone(user);
      go("/", { replace: true });
    } catch (err) { setError((err as Error).message); setBusy(false); }
  };
  return (
    <main className="account">
      <Link to="/" className="home"><Logo /></Link>
      <form className="panel stack" onSubmit={submit}>
        <h1>{title}</h1>
        {children}
        <Problem>{error}</Problem>
        <button className="btn main" disabled={busy}>{busy ? "Please wait…" : button}</button>
        <p>{after}</p>
      </form>
    </main>
  );
}

export function Login({ onDone }: Props) {
  return (
    <Form title="Log in" path="/auth/login" button="Log in" onDone={onDone} after={<>New here? <Link to="/register">Create an account</Link></>}>
      <Field label="Email"><input name="email" type="email" autoComplete="email" required /></Field>
      <Field label="Password"><input name="password" type="password" autoComplete="current-password" required /></Field>
    </Form>
  );
}

export function Register({ onDone }: Props) {
  const [params] = useSearchParams();
  const [role, setRole] = useState(params.has("doctor") ? "doctor" : "patient");
  return (
    <Form title="Create an account" path="/auth/register" extra={{ role }} button="Create account" onDone={onDone} after={<>Already have one? <Link to="/login">Log in</Link></>}>
      <fieldset className="choice"><legend>I am a</legend>
        {["patient", "doctor", "staff"].map((r) => <label key={r}><input type="radio" checked={role === r} onChange={() => setRole(r)} />{{ patient: "Patient", doctor: "Doctor", staff: "Hospital reception" }[r]}</label>)}
      </fieldset>
      <Field label="Full name" hint={role === "patient" ? "Write it as it appears on your prescriptions" : undefined}><input name="name" autoComplete="name" required minLength={2} /></Field>
      <Field label="Email"><input name="email" type="email" autoComplete="email" required /></Field>
      <Field label="Password" hint="At least 8 characters"><input name="password" type="password" autoComplete="new-password" minLength={8} required /></Field>
      {role === "patient" ? <>
        <Field label="Phone number" hint="Hospitals can find you with it. You can also use your health ID."><input name="phone" type="tel" autoComplete="tel" /></Field>
        <Field label="Date of birth"><input name="dob" type="date" /></Field>
        <Field label="Sex"><select name="sex"><option value="">Prefer not to say</option><option>Female</option><option>Male</option><option>Other</option></select></Field>
      </> : role === "staff" ? (
        <Field label="Hospital" hint="Write it exactly as your doctors do. We check it before you can start."><input name="hospital" required /></Field>
      ) : <>
        <Field label="Speciality"><input name="speciality" required placeholder="General physician" /></Field>
        <Field label="Hospital or clinic"><input name="hospital" required /></Field>
        <Field label="Medical registration number" hint="We check this before you can see any patient"><input name="reg_no" required /></Field>
      </>}
    </Form>
  );
}
