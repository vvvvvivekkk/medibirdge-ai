import { useState, type FormEvent } from "react";
import { api, type Fact } from "../api";
import { FactRow, Field, Problem } from "../ui";

type Task = "ask" | "explain" | "prepare";
type Answer = { title: string; found: boolean; answer: string; facts: Fact[] };

export function Ask({ ai }: { ai: boolean }) {
  const [q, setQ] = useState("");
  const [language, setLanguage] = useState("English");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [answers, setAnswers] = useState<Answer[]>([]);
  const send = async (task: Task, question: string, title: string) => {
    setBusy(true); setError("");
    try {
      const a = await api<Omit<Answer, "title">>("/patients/me/ask", { task, question, language });
      setAnswers([{ title, ...a }, ...answers]);
      setQ("");
    } catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  const quick = (task: Task, question: string, title: string) =>
    <button className="btn" disabled={busy} onClick={() => send(task, question, title)}>{title}</button>;
  return (
    <>
      <h1>Ask about your health record</h1>
      <p>{ai ? "AI answers from your papers and visits, and shows where each answer came from." : "AI is off on this server, so this is a simple search of your record."} It cannot diagnose you or change a medicine.</p>
      {ai && <Field label="Answer in"><select value={language} onChange={(e) => setLanguage(e.target.value)}><option>English</option><option value="Telugu">తెలుగు</option><option value="Hindi">हिन्दी</option></select></Field>}
      <form className="ask" onSubmit={(e: FormEvent) => { e.preventDefault(); send("ask", q, q); }}>
        <input aria-label="Your question" value={q} required minLength={3} maxLength={500} onChange={(e) => setQ(e.target.value)} placeholder="Type a question" />
        <button className="btn main" disabled={busy}>{busy ? "Looking…" : "Ask"}</button>
      </form>
      <div className="row">
        {quick("prepare", "", "What should I ask my doctor?")}
        {ai && quick("explain", "", "Explain my record simply")}
        {quick("ask", "Which allergies are recorded?", "My allergies")}
        {quick("ask", "What was the last HbA1c?", "My last HbA1c")}
      </div>
      <Problem>{error}</Problem>
      <div aria-live="polite" className="stack">
        {answers.map((a, i) => (
          <section className="panel" key={answers.length - i}><h2>{a.title}</h2><p className="lines">{a.answer}</p>
            {a.facts.map((f) => <FactRow key={f.id} fact={f} patientId={0} role="patient" />)}</section>
        ))}
      </div>
    </>
  );
}
