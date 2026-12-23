import { useEffect, useState } from "react";
import { KeyRound, PhoneOff } from "lucide-react";
import { api, useAction, useLoad, usePolling } from "../api";
import { clockTime } from "../format";
import type { OtpRequest } from "../types";
import { Sheet } from "./Sheet";
import { useToast } from "./Toast";
import { Button, Problem } from "./ui";

const spoken = (otp: string) => otp.split("").join(" ");

export function OtpDigits({ otp }: { otp: string }) {
  return (
    <span className="otp-digits" data-testid="otp-code" data-otp={otp} role="img" aria-label={`OTP ${spoken(otp)}`}>
      {otp.split("").map((d, i) => <span key={i} aria-hidden>{d}</span>)}
    </span>
  );
}

/**
 * The most important interruption in the app. When a hospital asks to open the record, the OTP
 * opens over whatever the patient is doing, and a bar stays at the top of every screen until it ends.
 */
export function OtpRequests() {
  const { data, reload } = useLoad<OtpRequest[]>("/requests");
  const [hidden, setHidden] = useState<number[]>([]);
  const action = useAction();
  const toast = useToast();
  usePolling(reload, 5000);
  const requests = data ?? [];
  const showing = requests.find((r) => !hidden.includes(r.id));
  useEffect(() => { if (showing && navigator.vibrate) navigator.vibrate(200); }, [showing?.id]);

  const decline = (r: OtpRequest) => action.run(async () => {
    await api(`/requests/${r.id}/decline`, {});
    toast("Request refused. Nobody can use that OTP now.");
    reload();
  });

  return (
    <div aria-live="assertive">
      {requests.map((r) => (
        <section className="otp-bar" key={r.id} data-testid="otp-bar" aria-label={`${r.hospital} wants to open your record`}>
          <KeyRound aria-hidden />
          <p><b>{r.hospital}</b> wants to open your record. OTP <span className="otp-inline" aria-hidden>{r.otp.slice(0, 3)} {r.otp.slice(3)}</span><span className="sr-only">{spoken(r.otp)}</span></p>
          <Button small onClick={() => setHidden(hidden.filter((id) => id !== r.id))}>Show</Button>
        </section>
      ))}
      {showing && (
        <Sheet title={`${showing.hospital} wants to open your record`} tone="request" testId="otp-sheet" onClose={() => setHidden([...hidden, showing.id])}
          footer={<>
            <Button variant="danger-quiet" icon={PhoneOff} busy={action.busy} onClick={() => decline(showing)}>I did not ask for this</Button>
            <Button variant="primary" onClick={() => setHidden([...hidden, showing.id])}>Hide for now</Button>
          </>}>
          <p>For <b>{showing.doctor}</b>. Are you at the hospital now? Tell the reception this OTP:</p>
          <div className="otp-box">
            <OtpDigits otp={showing.otp} />
            <p>Works until {clockTime(showing.expires_at)}</p>
          </div>
          <p>The doctor can then read your history for 24 hours. You can stop it at any time.</p>
          <p className="otp-warning"><PhoneOff aria-hidden /><span><b>Never tell this OTP to anyone who phones you.</b> Only say it to hospital staff in front of you.</span></p>
          <Problem>{action.error}</Problem>
        </Sheet>
      )}
    </div>
  );
}
