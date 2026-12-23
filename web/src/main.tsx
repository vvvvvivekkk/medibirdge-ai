import "@fontsource/atkinson-hyperlegible/400.css";
import "@fontsource/atkinson-hyperlegible/700.css";
import "@fontsource/atkinson-hyperlegible-mono/latin-500.css";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/components.css";
import "./styles/layout.css";
import "./styles/screens.css";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router";
import { api, signOut } from "./api";
import { getToken, usesToken } from "./platform";
import type { User } from "./types";
import { AppShell } from "./components/AppShell";
import { OtpRequests } from "./components/OtpRequests";
import { ToastProvider } from "./components/Toast";
import { Logo, Skeleton } from "./components/ui";
import { Landing } from "./pages/Landing";
import { Login, Register } from "./pages/Auth";
import { Home } from "./pages/Home";
import { Papers } from "./pages/Papers";
import { PaperPage } from "./pages/PaperPage";
import { Daily } from "./pages/Daily";
import { HospitalPage } from "./pages/HospitalPage";
import { Appointments } from "./pages/Appointments";
import { Ask } from "./pages/Ask";
import { Coverage } from "./pages/Coverage";
import { Profile } from "./pages/Profile";
import { Account, WaitingForApproval } from "./pages/Account";
import { Reception } from "./pages/Reception";
import { Patients } from "./pages/doctor/Patients";
import { PatientRecord } from "./pages/doctor/PatientRecord";
import { Timings } from "./pages/doctor/Timings";

function App() {
  const [user, setUser] = useState<User | null | undefined>(undefined);
  const { pathname } = useLocation();
  useEffect(() => {
    if (usesToken && !getToken()) { setUser(null); return; }
    api<User>("/me").then(setUser, () => setUser(null));
  }, []);
  // A new screen: start at the top, name the browser tab after it, and tell screen readers by moving focus.
  useEffect(() => {
    window.scrollTo(0, 0);
    const timer = setTimeout(() => {
      const heading = document.querySelector("main h1")?.textContent;
      document.title = heading ? `${heading} · MediBridge` : "MediBridge";
      document.getElementById("main")?.focus({ preventScroll: true });
    }, 50);
    return () => clearTimeout(timer);
  }, [pathname]);

  if (user === undefined) return <div className="boot"><Logo /><Skeleton lines={3} /></div>;
  if (!user) return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login onDone={setUser} />} />
      <Route path="/register" element={<Register onDone={setUser} />} />
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );

  const logout = async () => { await signOut(); setUser(null); };
  const waiting = user.role !== "patient" && !user.approved;
  return (
    <AppShell user={user} onLogout={logout} banner={user.role === "patient" ? <OtpRequests /> : undefined}>
      <Routes>
        {user.role === "patient" ? <>
          <Route path="/" element={<Home user={user} />} />
          <Route path="/records" element={<Papers user={user} />} />
          <Route path="/daily" element={<Daily user={user} />} />
          <Route path="/hospital" element={<HospitalPage user={user} />} />
          <Route path="/appointments" element={<Appointments />} />
          <Route path="/ask" element={<Ask ai={user.ai} />} />
          <Route path="/coverage" element={<Coverage user={user} />} />
          <Route path="/profile" element={<Profile user={user} setUser={setUser} onLogout={logout} />} />
          <Route path="/document/:id" element={<PaperPage user={user} />} />
        </> : <>
          <Route path="/account" element={<Account user={user} onLogout={logout} />} />
          {waiting ? <Route path="/" element={<WaitingForApproval user={user} />} />
            : user.role === "staff" ? <Route path="/" element={<Reception user={user} />} />
            : <>
                <Route path="/" element={<Patients />} />
                <Route path="/patient/:id" element={<PatientRecord />} />
                <Route path="/timings" element={<Timings />} />
                <Route path="/document/:id" element={<PaperPage user={user} />} />
              </>}
        </>}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode><BrowserRouter><ToastProvider><App /></ToastProvider></BrowserRouter></StrictMode>,
);
