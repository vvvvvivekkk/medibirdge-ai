import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { KeyRound, ShieldAlert, UserCheck } from "lucide-react";
import { signIn, useAction } from "../api";
import type { Role, User } from "../types";
import { Button, Field, Logo, Problem } from "../components/ui";

type Props = { onDone: (u: User) => void };

function AuthPage({ title, lead, path, extra, button, children, after, onDone }: Props & {
  title: string; lead: string; path: "/auth/login" | "/auth/register"; extra?: Record<string, unknown>; button: string; children: ReactNode; after: ReactNode;
}) {
  const action = useAction();
  const go = useNavigate();
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const fields = Object.fromEntries(new FormData(e.currentTarget));
    void action.run(async () => {
      onDone(await signIn(path, { ...fields, ...extra }));
      go("/", { replace: true });
    });
  };
  return (
    <div className="auth">
      <aside className="auth-side">
        <Link to="/"><Logo /></Link>
        <div>
          <p className="auth-side-title">One medical history for every hospital visit.</p>
          <ul>
            <li><ShieldAlert aria-hidden />Allergies are shown first, to every doctor.</li>
            <li><KeyRound aria-hidden />Nobody opens a record without the patient's OTP.</li>
            <li><UserCheck aria-hidden />Every entry says whether a doctor has checked it.</li>
          </ul>
        </div>
        <p className="auth-side-foot">A student prototype with imaginary data.</p>
      </aside>
      <main className="auth-main">
        <Link to="/" className="auth-logo"><Logo /></Link>
        <form className="auth-form stack" onSubmit={submit}>
          <div>
            <h1>{title}</h1>
            <p className="lead">{lead}</p>
          </div>
          {children}
          <Problem>{action.error}</Problem>
          <Button type="submit" variant="primary" busy={action.busy} block>{button}</Button>
          <p className="auth-after">{after}</p>
        </form>
      </main>
    </div>
  );
}

export function Login({ onDone }: Props) {
  return (
    <AuthPage title="Log in" lead="Welcome back." path="/auth/login" button="Log in" onDone={onDone} after={<>New here? <Link to="/register">Create an account</Link></>}>
      <Field label="Email"><input name="email" type="email" autoComplete="email" required /></Field>
      <Field label="Password"><input name="password" type="password" autoComplete="current-password" required /></Field>
    </AuthPage>
  );
}

const ROLES: [Role, string, string][] = [
  ["patient", "Patient", "Keep your own record"],
  ["doctor", "Doctor", "See patients who share with you"],
  ["staff", "Hospital reception", "Open records with an OTP"],
];

export function Register({ onDone }: Props) {
  const [params] = useSearchParams();
  const [role, setRole] = useState<Role>(params.has("doctor") ? "doctor" : "patient");
  return (
    <AuthPage title="Create an account" lead="It takes about a minute." path="/auth/register" extra={{ role }} button="Create account" onDone={onDone}
      after={<>Already have one? <Link to="/login">Log in</Link></>}>
      <fieldset className="choice-cards">
        <legend>I am a</legend>
        {ROLES.map(([key, label, hint]) => (
          <label key={key}>
            <input type="radio" name="role" value={key} checked={role === key} onChange={() => setRole(key)} />
            <span><b>{label}</b><small>{hint}</small></span>
          </label>
        ))}
      </fieldset>
      <Field label="Full name" hint={role === "patient" ? "Write it as it appears on your prescriptions" : undefined}><input name="name" autoComplete="name" required minLength={2} /></Field>
      <Field label="Email"><input name="email" type="email" autoComplete="email" required /></Field>
      <Field label="Password" hint="At least 8 characters"><input name="password" type="password" autoComplete="new-password" minLength={8} required /></Field>
      {role === "patient" ? <>
        <Field label="Phone number (optional)" hint="Hospitals can find you with it. You can also use your health ID."><input name="phone" type="tel" autoComplete="tel" /></Field>
        <div className="pair">
          <Field label="Date of birth (optional)"><input name="dob" type="date" /></Field>
          <Field label="Sex"><select name="sex"><option value="">Prefer not to say</option><option>Female</option><option>Male</option><option>Other</option></select></Field>
        </div>
      </> : role === "staff" ? (
        <Field label="Hospital" hint="Write it exactly as your doctors do. We check it before you can start."><input name="hospital" required /></Field>
      ) : <>
        <Field label="Speciality"><input name="speciality" required placeholder="General physician" /></Field>
        <Field label="Hospital or clinic"><input name="hospital" required /></Field>
        <Field label="Medical registration number" hint="We check this before you can see any patient"><input name="reg_no" required /></Field>
      </>}
    </AuthPage>
  );
}
