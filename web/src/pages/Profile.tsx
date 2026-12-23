import { useState, type FormEvent } from "react";
import { Download, LogOut, PencilLine } from "lucide-react";
import { api, download, useAction } from "../api";
import { niceDate, showHealthId } from "../format";
import type { User } from "../types";
import { Sheet } from "../components/Sheet";
import { useToast } from "../components/Toast";
import { ActionButton, Button, Field, PageHeader, Problem } from "../components/ui";

const FOOD: Record<string, string> = { vegetarian: "Vegetarian", eggs: "Vegetarian and eggs", "non-vegetarian": "Non-vegetarian" };
const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

export function Profile({ user, setUser, onLogout }: { user: User; setUser: (u: User) => void; onLogout: () => Promise<void> }) {
  const [editing, setEditing] = useState(false);
  const toast = useToast();
  const row = (label: string, value?: string) => <div><dt>{label}</dt><dd className={value ? undefined : "muted"}>{value || "Not added"}</dd></div>;
  return (
    <div className="narrow">
      <PageHeader title="Profile" lead="Doctors see these details at the top of your summary." />
      <section className="panel" aria-labelledby="details-title">
        <div className="panel-head">
          <h2 id="details-title">Your details</h2>
          <Button small icon={PencilLine} onClick={() => setEditing(true)}>Edit your details</Button>
        </div>
        <dl className="details" data-testid="details">
          {row("Name", user.name)}
          {row("Health ID", showHealthId(user.health_id))}
          {row("Email", user.email)}
          {row("Phone number", user.phone)}
          {row("Date of birth", user.dob && niceDate(user.dob))}
          {row("Sex", user.sex)}
          {row("Blood group", user.blood_group)}
          {row("Food you eat", FOOD[user.food ?? ""])}
          {row("Emergency contact", user.emergency_contact)}
        </dl>
      </section>
      <section className="panel" aria-labelledby="data-title">
        <h2 id="data-title">Your data</h2>
        <p>Download everything MediBridge holds about you in one file: your details, every entry in your record, your papers' names, visits, appointments, who you shared with, reminders and the access log.</p>
        <ActionButton icon={Download} run={async () => { await download("/me/export", "medibridge-my-data.json"); toast("Your data was downloaded"); }}>Download my data</ActionButton>
        <p className="muted">The file contains medical details. Keep it somewhere private.</p>
      </section>
      <section className="panel">
        <ActionButton icon={LogOut} block run={onLogout}>Log out</ActionButton>
      </section>
      {editing && <EditDetails user={user} onClose={() => setEditing(false)} onSaved={(u) => { setUser(u); toast("Details saved"); }} />}
    </div>
  );
}

function EditDetails({ user, onClose, onSaved }: { user: User; onClose: () => void; onSaved: (u: User) => void }) {
  const action = useAction();
  const save = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const fields = Object.fromEntries(new FormData(e.currentTarget));
    void action.run(async () => { onSaved(await api<User>("/me", fields, "PATCH")); onClose(); });
  };
  return (
    <Sheet title="Your details" onClose={onClose} testId="details-sheet"
      footer={<><Button onClick={onClose}>Cancel</Button><Button type="submit" form="details-form" variant="primary" busy={action.busy}>Save details</Button></>}>
      <form id="details-form" className="stack" onSubmit={save}>
        <Field label="Phone number" hint="Hospitals can find you with it"><input name="phone" type="tel" autoComplete="tel" defaultValue={user.phone} /></Field>
        <div className="pair">
          <Field label="Date of birth"><input name="dob" type="date" defaultValue={user.dob} /></Field>
          <Field label="Sex"><select name="sex" defaultValue={user.sex}><option value="">Prefer not to say</option><option>Female</option><option>Male</option><option>Other</option></select></Field>
        </div>
        <div className="pair">
          <Field label="Blood group"><select name="blood_group" defaultValue={user.blood_group}><option value="">Not known</option>{BLOOD_GROUPS.map((g) => <option key={g}>{g}</option>)}</select></Field>
          <Field label="Food you eat"><select name="food" defaultValue={user.food}><option value="">Not chosen</option>{Object.entries(FOOD).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
        </div>
        <Field label="Emergency contact" hint="Name and phone number"><input name="emergency_contact" defaultValue={user.emergency_contact} maxLength={120} /></Field>
        <Problem>{action.error}</Problem>
      </form>
    </Sheet>
  );
}
