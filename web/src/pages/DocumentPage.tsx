import { useEffect } from "react";
import { useNavigate, useParams } from "react-router";
import { api, niceDate, useLoad, type Doc, type User } from "../api";
import { AddFact } from "../AddFact";
import { Action, DOC_KIND, FactRow, Loading, Problem } from "../ui";

export function DocumentPage({ user }: { user: User }) {
  const { id } = useParams();
  const go = useNavigate();
  const { data: d, error, reload } = useLoad<Doc>(`/documents/${id}`);
  useEffect(() => {
    if (d?.status !== "reading") return;
    const t = setTimeout(reload, 1500);
    return () => clearTimeout(t);
  }, [d, reload]);
  if (error) return <Problem>{error}</Problem>;
  if (!d) return <Loading />;
  const file = `/api/documents/${d.id}/file`;
  const again = (mine: boolean) => api(`/documents/${d.id}/read-again?mine=${mine}`, {}).then(reload);
  const patient = user.role === "patient";
  return (
    <>
      <button className="link" onClick={() => go(-1)}>Back</button>
      <h1>{d.title}</h1>
      <p>{[DOC_KIND[d.kind], d.provider, d.date && niceDate(d.date)].filter(Boolean).join(", ")}</p>
      {d.note && <p className="notice">{d.note}</p>}
      <div className="doc">
        <section>
          <h2>The original paper</h2>
          {d.mime.startsWith("image/") ? <img src={file} alt={`Original: ${d.title}`} /> : <iframe src={file} title={`Original: ${d.title}`} sandbox={d.mime === "application/pdf" ? undefined : ""} />}
          <a href={file} target="_blank" rel="noreferrer">Open full size</a>
        </section>
        <section>
          <h2>What was copied from it</h2>
          {d.status === "reading" && <p role="status">Reading this paper. It usually takes less than a minute.</p>}
          {d.facts.map((f) => <FactRow key={f.id} fact={f} patientId={d.patient_id} role={patient ? "patient" : "doctor"} onChange={reload} />)}
          {d.status === "read" && d.facts.length > 0 && <p className="quiet">Compare these with the paper. Tap one if something looks wrong.</p>}
          {patient && d.status === "wrong_name" && <Action kind="main" run={() => again(true)}>This paper is mine</Action>}
          {patient && d.status === "failed" && <Action kind="main" run={() => again(false)}>Try reading again</Action>}
          {d.status !== "reading" && d.status !== "wrong_name" && (
            <details className="past" open={d.status === "needs_typing"}><summary>Type in something that was missed</summary>
              <AddFact patientId={d.patient_id} documentId={d.id} onDone={reload} /></details>
          )}
        </section>
      </div>
    </>
  );
}
