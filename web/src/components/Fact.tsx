import { useState } from "react";
import { Link } from "react-router";
import { ChevronRight, CircleCheck, CircleDashed, MessageCircleWarning } from "lucide-react";
import { api, useAction } from "../api";
import { FACT_KIND, TRUST_LABEL, factDetail, niceDate } from "../format";
import type { Earlier, Fact, FactCheck, FactCorrection, Trust } from "../types";
import { Sheet } from "./Sheet";
import { useToast } from "./Toast";
import { Button, Field, Problem } from "./ui";

const TRUST_ICON = { verified: CircleCheck, unverified: CircleDashed, disputed: MessageCircleWarning } as const;
const TRUST_MEANING: Record<Trust, string> = {
  verified: "A doctor has looked at this and confirmed it.",
  unverified: "This was copied from a paper or typed in. A doctor has not checked it yet.",
  disputed: "The patient reported this as wrong. Doctors still see it until one of them corrects it.",
};

export function TrustMark({ trust, unclear }: { trust: Trust; unclear?: boolean }) {
  const Icon = TRUST_ICON[trust];
  return (
    <span className={`trust trust-${trust}`}>
      <Icon aria-hidden />
      <span>{TRUST_LABEL[trust]}{unclear && ", hard to read"}</span>
    </span>
  );
}

const numberOf = (value: string) => { const n = parseFloat(value); return Number.isFinite(n) ? n : null; };

/** A tiny line showing how a test value moved. The numbers are also written out for screen readers. */
export function Sparkline({ earlier, now }: { earlier: Earlier[]; now: string }) {
  const past = [...earlier].sort((a, b) => a.date.localeCompare(b.date));
  const values = [...past.map((e) => numberOf(e.value)), numberOf(now)];
  if (values.length < 2 || values.some((v) => v === null)) return null;
  const nums = values as number[];
  const min = Math.min(...nums), span = Math.max(...nums) - min || 1;
  const points = nums.map((v, i) => [4 + (i * 48) / (nums.length - 1), 20 - ((v - min) / span) * 16] as const);
  const last = points[points.length - 1]!;
  return (
    <span className="spark">
      <svg viewBox="0 0 56 24" aria-hidden="true">
        <polyline points={points.map((p) => p.join(",")).join(" ")} />
        {points.slice(0, -1).map(([x, y]) => <circle key={x} cx={x} cy={y} r="1.8" className="spark-past" />)}
        <circle cx={last[0]} cy={last[1]} r="3" />
      </svg>
      <span className="sr-only">Earlier: {past.map((e) => `${e.value} ${e.unit} on ${niceDate(e.date)}`).join("; ")}.</span>
    </span>
  );
}

type FactProps = { fact: Fact; patientId: number; role: "patient" | "doctor"; onChange?: () => void };

/** One medical fact. Tap it to see where it came from and to check it. */
export function FactRow(props: FactProps) {
  const { fact } = props;
  const [open, setOpen] = useState(false);
  const detail = factDetail(fact);
  return (
    <>
      <button type="button" className="fact" data-testid="fact" data-trust={fact.trust} onClick={() => setOpen(true)}>
        <span className="fact-text">
          <span className="fact-name">{fact.name}</span>
          {detail && <span className="fact-detail">{detail}</span>}
          <TrustMark trust={fact.trust} unclear={fact.unclear} />
        </span>
        {fact.type === "lab" && fact.earlier?.length ? <Sparkline earlier={fact.earlier} now={fact.detail.value ?? ""} /> : null}
        <ChevronRight className="fact-open" aria-hidden />
      </button>
      {open && <FactSheet {...props} onClose={() => setOpen(false)} />}
    </>
  );
}

type Mode = "view" | "correct" | "reject" | "dispute";

function FactSheet({ fact, patientId, role, onChange, onClose }: FactProps & { onClose: () => void }) {
  const [mode, setMode] = useState<Mode>("view");
  const [form, setForm] = useState<FactCorrection>({
    name: fact.name, dose: fact.detail.dose ?? "", frequency: fact.detail.frequency ?? "", value: fact.detail.value ?? "", unit: fact.detail.unit ?? "",
  });
  const action = useAction();
  const toast = useToast();
  const check = (kind: FactCheck, done: string, extra: Partial<FactCorrection> = {}) =>
    action.run(async () => {
      await api(`/patients/${patientId}/facts/check`, { ids: fact.ids ?? [fact.id], action: kind, ...extra });
      toast(done);
      onClose();
      onChange?.();
    });
  const input = (key: keyof FactCorrection, label: string) => (
    <Field label={label}><input value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} /></Field>
  );
  const sources = fact.sources ?? [fact.source];
  const detail = factDetail(fact);
  const cancel = <Button onClick={() => { setMode("view"); action.setError(""); }}>Cancel</Button>;

  const footer = !onChange ? undefined
    : mode === "correct" ? <>{cancel}<Button variant="primary" busy={action.busy} onClick={() => check("correct", "Correction saved", form)}>Save correction</Button></>
    : mode === "reject" ? <>{cancel}<Button variant="danger" busy={action.busy} onClick={() => check("reject", `${fact.name} removed from the record`)}>Yes, remove it</Button></>
    : mode === "dispute" ? <>{cancel}<Button variant="primary" busy={action.busy} onClick={() => check("dispute", "Doctors will see that you say this is wrong")}>Yes, tell doctors</Button></>
    : role === "doctor" ? <>
        <Button variant="danger-quiet" onClick={() => setMode("reject")}>Not true</Button>
        <Button onClick={() => setMode("correct")}>Correct it</Button>
        {fact.trust !== "verified" && <Button variant="primary" busy={action.busy} onClick={() => check("confirm", `${fact.name} marked as checked`)}>This is correct</Button>}
      </>
    : fact.trust !== "disputed" ? <Button onClick={() => setMode("dispute")}>This is wrong</Button>
    : undefined;

  return (
    <Sheet title={fact.name} onClose={onClose} footer={footer} testId="fact-sheet">
      <p className="sheet-kicker">{FACT_KIND[fact.type]}{detail && <> <b>{detail}</b></>}</p>
      <div className={`trust-box trust-box-${fact.trust}`}>
        <TrustMark trust={fact.trust} unclear={fact.unclear} />
        <p>{TRUST_MEANING[fact.trust]}</p>
      </div>
      {mode === "view" && (
        <dl className="facts-dl">
          <div><dt>From</dt><dd>{sources.map((s, i) => (
            <span key={i} className="source">{s.kind === "document" && s.id !== null ? <Link to={`/document/${s.id}`}>{s.label}</Link> : s.label}</span>
          ))}</dd></div>
          <div><dt>Date</dt><dd>{niceDate(fact.date)}{fact.stopped_on && `. Stopped on ${niceDate(fact.stopped_on)}`}</dd></div>
          {fact.quote && <div><dt>Written as</dt><dd><q className="quote">{fact.quote}</q></dd></div>}
          {fact.earlier?.length ? (
            <div><dt>Earlier</dt><dd><ul className="earlier">{fact.earlier.map((e) => <li key={e.date + e.value}><b>{e.value} {e.unit}</b> on {niceDate(e.date)}</li>)}</ul></dd></div>
          ) : null}
        </dl>
      )}
      {mode === "correct" && (
        <div className="stack">
          {input("name", "Name")}
          {fact.type === "medicine" && <div className="pair">{input("dose", "Dose")}{input("frequency", "How often")}</div>}
          {fact.type === "lab" && <div className="pair">{input("value", "Value")}{input("unit", "Unit")}</div>}
        </div>
      )}
      {mode === "reject" && <p className="confirm-text">Remove {fact.name} from the record? Use this only when the entry is not true for this patient.</p>}
      {mode === "dispute" && <p className="confirm-text">Tell doctors this is wrong? They will still see it until one of them corrects it.</p>}
      <Problem>{action.error}</Problem>
    </Sheet>
  );
}

export function FactList({ facts, empty, ...rest }: Omit<FactProps, "fact"> & { facts: Fact[]; empty?: string }) {
  if (!facts.length) return empty ? <p className="muted">{empty}</p> : null;
  return <ul className="fact-list">{facts.map((f) => <li key={f.id}><FactRow fact={f} {...rest} /></li>)}</ul>;
}
