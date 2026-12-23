import { Link } from "react-router";
import { FileText, History, MessageSquareText, Stethoscope } from "lucide-react";
import { DOC_KIND, niceDate } from "../format";
import type { DocStatus, TimelineItem } from "../types";
import { FactList } from "./Fact";
import { EmptyState } from "./ui";

const STATUS: Partial<Record<DocStatus, string>> = {
  reading: "Being read now", needs_typing: "Needs typing in", failed: "Could not be read", wrong_name: "Different name on the paper",
};
const ICON = { document: FileText, visit: Stethoscope, told: MessageSquareText } as const;

export function Timeline({ items, patientId, role, onChange }: {
  items: TimelineItem[]; patientId: number; role: "patient" | "doctor"; onChange: () => void;
}) {
  if (!items.length) {
    return <EmptyState icon={History} title="Nothing here yet">{role === "patient" ? "Add a prescription or report above. It will appear here by date." : "This patient has not added any papers."}</EmptyState>;
  }
  return (
    <ol className="timeline" data-testid="timeline">
      {items.map((i) => {
        const Icon = ICON[i.kind];
        const state = i.status && STATUS[i.status];
        return (
          <li key={i.kind + i.id} className={`tl-item tl-${i.kind}`}>
            <span className="tl-dot"><Icon aria-hidden /></span>
            <div className="tl-body">
              <time dateTime={i.date}>{niceDate(i.date)}</time>
              <h3>{i.kind === "document" ? <Link to={`/document/${i.id}`}>{i.title}</Link> : i.title}</h3>
              <p className="muted">{[i.kind === "document" && DOC_KIND[i.doc_kind ?? "other"], i.subtitle].filter(Boolean).join(", ")}</p>
              {state && <p className={`tl-state${i.status === "reading" ? " tl-reading" : ""}`} role={i.status === "reading" ? "status" : undefined}>{state}</p>}
              {(i.complaint || i.diet || i.notes) && (
                <dl className="tl-notes">
                  {i.complaint && <div><dt>Reason</dt><dd>{i.complaint}</dd></div>}
                  {i.diet && <div><dt>Food advice</dt><dd>{i.diet}</dd></div>}
                  {i.notes && <div><dt>Notes</dt><dd>{i.notes}</dd></div>}
                </dl>
              )}
              <FactList facts={i.facts} patientId={patientId} role={role} onChange={onChange} />
            </div>
          </li>
        );
      })}
    </ol>
  );
}
