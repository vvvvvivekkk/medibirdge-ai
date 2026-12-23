import { UsersRound } from "lucide-react";
import { useLoad, usePolling } from "../api";
import { indiaDay, niceDay, niceTime } from "../format";
import type { DeskRow, User } from "../types";
import { OpenWithOtp } from "../components/OpenWithOtp";
import { EmptyState, LoadProblem, PageHeader, Skeleton } from "../components/ui";

export function Reception({ user }: { user: User }) {
  const { data, error, reload, loading } = useLoad<DeskRow[]>("/appointments");
  usePolling(reload, 30000);
  const today = data?.filter((r) => r.starts_at.startsWith(indiaDay()) && r.status !== "cancelled");
  return (
    <>
      <PageHeader title={`${user.hospital} reception`} lead={niceDay(indiaDay())} />
      <div className="two-pane">
        <OpenWithOtp onOpened={reload} />
        <section className="panel" aria-labelledby="today-title">
          <h2 id="today-title">Today's patients</h2>
          <LoadProblem message={error} retry={reload} />
          {loading && <Skeleton lines={3} />}
          {today?.length === 0 && <EmptyState icon={UsersRound} title="Nobody yet today">Patients appear here when they book, or when you open their record with an OTP.</EmptyState>}
          <ul className="rows" data-testid="desk-list">
            {today?.map((r) => (
              <li key={r.id}>
                <time className="row-time">{niceTime(r.starts_at.slice(11))}</time>
                <div><p><b>{r.patient.name}</b></p><p className="muted">with {r.doctor.name}</p></div>
                <span className="tag">{r.status === "completed" ? "Seen by the doctor" : "Waiting or expected"}</span>
              </li>
            ))}
          </ul>
          <p className="muted">Reception sees names and times only. Medical details open for the doctor.</p>
        </section>
      </div>
    </>
  );
}
