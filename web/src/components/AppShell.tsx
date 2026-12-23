import { useState, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router";
import {
  CalendarDays, ChevronRight, CircleUserRound, Clock, ConciergeBell, Ellipsis, FileText, Hospital, House, LogOut,
  MessageCircleQuestion, Pill, Umbrella, Users, type LucideIcon,
} from "lucide-react";
import { useAction } from "../api";
import { initials } from "../format";
import type { Role, User } from "../types";
import { Sheet } from "./Sheet";
import { Button, Logo, Problem } from "./ui";

type Place = { to: string; label: string; icon: LucideIcon; hint?: string };

const PATIENT_MAIN: Place[] = [
  { to: "/", label: "Home", icon: House },
  { to: "/records", label: "Papers", icon: FileText },
  { to: "/daily", label: "Daily", icon: Pill },
  { to: "/hospital", label: "Hospital", icon: Hospital },
];
const PATIENT_MORE: Place[] = [
  { to: "/appointments", label: "Book a doctor", icon: CalendarDays, hint: "Appointments and sharing before you arrive" },
  { to: "/ask", label: "Ask", icon: MessageCircleQuestion, hint: "Questions about your own record" },
  { to: "/coverage", label: "Schemes and insurance", icon: Umbrella, hint: "Government schemes and your insurance policy" },
  { to: "/profile", label: "Profile", icon: CircleUserRound, hint: "Your details and your data" },
];
const ACCOUNT: Place = { to: "/account", label: "Account", icon: CircleUserRound };
const PLACES: Record<Role, { main: Place[]; more: Place[] }> = {
  patient: { main: PATIENT_MAIN, more: PATIENT_MORE },
  doctor: { main: [{ to: "/", label: "Patients", icon: Users }, { to: "/timings", label: "Timings", icon: Clock }, ACCOUNT], more: [] },
  staff: { main: [{ to: "/", label: "Desk", icon: ConciergeBell }, ACCOUNT], more: [] },
};

function NavItem({ place }: { place: Place }) {
  return (
    <NavLink to={place.to} end={place.to === "/"}>
      <place.icon aria-hidden /><span>{place.label}</span>
    </NavLink>
  );
}

/** The frame around every signed-in screen: side navigation on a computer, top bar and bottom tabs on a phone. */
export function AppShell({ user, onLogout, banner, children }: { user: User; onLogout: () => Promise<void>; banner?: ReactNode; children: ReactNode }) {
  const { main, more } = PLACES[user.role];
  const { pathname } = useLocation();
  const [moreOpen, setMoreOpen] = useState(false);
  const logout = useAction();
  const inMore = more.some((p) => pathname.startsWith(p.to));
  const home = user.role === "patient" ? "/profile" : "/account";
  const subtitle = user.role === "patient" ? "Patient" : [user.speciality, user.hospital].filter(Boolean).join(", ") || "Hospital";

  return (
    <div className="shell">
      <a className="skip" href="#main">Skip to the page</a>
      <aside className="side">
        <Link to="/" className="side-logo"><Logo /></Link>
        <nav aria-label="Main">
          {main.map((p) => <NavItem key={p.to} place={p} />)}
          {more.length > 0 && <hr />}
          {more.map((p) => <NavItem key={p.to} place={p} />)}
        </nav>
        <div className="side-user">
          <span className="avatar" aria-hidden>{initials(user.name)}</span>
          <div><p>{user.name}</p><p className="muted">{subtitle}</p></div>
          <button type="button" className="icon-btn" aria-label="Log out" title="Log out" disabled={logout.busy} onClick={() => logout.run(onLogout)}><LogOut aria-hidden /></button>
        </div>
      </aside>

      <header className="topbar">
        <Link to="/" aria-label="MediBridge home"><Logo small /></Link>
        <Link to={home} className="avatar" aria-label={`${user.name}: your account`}>{initials(user.name)}</Link>
      </header>

      <main className="main" id="main" tabIndex={-1}>
        {banner}
        <div className="page">{children}</div>
      </main>

      <nav className="tabbar" aria-label="Main">
        {main.map((p) => <NavItem key={p.to} place={p} />)}
        {more.length > 0 && (
          <button type="button" className={inMore ? "active" : undefined} aria-haspopup="dialog" onClick={() => setMoreOpen(true)}>
            <Ellipsis aria-hidden /><span>More</span>
          </button>
        )}
      </nav>

      {moreOpen && (
        <Sheet title="More" onClose={() => setMoreOpen(false)} testId="more-sheet">
          <ul className="menu">
            {more.map((p) => (
              <li key={p.to}>
                <Link to={p.to} onClick={() => setMoreOpen(false)}>
                  <span className="menu-icon"><p.icon aria-hidden /></span>
                  <span><b>{p.label}</b>{p.hint && <small>{p.hint}</small>}</span>
                  <ChevronRight aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
          <Button icon={LogOut} block busy={logout.busy} onClick={() => logout.run(onLogout)}>Log out</Button>
          <Problem>{logout.error}</Problem>
        </Sheet>
      )}
    </div>
  );
}
