import { Link } from "react-router";
import { niceDate, type TimelineItem } from "./api";
import { DOC_KIND, FactRow } from "./ui";

const STATUS: Record<string, string> = {
  reading: "Being read now", needs_typing: "Needs typing in", failed: "Could not be read", wrong_name: "Different name on the paper",
};

export function Timeline({ items, patientId, role, onChange }: {
  items: TimelineItem[]; patientId: number; role: "patient" | "doctor"; onChange: () => void;
}) {
  if (!items.length) return <p className="quiet">Nothing here yet.</p>;
  return (
    <ol className="timeline">
      {items.map((i) => (
        <li key={i.kind + i.id} className={i.kind}>
          <time dateTime={i.date}>{niceDate(i.date)}</time>
          <div>
            <h3>{i.kind === "document" ? <Link to={`/document/${i.id}`}>{i.title}</Link> : i.title}</h3>
            <p>{[i.kind === "document" && DOC_KIND[i.doc_kind ?? "other"], i.subtitle].filter(Boolean).join(", ")}</p>
            {i.status && STATUS[i.status] && <p className="state">{STATUS[i.status]}</p>}
            {i.complaint && <p>Reason: {i.complaint}</p>}
            {i.diet && <p>Food advice: {i.diet}</p>}
            {i.notes && <p>Notes: {i.notes}</p>}
            {i.facts.map((f) => <FactRow key={f.id} fact={f} patientId={patientId} role={role} onChange={onChange} />)}
          </div>
        </li>
      ))}
    </ol>
  );
}
