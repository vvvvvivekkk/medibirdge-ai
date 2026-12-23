import { useEffect } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowLeft } from "lucide-react";
import { api, useLoad } from "../api";
import { DOC_KIND, niceDate } from "../format";
import type { Doc, User } from "../types";
import { AddFactForm } from "../components/AddFactForm";
import { FactList } from "../components/Fact";
import { SecureFile } from "../components/SecureFile";
import { ActionButton, LoadProblem, Notice, Skeleton } from "../components/ui";

/** One paper: the original beside what was copied from it, so anyone can compare the two. */
export function PaperPage({ user }: { user: User }) {
  const { id } = useParams();
  const go = useNavigate();
  const { data: d, error, reload } = useLoad<Doc>(`/documents/${id}`);
  useEffect(() => {
    if (d?.status !== "reading") return;
    const t = setTimeout(reload, 1500);
    return () => clearTimeout(t);
  }, [d, reload]);
  const back = <button type="button" className="back" onClick={() => go(-1)}><ArrowLeft aria-hidden />Back</button>;
  if (error) return <>{back}<LoadProblem message={error} retry={reload} /></>;
  if (!d) return <>{back}<Skeleton lines={6} /></>;
  const again = (mine: boolean) => api(`/documents/${d.id}/read-again?mine=${mine}`, {}).then(reload);
  const patient = user.role === "patient";
  return (
    <>
      <header className="page-head">
        {back}
        <h1>{d.title}</h1>
        <p className="lead">{[DOC_KIND[d.kind], d.provider, d.date && niceDate(d.date)].filter(Boolean).join(", ")}</p>
      </header>
      {d.note && <Notice tone="warn">{d.note}</Notice>}
      <div className="paper">
        <section className="panel" aria-labelledby="original-title">
          <h2 id="original-title">The original paper</h2>
          <SecureFile path={`/documents/${d.id}/file`} mime={d.mime} title={d.title} />
        </section>
        <section className="panel" aria-labelledby="copied-title">
          <h2 id="copied-title">What was copied from it</h2>
          <div aria-live="polite">
            {d.status === "reading" && <div className="progress" role="status"><p>Reading this paper. It usually takes less than a minute.</p><span className="progress-bar" /></div>}
          </div>
          <FactList facts={d.facts} patientId={d.patient_id} role={patient ? "patient" : "doctor"} onChange={reload} />
          {d.status === "read" && d.facts.length > 0 && <p className="muted">Compare these with the paper. Tap one if something looks wrong.</p>}
          {d.status !== "reading" && d.facts.length === 0 && <p className="muted">Nothing was copied from this paper.</p>}
          {patient && d.status === "wrong_name" && <ActionButton variant="primary" run={() => again(true)}>This paper is mine</ActionButton>}
          {patient && d.status === "failed" && <ActionButton variant="primary" run={() => again(false)}>Try reading again</ActionButton>}
          {d.status !== "reading" && d.status !== "wrong_name" && (
            <details className="disclosure" open={d.status === "needs_typing"}>
              <summary>Type in something that was missed</summary>
              <AddFactForm patientId={d.patient_id} documentId={d.id} onDone={reload} />
            </details>
          )}
        </section>
      </div>
    </>
  );
}
