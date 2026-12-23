import { useEffect } from "react";
import { api, niceMoment, useLoad } from "./api";
import { Action } from "./ui";

type Request = { id: number; otp: string; doctor: string; hospital: string; expires_at: string };

/** Shown on top of every patient page when a hospital asks to open the record. */
export function Requests() {
  const { data, reload } = useLoad<Request[]>("/requests");
  useEffect(() => {
    const look = () => { if (!document.hidden) reload(); };
    const t = setInterval(look, 5000);
    document.addEventListener("visibilitychange", look);
    return () => { clearInterval(t); document.removeEventListener("visibilitychange", look); };
  }, [reload]);
  return (
    <div aria-live="assertive">
      {data?.map((r) => (
        <section className="request" key={r.id}>
          <h2>{r.hospital} wants to open your record</h2>
          <p>For {r.doctor}. Are you there now? Tell them this OTP:</p>
          <p className="code"><b>{r.otp.slice(0, 3)} {r.otp.slice(3)}</b>Works until {niceMoment(r.expires_at)}</p>
          <p>The doctor can then read your history for 24 hours. Never tell this OTP to anyone who phones you.</p>
          <Action run={() => api(`/requests/${r.id}/decline`, {}).then(reload)}>I did not ask for this</Action>
        </section>
      ))}
    </div>
  );
}
