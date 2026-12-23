import { useState, type ChangeEvent } from "react";
import { useNavigate } from "react-router";
import { Camera, FolderOpen, PencilLine, type LucideIcon } from "lucide-react";
import { api, messageOf, useLoad, usePolling } from "../api";
import type { TimelineItem, User } from "../types";
import { AddFactForm } from "../components/AddFactForm";
import { Sheet } from "../components/Sheet";
import { Timeline } from "../components/Timeline";
import { LoadProblem, Notice, PageHeader, Problem, Skeleton } from "../components/ui";

type Progress = { done: number; total: number; name: string };

export function Papers({ user }: { user: User }) {
  const { data, error, reload, loading } = useLoad<TimelineItem[]>("/patients/me/timeline");
  const [progress, setProgress] = useState<Progress | null>(null);
  const [problem, setProblem] = useState("");
  const [typing, setTyping] = useState(false);
  const go = useNavigate();
  const reading = data?.filter((i) => i.status === "reading").length ?? 0;
  usePolling(reload, 2000, reading > 0);

  const upload = async (e: ChangeEvent<HTMLInputElement>) => {
    const files = [...(e.target.files ?? [])];
    e.target.value = "";
    if (!files.length || progress) return;
    setProblem("");
    let last = 0;
    try {
      for (const [i, file] of files.entries()) {
        setProgress({ done: i, total: files.length, name: file.name });
        const form = new FormData();
        form.append("file", file);
        last = (await api<{ id: number }>("/patients/me/documents", form)).id;
      }
      if (files.length === 1) return void go(`/document/${last}`);
    } catch (err) {
      setProblem(messageOf(err));
    } finally {
      setProgress(null);
      reload();
    }
  };
  const picker = (label: string, hint: string, Icon: LucideIcon, props: { accept: string; capture?: "environment"; multiple?: boolean }, phoneOnly = false) => (
    <label className={`add-option${phoneOnly ? " phone-only" : ""}`}>
      <span className="add-icon"><Icon aria-hidden /></span>
      <span><b>{label}</b><small>{hint}</small></span>
      <input type="file" className="sr-only" disabled={progress !== null} onChange={upload} {...props} />
    </label>
  );

  return (
    <>
      <PageHeader title="Your papers" lead="Prescriptions, lab reports, scans and discharge summaries, kept by date." />
      <section className="panel" aria-labelledby="add-title">
        <h2 id="add-title">Add a paper</h2>
        <p className="muted">{user.ai
          ? "AI copies out the details, and a doctor checks them."
          : "The AI reader is off on this server. Typed text and PDF files are read by a simple reader. For photos, type the details in by hand."}</p>
        <div className="add-options">
          {picker("Take a photo", "Use the camera", Camera, { accept: "image/*", capture: "environment" }, true)}
          {picker("Choose files", "PDF, photo or text", FolderOpen, { accept: ".pdf,.jpg,.jpeg,.png,.webp,.txt", multiple: true })}
          <button type="button" className="add-option" onClick={() => setTyping(true)}>
            <span className="add-icon"><PencilLine aria-hidden /></span>
            <span><b>Type it in</b><small>One entry by hand</small></span>
          </button>
        </div>
        <div aria-live="polite">
          {progress && (
            <div className="progress" role="status">
              <p>Uploading {progress.total > 1 ? `${progress.done + 1} of ${progress.total}: ` : ""}{progress.name}</p>
              <span className="progress-bar" />
            </div>
          )}
          {!progress && reading > 0 && (
            <Notice>{reading === 1 ? "Reading 1 paper." : `Reading ${reading} papers.`} It usually takes less than a minute. You can leave this page.</Notice>
          )}
        </div>
        <Problem>{problem}</Problem>
      </section>

      <section aria-labelledby="history-title">
        <h2 id="history-title" className="section-title">Your history, newest first</h2>
        <LoadProblem message={error} retry={reload} />
        {loading && <Skeleton lines={6} />}
        {data && <Timeline items={data} patientId={user.id} role="patient" onChange={reload} />}
      </section>

      {typing && (
        <Sheet title="Type it in" onClose={() => setTyping(false)}>
          <p className="muted">Add one medicine, allergy, condition, test result or procedure. It is saved as “Not checked yet”.</p>
          <AddFactForm patientId="me" onDone={() => { setTyping(false); reload(); }} />
        </Sheet>
      )}
    </>
  );
}
