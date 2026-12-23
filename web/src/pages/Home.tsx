import { Link } from "react-router";
import { CalendarDays, ChevronRight, FilePlus2, MessageCircleQuestion, Umbrella } from "lucide-react";
import { useLoad } from "../api";
import { niceDay, niceTime } from "../format";
import type { Appointment, Brief, User } from "../types";
import { HealthCard } from "../components/HealthCard";
import { Summary } from "../components/Summary";
import { EmptyState, LoadProblem, Skeleton, buttonClass } from "../components/ui";

function NextAppointment({ a }: { a: Appointment }) {
  return (
    <section className="next" aria-label="Next appointment" data-testid="next-appointment">
      <CalendarDays aria-hidden />
      <div>
        <p className="next-when">{niceDay(a.starts_at.slice(0, 10))}, {niceTime(a.starts_at.slice(11))}</p>
        <p>{a.doctor.name}, {a.doctor.hospital}</p>
        <p className={a.shared ? "next-shared" : "next-unshared"}>
          {a.shared ? "They can read your summary before you arrive." : <>They <b>cannot</b> read your summary yet. <Link to="/appointments">Share it</Link></>}
        </p>
      </div>
    </section>
  );
}

export function Home({ user }: { user: User }) {
  const brief = useLoad<Brief>("/patients/me/brief");
  const appointments = useLoad<Appointment[]>("/appointments");
  const next = appointments.data?.find((a) => a.status === "booked");
  return (
    <div className="home">
      <div className="home-side">
        <h1 className="sr-only">Home</h1>
        <HealthCard user={user} />
        {next && <NextAppointment a={next} />}
        <nav className="shortcuts" aria-label="Shortcuts">
          <Link to="/ask"><MessageCircleQuestion aria-hidden /><span>Ask about your record</span><ChevronRight aria-hidden /></Link>
          <Link to="/coverage"><Umbrella aria-hidden /><span>Schemes and insurance</span><ChevronRight aria-hidden /></Link>
          {!next && <Link to="/appointments"><CalendarDays aria-hidden /><span>Book a doctor</span><ChevronRight aria-hidden /></Link>}
        </nav>
      </div>
      <div className="home-main">
        <LoadProblem message={brief.error} retry={brief.reload} />
        {brief.loading && <div className="summary"><Skeleton lines={8} /></div>}
        {brief.data?.total === 0 && (
          <section className="panel">
            <EmptyState icon={FilePlus2} title="Start with one paper" action={<Link className={buttonClass("primary")} to="/records">Add a paper</Link>}>
              Add a recent prescription or discharge summary. Your summary will fill in from it.
            </EmptyState>
          </section>
        )}
        {brief.data && (
          <Summary brief={brief.data} role="patient" reload={brief.reload}
            header={<header className="sum-title"><h2>Your summary</h2><p>This is the page a doctor sees when you share your record.</p></header>} />
        )}
      </div>
    </div>
  );
}
