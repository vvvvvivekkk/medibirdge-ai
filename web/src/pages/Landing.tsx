import { Link } from "react-router";
import { Logo } from "../ui";

function Hospital() {
  const windows = [0, 1, 2, 3].flatMap((c) => [0, 1].map((r) => <rect key={`${c}${r}`} x={236 + c * 44 + (c > 1 ? 72 : 0)} y={92 + r * 42} width="26" height="26" />));
  return (
    <svg className="hospital" viewBox="0 0 700 208" role="img" aria-label="A small hospital with trees, a bench and an ambulance outside">
      <path className="hill" d="M10 210Q190 120 350 150T690 210Z" />
      <g className="wall"><path d="M214 70h272v136H214z" /><path className="mid" d="M318 34h64v172h-64z" /></g>
      <g className="glass">{windows}<path d="M334 160h32v46h-32z" /></g>
      <path className="cross" d="M350 48v32M334 64h32" />
      <path className="awning" d="M322 150h56l8 12h-72z" />
      <g className="tree"><circle cx="120" cy="140" r="30" /><circle cx="150" cy="152" r="22" /><circle cx="590" cy="136" r="26" /></g>
      <path className="trunk" d="M126 156v50M590 150v56" />
      <path className="bench" d="M160 194h44M166 194v12M198 194v12M160 182h44" />
      <g className="van"><path d="M500 166h54v38h-54zM554 178h18l12 14v12h-30z" /><path className="cross" d="M527 174v16M519 182h16" /><circle cx="516" cy="206" r="8" /><circle cx="566" cy="206" r="8" /></g>
    </svg>
  );
}

export function Landing() {
  return (
    <div className="landing">
      <header><Logo /><Link to="/login">Log in</Link></header>
      <section className="hero">
        <h1>Your doctor should know your history before you sit down.</h1>
        <p>Keep prescriptions, reports and allergies from every hospital in one place. Share them when you book an appointment.</p>
        <div className="row"><Link className="btn main" to="/register">Create a patient account</Link><Link className="btn" to="/register?doctor">I am a doctor</Link></div>
        <Hospital />
      </section>
      <section className="steps">
        <h2>What happens at an appointment</h2>
        <ol>
          <li><b>You add your old papers.</b> Take a photo or choose a PDF. The app copies out the medicines, allergies, conditions and test results.</li>
          <li><b>You book a doctor and choose to share.</b> The doctor can open your record from then until 24 hours after the appointment.</li>
          <li><b>The doctor reads one page before calling you in.</b> Allergies come first, then current medicines, conditions and recent tests.</li>
          <li><b>The doctor adds today's visit.</b> New and stopped medicines go into your record, ready for the next hospital.</li>
        </ol>
        <p>Came without an appointment? Show the doctor a 6-digit code from your phone.</p>
      </section>
      <section className="ai-note">
        <h2>Where AI helps, and where it stops</h2>
        <div className="columns">
          <div><h3>AI does the paperwork</h3><p>It reads printed and handwritten papers, sorts them by date, and answers questions such as “When was my last sugar test?” by pointing to the exact paper.</p></div>
          <div><h3>Your doctor decides</h3><p>AI does not diagnose or change medicines. Everything it copies says “Not checked yet” until a doctor confirms it.</p></div>
        </div>
      </section>
      <footer><p>MediBridge AI is a student prototype. Do not use it for real medical decisions. In an emergency in India, call 112 or 108.</p></footer>
    </div>
  );
}
