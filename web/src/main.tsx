import "@fontsource/atkinson-hyperlegible/400.css";
import "@fontsource/atkinson-hyperlegible/700.css";
import "./styles.css";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, NavLink, Route, Routes, useLocation } from "react-router";
import { api, type User } from "./api";
import { Loading, Logo } from "./ui";
import { Landing } from "./pages/Landing";
import { Login, Register } from "./pages/Account";
import { Home } from "./pages/Home";
import { Records } from "./pages/Records";
import { DocumentPage } from "./pages/DocumentPage";
import { Appointments } from "./pages/Appointments";
import { Sharing } from "./pages/Sharing";
import { Ask } from "./pages/Ask";
import { DoctorDay } from "./pages/DoctorDay";
import { DoctorPatient } from "./pages/DoctorPatient";

const ICONS: Record<string, string> = {
  Summary: "M6 3h9l4 4v14H6zM9 12h7M9 16h7M9 8h3",
  Papers: "M4 6h6l2 2h8v11H4z",
  Doctors: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4M12 12v5M9.5 14.5h5",
  Appointments: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
  Sharing: "M7 11V8a5 5 0 0 1 10 0v3M5 11h14v9H5z",
  Ask: "M4 5h16v11H10l-4 4v-4H4z",
};
const PATIENT_TABS = [["/", "Summary"], ["/records", "Papers"], ["/appointments", "Doctors"], ["/sharing", "Sharing"], ["/ask", "Ask"]];
const DOCTOR_TABS = [["/", "Appointments"]];

function App() {
  const [user, setUser] = useState<User | null | undefined>(undefined);
  const { pathname } = useLocation();
  useEffect(() => { api<User>("/me").then(setUser, () => setUser(null)); }, []);
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);

  if (user === undefined) return <main className="page"><Loading /></main>;
  if (!user) return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login onDone={setUser} />} />
      <Route path="/register" element={<Register onDone={setUser} />} />
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );

  const doctor = user.role === "doctor";
  const logout = async () => { await api("/auth/logout", {}); setUser(null); };
  return (
    <div className="app">
      <header className="top">
        <Logo />
        <nav aria-label="Main">
          {(doctor ? DOCTOR_TABS : PATIENT_TABS).map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"}>
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d={ICONS[label]} /></svg>{label}
            </NavLink>
          ))}
        </nav>
        <div className="who"><span>{user.name}</span><button className="link" onClick={logout}>Log out</button></div>
      </header>
      <main className="page">
        {doctor && !user.approved
          ? <div className="panel"><h1>Waiting for approval</h1><p>We check every doctor's registration number before they can see patients. You will be able to log in and work once this is done.</p></div>
          : <Routes>
              {doctor ? <>
                <Route path="/" element={<DoctorDay />} />
                <Route path="/patient/:id" element={<DoctorPatient />} />
              </> : <>
                <Route path="/" element={<Home user={user} setUser={setUser} />} />
                <Route path="/records" element={<Records user={user} />} />
                <Route path="/appointments" element={<Appointments />} />
                <Route path="/sharing" element={<Sharing />} />
                <Route path="/ask" element={<Ask patientId="me" ai={user.ai} />} />
              </>}
              <Route path="/document/:id" element={<DocumentPage user={user} />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>}
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><BrowserRouter><App /></BrowserRouter></StrictMode>);
