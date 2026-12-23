import { useState, type ChangeEvent, type FormEvent } from "react";
import { BadgeCheck, CircleHelp, CircleSlash, ExternalLink, FileText, FileWarning, Search, Trash2, Upload } from "lucide-react";
import { api, messageOf, useAction, useLoad } from "../api";
import { niceDate, niceMoment } from "../format";
import type { Policy, PolicyAnswer, SchemeFit, SchemeResult, User } from "../types";
import { ConfirmSheet } from "../components/ConfirmSheet";
import { useToast } from "../components/Toast";
import { Button, EmptyState, Field, LoadProblem, Notice, PageHeader, Problem, Segmented, Skeleton } from "../components/ui";

const STATES = [
  "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand",
  "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan",
  "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
  "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
];
const TABS = [["schemes", "Government schemes"], ["insurance", "My insurance policy"]] as const;
type Tab = (typeof TABS)[number][0];

export function Coverage({ user }: { user: User }) {
  const [tab, setTab] = useState<Tab>("schemes");
  return (
    <div className="narrow">
      <PageHeader title="Coverage" lead="Help with paying for treatment. We can point you to the right place, but we cannot decide for the government or your insurer." />
      <Segmented label="Kind of coverage" value={tab} options={TABS} onChange={setTab} />
      {tab === "schemes" ? <Schemes user={user} /> : <Insurance ai={user.ai} />}
    </div>
  );
}

const FIT: Record<SchemeFit, { label: string; icon: typeof BadgeCheck }> = {
  likely: { label: "Likely fits you", icon: BadgeCheck },
  check: { label: "Might fit. Check it.", icon: CircleHelp },
  no: { label: "Probably does not fit", icon: CircleSlash },
};

const FIT_ORDER: SchemeFit[] = ["likely", "check", "no"];

function Schemes({ user }: { user: User }) {
  const [state, setState] = useState("");
  const [employee, setEmployee] = useState<"" | "yes" | "no">("");
  const [result, setResult] = useState<SchemeResult | null>(null);
  const action = useAction();
  const check = (e: FormEvent) => {
    e.preventDefault();
    void action.run(async () => {
      const body: { state?: string; govt_employee?: boolean } = {};
      if (state) body.state = state;
      if (employee) body.govt_employee = employee === "yes";
      setResult(await api<SchemeResult>("/schemes/check", body));
    });
  };
  return (
    <>
      <form className="panel stack" onSubmit={check} aria-labelledby="schemes-title">
        <h2 id="schemes-title">Which government health schemes might fit you?</h2>
        <p className="muted">Two questions. We also use your date of birth{user.dob ? "" : ", which is missing from your profile"}. Simple fixed rules decide this.</p>
        <Field label="Your state">
          <select value={state} onChange={(e) => setState(e.target.value)}>
            <option value="">Choose a state</option>
            {STATES.map((s) => <option key={s}>{s}</option>)}
          </select>
        </Field>
        <fieldset className="options options-row">
          <legend>Do you or your spouse work for the government, or get a government pension?</legend>
          <label><input type="radio" name="employee" checked={employee === "yes"} onChange={() => setEmployee("yes")} /><span><b>Yes</b></span></label>
          <label><input type="radio" name="employee" checked={employee === "no"} onChange={() => setEmployee("no")} /><span><b>No</b></span></label>
        </fieldset>
        <Problem>{action.error}</Problem>
        <Button type="submit" variant="primary" busy={action.busy} block>Check schemes</Button>
      </form>
      <div aria-live="polite">
        {result && (
          <section aria-labelledby="results-title" data-testid="scheme-results">
            <h2 id="results-title" className="section-title">What we found</h2>
            <Notice tone="warn">{result.note}</Notice>
            {result.items.length === 0 && <p className="muted">No scheme matched these answers.</p>}
            <ul className="schemes">
              {[...result.items].sort((a, b) => FIT_ORDER.indexOf(a.fits) - FIT_ORDER.indexOf(b.fits)).map((s) => {
                const fit = FIT[s.fits];
                return (
                  <li key={s.id} className="panel scheme" data-testid="scheme">
                    <p className={`fit fit-${s.fits}`}><fit.icon aria-hidden />{fit.label}</p>
                    <h3>{s.name}</h3>
                    <p>{s.why}</p>
                    <dl><dt>How to check</dt><dd>{s.how_to_check}</dd></dl>
                    {s.url && <a className="external" href={s.url} target="_blank" rel="noreferrer"><ExternalLink aria-hidden />Official website<span className="sr-only"> for {s.name}, opens in a new tab</span></a>}
                  </li>
                );
              })}
            </ul>
            <p className="muted">Checked on {niceDate(result.checked_on)}. Rules for schemes change. Only the official check can confirm.</p>
          </section>
        )}
      </div>
    </>
  );
}

function Insurance({ ai }: { ai: boolean }) {
  const policies = useLoad<Policy[]>("/insurance/policies");
  const [uploading, setUploading] = useState(false);
  const [problem, setProblem] = useState("");
  const [deleting, setDeleting] = useState<Policy | null>(null);
  const [chosen, setChosen] = useState<number | null>(null);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<(PolicyAnswer & { question: string }) | null>(null);
  const ask = useAction();
  const toast = useToast();
  const ready = policies.data?.filter((p) => p.status === "ready") ?? [];
  const policyId = ready.some((p) => p.id === chosen) ? chosen : ready[0]?.id ?? null;

  const upload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file || uploading) return;
    setUploading(true);
    setProblem("");
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("title", file.name.replace(/\.[^.]+$/, ""));
      const made = await api<{ id: number; status: Policy["status"] }>("/insurance/policies", form);
      if (made.status === "ready") { toast("Policy added"); setChosen(made.id); }
      else setProblem("We could not read any words in this file. Try a PDF with text you can select, or a text file.");
      policies.reload();
    } catch (err) {
      setProblem(messageOf(err));
    } finally {
      setUploading(false);
    }
  };
  const send = (e: FormEvent) => {
    e.preventDefault();
    if (policyId === null) return;
    void ask.run(async () => setAnswer({ ...(await api<PolicyAnswer>("/insurance/ask", { policy_id: policyId, question })), question }));
  };

  return (
    <>
      <section className="panel" aria-labelledby="policies-title">
        <h2 id="policies-title">Your policy papers</h2>
        <p className="muted">Add your policy document, then ask what it says. The words are only used to search this policy. They never go into your medical record.</p>
        <LoadProblem message={policies.error} retry={policies.reload} />
        {policies.loading && <Skeleton lines={2} />}
        {policies.data?.length === 0 && <EmptyState icon={FileText} title="No policy added yet">Choose the PDF or text file your insurer gave you.</EmptyState>}
        <ul className="rows" data-testid="policies">
          {policies.data?.map((p) => (
            <li key={p.id}>
              <span className={`row-icon${p.status === "ready" ? "" : " row-icon-warn"}`}>{p.status === "ready" ? <FileText aria-hidden /> : <FileWarning aria-hidden />}</span>
              <div>
                <p><b>{p.title}</b></p>
                <p className="muted">{p.status === "ready" ? `Added ${niceMoment(p.uploaded_at)}` : "Could not be read. Delete it and try a PDF with text."}</p>
              </div>
              <button type="button" className="icon-btn" aria-label={`Delete ${p.title}`} onClick={() => setDeleting(p)}><Trash2 aria-hidden /></button>
            </li>
          ))}
        </ul>
        <label className={`btn btn-secondary btn-block${uploading ? " is-busy" : ""}`}>
          {uploading ? <span className="spinner" aria-hidden /> : <Upload aria-hidden />}
          <span>{uploading ? "Adding the policy…" : "Add a policy (PDF or text)"}</span>
          <input type="file" className="sr-only" accept=".pdf,.txt,application/pdf,text/plain" disabled={uploading} onChange={upload} />
        </label>
        <Problem>{problem}</Problem>
      </section>

      {ready.length > 0 && (
        <section className="panel" aria-labelledby="ask-policy-title">
          <h2 id="ask-policy-title">Ask what your policy says</h2>
          <form className="stack" onSubmit={send}>
            {ready.length > 1 && (
              <Field label="Which policy?">
                <select value={policyId ?? ""} onChange={(e) => setChosen(Number(e.target.value))}>{ready.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}</select>
              </Field>
            )}
            <Field label="Your question" hint="For example: Is cataract surgery covered?">
              <input value={question} required minLength={3} maxLength={500} onChange={(e) => setQuestion(e.target.value)} />
            </Field>
            <Problem>{ask.error}</Problem>
            <Button type="submit" variant="primary" icon={Search} busy={ask.busy} block>Look in my policy</Button>
          </form>
          <div aria-live="polite">
            {answer && (
              <div className="policy-answer" data-testid="policy-answer">
                <h3>{answer.question}</h3>
                <p className="tag">{answer.by === "ai" ? "Answered by AI from your policy" : "Plain search of your policy"}</p>
                <p className="lines">{answer.answer}</p>
                {answer.by === "search" && !ai && <p className="muted">These are the exact words of the policy. Nothing was interpreted.</p>}
                {answer.quotes.length > 0 && <>
                  <h4>{answer.by === "ai" ? "The exact words in your policy" : "Matching parts of your policy, word for word"}</h4>
                  <ul className="quotes">{answer.quotes.map((q, i) => <li key={i}><q className="quote">{q}</q></li>)}</ul>
                </>}
                {!answer.found && answer.quotes.length === 0 && <p className="muted">Try other words, such as the name of the treatment as the hospital wrote it.</p>}
              </div>
            )}
          </div>
          <Notice tone="warn">Your insurer decides every claim. Before treatment, call them or ask the hospital's insurance desk to confirm.</Notice>
        </section>
      )}
      {deleting && (
        <ConfirmSheet title="Delete this policy?" confirm="Delete policy" danger onClose={() => setDeleting(null)}
          run={async () => { await api(`/insurance/policies/${deleting.id}`, undefined, "DELETE"); toast("Policy deleted"); setAnswer(null); policies.reload(); }}>
          <p>{deleting.title} will be removed from MediBridge. You can add it again later.</p>
        </ConfirmSheet>
      )}
    </>
  );
}
