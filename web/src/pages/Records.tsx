import { useEffect, useState } from "react";
import { useNavigate } from "react-router";
import { api, useLoad, type TimelineItem, type User } from "../api";
import { Timeline } from "../Timeline";
import { Loading, Problem } from "../ui";
import { AddFact } from "../AddFact";

export function Records({ user }: { user: User }) {
  const { data, error, reload } = useLoad<TimelineItem[]>("/patients/me/timeline");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const [typing, setTyping] = useState(false);
  const go = useNavigate();
  const reading = data?.some((i) => i.status === "reading");
  useEffect(() => {
    if (!reading) return;
    const t = setInterval(reload, 2000);
    return () => clearInterval(t);
  }, [reading, reload]);

  const upload = async (files: File[]) => {
    if (!files.length) return;
    setBusy(true); setProblem("");
    let last = 0;
    try {
      for (const file of files) {
        const form = new FormData();
        form.append("file", file);
        last = (await api<{ id: number }>("/patients/me/documents", form)).id;
      }
      if (files.length === 1) return go(`/document/${last}`);
    } catch (e) { setProblem((e as Error).message); }
    setBusy(false);
    reload();
  };
  const picker = (label: string, props: object, main = false) => (
    <label className={`btn ${main ? "main" : ""}`}>{label}
      <input type="file" className="hidden" disabled={busy} {...props} onChange={(e) => { upload([...(e.target.files ?? [])]); e.target.value = ""; }} /></label>
  );
  return (
    <>
      <h1>Your papers</h1>
      <div className="panel">
        <h2>{busy ? "Uploading…" : "Add a paper"}</h2>
        <p>{user.ai
          ? "Prescriptions, lab reports, scans or discharge summaries. AI copies out the details, and a doctor checks them."
          : "The AI reader is off on this server. Typed text and PDF files are read by a simple reader. For photos, type the details in by hand."}</p>
        <div className="row">
          <span className="phone-only">{picker("Take a photo", { accept: "image/*", capture: "environment" }, true)}</span>
          {picker("Choose files", { accept: ".pdf,.jpg,.jpeg,.png,.webp,.txt", multiple: true }, true)}
          <button className="btn" onClick={() => setTyping(!typing)}>Type it in</button>
        </div>
        <Problem>{problem}</Problem>
        {typing && <AddFact patientId="me" onDone={() => { setTyping(false); reload(); }} />}
      </div>
      <h2>Your history, newest first</h2>
      <Problem>{error}</Problem>
      {data ? <Timeline items={data} patientId={user.id} role="patient" onChange={reload} /> : !error && <Loading />}
    </>
  );
}
