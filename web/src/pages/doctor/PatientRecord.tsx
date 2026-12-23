import { Link, useParams, useSearchParams } from "react-router";
import { ArrowLeft, ShieldAlert } from "lucide-react";
import { useLoad } from "../../api";
import type { Brief, TimelineItem } from "../../types";
import { Summary } from "../../components/Summary";
import { Timeline } from "../../components/Timeline";
import { LoadProblem, Segmented, Skeleton } from "../../components/ui";
import { VisitForm } from "./VisitForm";

const TABS = [["summary", "Summary"], ["history", "Full history"], ["visit", "Add today's visit"]] as const;
type Tab = (typeof TABS)[number][0];

export function PatientRecord() {
  const id = Number(useParams().id);
  const [params, setParams] = useSearchParams();
  const tab = (TABS.find(([t]) => t === params.get("tab"))?.[0] ?? "summary") as Tab;
  const { data: brief, error, reload } = useLoad<Brief>(`/patients/${id}/brief`);
  const back = <Link className="back" to="/"><ArrowLeft aria-hidden />Your patients</Link>;
  if (error) return <>{back}<LoadProblem message={error} retry={reload} /></>;
  if (!brief) return <>{back}<div className="summary"><Skeleton lines={8} /></div></>;
  const show = (t: Tab) => { params.set("tab", t); setParams(params, { replace: true }); window.scrollTo(0, 0); };
  return (
    <>
      {back}
      <div className="record-bar">
        <div className="record-who">
          <p className="record-name">{brief.patient.name}</p>
          <p className={`record-allergy${brief.allergies.length ? "" : " record-allergy-none"}`}>
            <ShieldAlert aria-hidden />
            {brief.allergies.length ? `Allergies: ${brief.allergies.map((a) => a.name).join(", ")}` : "No allergy recorded. Ask the patient."}
          </p>
        </div>
        <Segmented label="Parts of the record" value={tab} options={TABS} onChange={show} />
      </div>
      {tab === "summary" && <Summary brief={brief} role="doctor" reload={reload} />}
      {tab === "history" && <History id={id} name={brief.patient.name} onChange={reload} />}
      <div hidden={tab !== "visit"}><VisitForm brief={brief} appointment={Number(params.get("appointment")) || null} /></div>
    </>
  );
}

function History({ id, name, onChange }: { id: number; name: string; onChange: () => void }) {
  const { data, error, reload, loading } = useLoad<TimelineItem[]>(`/patients/${id}/timeline`);
  return (
    <section aria-labelledby="history-title">
      <h1 id="history-title" className="section-title">{name}: full history</h1>
      <LoadProblem message={error} retry={reload} />
      {loading && <Skeleton lines={6} />}
      {data && <Timeline items={data} patientId={id} role="doctor" onChange={() => { reload(); onChange(); }} />}
    </section>
  );
}
