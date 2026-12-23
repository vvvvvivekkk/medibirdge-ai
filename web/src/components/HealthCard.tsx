import { Copy } from "lucide-react";
import { niceDate, showHealthId } from "../format";
import type { User } from "../types";
import { useToast } from "./Toast";

/** The patient's health ID, drawn like the card you would hand over at a reception desk. */
export function HealthCard({ user }: { user: User }) {
  const toast = useToast();
  const id = showHealthId(user.health_id);
  const copy = async () => {
    try { await navigator.clipboard.writeText(user.health_id ?? ""); toast("Health ID copied"); }
    catch { toast("Could not copy. Read the number out instead."); }
  };
  return (
    <section className="health-card" aria-label="Your health ID card" data-testid="health-card">
      <svg className="health-card-arcs" viewBox="0 0 200 120" aria-hidden="true" preserveAspectRatio="xMaxYMax slice">
        {[40, 58, 76, 94, 112, 130].map((r) => <circle key={r} cx="170" cy="130" r={r} />)}
      </svg>
      <header>
        <span className="health-card-brand">
          <svg viewBox="0 0 40 40" aria-hidden="true"><path d="M8 28v-3a12 12 0 0 1 24 0v3M6 29h28M20 15v9M15.5 19.5h9" /></svg>
          MediBridge health ID
        </span>
        {user.blood_group && <span className="health-card-blood"><small>Blood</small>{user.blood_group}</span>}
      </header>
      <p className="health-card-id" data-testid="health-id">{id}</p>
      <footer>
        <div>
          <p className="health-card-name">{user.name}</p>
          <p className="health-card-meta">{[user.sex, user.dob && `Born ${niceDate(user.dob)}`].filter(Boolean).join(", ") || "Show this number at the hospital reception"}</p>
        </div>
        <button type="button" className="health-card-copy" onClick={copy}><Copy aria-hidden />Copy</button>
      </footer>
    </section>
  );
}
