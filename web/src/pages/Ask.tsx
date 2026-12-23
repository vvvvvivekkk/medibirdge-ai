import { useState, type FormEvent } from "react";
import { api, type Fact } from "../api";
import { FactRow, Problem } from "../ui";

type Answer = { question: string; found: boolean; answer: string; facts: Fact[] };
const EXAMPLES = ["What was the last HbA1c?", "Which allergies are recorded?", "Which medicines are in the record?"];

export function Ask({ patientId, ai }: { patientId: number | "me"; ai: boolean }) {
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [answers, setAnswers] = useState<Answer[]>([]);
  const ask = async (question: string) => {
    if (question.trim().length < 3) return;
    setBusy(true); setError("");
    try {
      const a = await api<Omit<Answer, "question">>(`/patients/${patientId}/ask`, { question });
      setAnswers([{ question, ...a }, ...answers]);
      setQ("");
    } catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  return (
    <>
      <h1>Ask the record</h1>
      <p>{ai ? "AI answers from the papers and visits in this record, and shows where each answer came from." : "The AI helper is off on this server, so this is a simple search of the record."} For medical advice, ask your doctor.</p>
      <form className="ask" onSubmit={(e: FormEvent) => { e.preventDefault(); ask(q); }}>
        <input aria-label="Your question" value={q} maxLength={500} onChange={(e) => setQ(e.target.value)} placeholder="Type a question" />
        <button className="btn main" disabled={busy}>{busy ? "Looking…" : "Ask"}</button>
      </form>
      {!answers.length && <div className="row">{EXAMPLES.map((x) => <button key={x} className="btn" disabled={busy} onClick={() => ask(x)}>{x}</button>)}</div>}
      <Problem>{error}</Problem>
      <div aria-live="polite">
        {answers.map((a, i) => (
          <section className="panel" key={answers.length - i}><h2>{a.question}</h2><p>{a.answer}</p>
            {a.facts.map((f) => <FactRow key={f.id} fact={f} patientId={0} role="patient" />)}</section>
        ))}
      </div>
    </>
  );
}
