import { useState } from "react";
import { Link } from "react-router";
import { CalendarDays, LockKeyhole, ShieldCheck } from "lucide-react";
import { api, useLoad } from "../api";
import { lowerFirst, niceMoment } from "../format";
import type { Consent, LogEntry, User } from "../types";
import { ConfirmSheet } from "../components/ConfirmSheet";
import { HealthCard } from "../components/HealthCard";
import { useToast } from "../components/Toast";
import { Button, EmptyState, LoadProblem, PageHeader, Skeleton, buttonClass } from "../components/ui";

export function HospitalPage({ user }: { user: User }) {
  const consents = useLoad<Consent[]>("/consents");
  const log = useLoad<LogEntry[]>("/access-log");
  const [stopping, setStopping] = useState<Consent | null>(null);
  const [allLog, setAllLog] = useState(false);
  const toast = useToast();
  const entries = allLog ? log.data : log.data?.slice(0, 8);
  return (
    <>
      <PageHeader title="At the hospital" lead="You decide who opens your record, and you can see everyone who did." />
      <div className="hospital">
        <div className="hospital-side">
          <HealthCard user={user} />
          <section className="panel" aria-labelledby="how-title">
            <h2 id="how-title">How it works</h2>
            <ol className="steps">
              <li>Tell the reception your health ID{user.phone ? " or phone number" : ""}.</li>
              <li>An OTP appears on this phone.</li>
              <li>Tell them the OTP. Your doctor can then see your history for 24 hours.</li>
            </ol>
            <p className="muted">Going later? Book a doctor and share your history before you arrive.</p>
            <Link className={buttonClass("secondary", true)} to="/appointments"><CalendarDays aria-hidden /><span>Book a doctor</span></Link>
          </section>
        </div>
        <div className="hospital-main">
          <section className="panel" aria-labelledby="who-title">
            <h2 id="who-title">Who can see your record now</h2>
            <LoadProblem message={consents.error} retry={consents.reload} />
            {consents.loading && <Skeleton lines={2} />}
            {consents.data?.length === 0 && <EmptyState icon={LockKeyhole} title="Nobody except you">A doctor can open your record only after you tell the hospital an OTP, or share it when you book.</EmptyState>}
            <ul className="rows" data-testid="consents">
              {consents.data?.map((c) => (
                <li key={c.id}>
                  <span className="row-icon"><ShieldCheck aria-hidden /></span>
                  <div><p><b>{c.doctor}</b></p><p className="muted">{c.hospital}. Until {niceMoment(c.expires_at)}.</p></div>
                  <Button small variant="danger-quiet" onClick={() => setStopping(c)}>Stop access</Button>
                </li>
              ))}
            </ul>
          </section>
          <section className="panel" aria-labelledby="log-title">
            <h2 id="log-title">What has happened to your record</h2>
            <LoadProblem message={log.error} retry={log.reload} />
            {log.loading && <Skeleton lines={4} />}
            {log.data?.length === 0 && <p className="muted">Nothing yet. Every time someone opens your record, it is written here.</p>}
            <ol className="log" data-testid="access-log">
              {entries?.map((l) => <li key={l.id}><p><b>{l.who}</b> {lowerFirst(l.action)}</p><time dateTime={l.at}>{niceMoment(l.at)}</time></li>)}
            </ol>
            {!allLog && (log.data?.length ?? 0) > 8 && <Button variant="ghost" onClick={() => setAllLog(true)}>Show all {log.data?.length}</Button>}
          </section>
        </div>
      </div>
      {stopping && (
        <ConfirmSheet title="Stop access?" confirm="Stop access" danger onClose={() => setStopping(null)}
          run={async () => { await api(`/consents/${stopping.id}/revoke`, {}); toast(`${stopping.doctor} can no longer open your record`); consents.reload(); log.reload(); }}>
          <p>Stop {stopping.doctor} from opening your record? They will need a new OTP from you to open it again.</p>
        </ConfirmSheet>
      )}
    </>
  );
}
