import { useState, type FormEvent } from "react";
import { Search, SearchX } from "lucide-react";
import { api, useAction } from "../api";
import type { AskAnswer, AskTask } from "../types";
import { FactList } from "../components/Fact";
import { Button, Field, Notice, PageHeader, Problem } from "../components/ui";

type Answer = AskAnswer & { key: number; title: string; lang: string };
type Language = "English" | "Telugu" | "Hindi";

export function Ask({ ai }: { ai: boolean }) {
  const [q, setQ] = useState("");
  const [language, setLanguage] = useState<Language>("English");
  const [answers, setAnswers] = useState<Answer[]>([]);
  const action = useAction();
  const send = (task: AskTask, question: string, title: string) => action.run(async () => {
    const a = await api<AskAnswer>("/patients/me/ask", { task, question, language });
    setAnswers((list) => [{ ...a, title, key: list.length + 1, lang: { English: "en", Telugu: "te", Hindi: "hi" }[language] }, ...list]);
    setQ("");
  });
  const quick = (task: AskTask, question: string, title: string) => (
    <li><button type="button" className="chip" disabled={action.busy} onClick={() => send(task, question, title)}>{title}</button></li>
  );
  return (
    <div className="narrow">
      <PageHeader title="Ask about your health record"
        lead={<>{ai ? "AI answers from your papers and visits, and shows where each answer came from." : "This is a simple search of your record."} It cannot diagnose you or change a medicine.</>} />
      <section className="panel">
        <form className="ask" onSubmit={(e: FormEvent) => { e.preventDefault(); void send("ask", q, q); }}>
          <label className="sr-only" htmlFor="question">Your question</label>
          <input id="question" value={q} required minLength={3} maxLength={500} onChange={(e) => setQ(e.target.value)} placeholder="Type a question" enterKeyHint="search" />
          <Button type="submit" variant="primary" icon={Search} busy={action.busy}>Ask</Button>
        </form>
        <ul className="chips" aria-label="Quick questions">
          {quick("prepare", "", "What should I ask my doctor?")}
          {ai && quick("explain", "", "Explain my record simply")}
          {quick("ask", "Which allergies are recorded?", "My allergies")}
          {quick("ask", "What was the last HbA1c?", "My last sugar test (HbA1c)")}
        </ul>
        {ai && (
          <Field label="Answer in">
            <select value={language} onChange={(e) => setLanguage(e.target.value as Language)}>
              <option>English</option><option value="Telugu" lang="te">తెలుగు</option><option value="Hindi" lang="hi">हिन्दी</option>
            </select>
          </Field>
        )}
        <Problem>{action.error}</Problem>
      </section>
      <div aria-live="polite" className="answers">
        {action.busy && <section className="panel answer" role="status"><p className="muted">Looking in your record…</p><span className="progress-bar" /></section>}
        {answers.map((a) => (
          <section className="panel answer" key={a.key} data-testid="answer">
            <h2>{a.title}</h2>
            {!a.found && <p className="answer-none"><SearchX aria-hidden />Nothing in your record matches this.</p>}
            <p className="lines" lang={a.lang}>{a.answer}</p>
            {a.facts.length > 0 && <>
              <h3>From your record</h3>
              <FactList facts={a.facts} patientId={0} role="patient" />
            </>}
          </section>
        ))}
        {answers.length > 0 && <Notice>These answers come only from what is stored in MediBridge. For anything about your health, ask your doctor.</Notice>}
      </div>
    </div>
  );
}
