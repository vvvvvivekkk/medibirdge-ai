import { useState } from "react";
import { api, niceMoment, useLoad } from "../api";
import { Action, Problem } from "../ui";

type Consent = { id: number; doctor: string; hospital: string; expires_at: string; for: string };
type Log = { id: number; who: string; action: string; at: string };

export function Sharing() {
  const consents = useLoad<Consent[]>("/consents");
  const log = useLoad<Log[]>("/access-log");
  const [code, setCode] = useState<{ code: string; expires_at: string } | null>(null);
  return (
    <>
      <h1>Who can see your record</h1>
      <Problem>{consents.error}</Problem>
      {consents.data?.length === 0 && <p>Nobody else can open your record right now.</p>}
      {consents.data?.map((c) => (
        <div className="panel" key={c.id}>
          <h3>{c.doctor}</h3><p>{c.hospital}. Until {niceMoment(c.expires_at)}.</p>
          <Action kind="danger" confirm={`Stop ${c.doctor} from opening your record?`} run={() => api(`/consents/${c.id}/revoke`, {}).then(() => { consents.reload(); log.reload(); })}>Stop access</Action>
        </div>
      ))}
      <div className="panel">
        <h2>At the hospital without an appointment?</h2>
        <p>Make a code and show it to the doctor. It works once, for 10 minutes. The doctor can then open your record for 24 hours.</p>
        {code && <p className="code" aria-live="polite"><b>{code.code.slice(0, 3)} {code.code.slice(3)}</b>Use it before {niceMoment(code.expires_at)}</p>}
        <Action kind="main" run={async () => setCode(await api("/share-codes", {}))}>{code ? "Make a new code" : "Make a code"}</Action>
      </div>
      <h2>What has happened to your record</h2>
      <Problem>{log.error}</Problem>
      <ul className="plain">{log.data?.map((l) => <li key={l.id}><b>{l.who}</b> {l.action.charAt(0).toLowerCase() + l.action.slice(1)} <span className="quiet">{niceMoment(l.at)}</span></li>)}</ul>
    </>
  );
}
