import { Link } from "react-router";
import { api, niceMoment, useLoad, type User } from "../api";
import { Action, Problem } from "../ui";

type Consent = { id: number; doctor: string; hospital: string; expires_at: string };
type Log = { id: number; who: string; action: string; at: string };

export const showId = (id = "") => id.replace(/(\d{4})(?=\d)/g, "$1 ");

export function HealthCard({ user }: { user: User }) {
  return <section className="card"><p>Your health ID</p><b>{showId(user.health_id)}</b><p>{user.name}</p></section>;
}

export function Sharing({ user }: { user: User }) {
  const consents = useLoad<Consent[]>("/consents");
  const log = useLoad<Log[]>("/access-log");
  return (
    <>
      <h1>At the hospital</h1>
      <HealthCard user={user} />
      <div className="panel">
        <ol className="how"><li>Tell the reception your health ID{user.phone ? " or phone number" : ""}.</li><li>An OTP appears on this phone.</li><li>Tell them the OTP. Your doctor can then see your history.</li></ol>
        <p>Going later? You can also <Link to="/appointments">book a doctor</Link> and share your history before you arrive.</p>
      </div>
      <h2>Who can see your record now</h2>
      <Problem>{consents.error}</Problem>
      {consents.data?.length === 0 && <p>Nobody except you.</p>}
      {consents.data?.map((c) => (
        <div className="panel" key={c.id}>
          <h3>{c.doctor}</h3><p>{c.hospital}. Until {niceMoment(c.expires_at)}.</p>
          <Action kind="danger" confirm={`Stop ${c.doctor} from opening your record?`} run={() => api(`/consents/${c.id}/revoke`, {}).then(() => { consents.reload(); log.reload(); })}>Stop access</Action>
        </div>
      ))}
      <h2>What has happened to your record</h2>
      <Problem>{log.error}</Problem>
      <ul className="plain">{log.data?.map((l) => <li key={l.id}><b>{l.who}</b> {l.action.charAt(0).toLowerCase() + l.action.slice(1)} <span className="quiet">{niceMoment(l.at)}</span></li>)}</ul>
    </>
  );
}
