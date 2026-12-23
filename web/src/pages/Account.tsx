import { Hourglass, LogOut } from "lucide-react";
import type { User } from "../types";
import { ActionButton, EmptyState, PageHeader } from "../components/ui";

/** The doctor's or receptionist's own account. */
export function Account({ user, onLogout }: { user: User; onLogout: () => Promise<void> }) {
  const row = (label: string, value?: string) => (value ? <div><dt>{label}</dt><dd>{value}</dd></div> : null);
  return (
    <div className="narrow">
      <PageHeader title="Account" />
      <section className="panel">
        <dl className="details">
          {row("Name", user.name)}
          {row("Email", user.email)}
          {row("Speciality", user.speciality)}
          {row("Hospital", user.hospital)}
          {row("Status", user.approved ? "Approved" : "Waiting for approval")}
        </dl>
      </section>
      <section className="panel"><ActionButton icon={LogOut} block run={onLogout}>Log out</ActionButton></section>
    </div>
  );
}

export function WaitingForApproval({ user }: { user: User }) {
  return (
    <div className="narrow">
      <section className="panel" data-testid="waiting">
        <EmptyState icon={Hourglass} title="Waiting for approval">
          We check every doctor and hospital before they can ask for a patient's record. Come back after we have approved you.
        </EmptyState>
        <p className="muted center">You registered as {user.name}{user.hospital && `, ${user.hospital}`}.</p>
      </section>
    </div>
  );
}
