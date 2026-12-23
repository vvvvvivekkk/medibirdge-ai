import { Link } from "react-router";
import { FileText, KeyRound, ShieldAlert, Stethoscope } from "lucide-react";
import { Logo, buttonClass } from "../components/ui";

/** A small picture of the product itself: the OTP on the patient's phone, and what the doctor then sees. */
function ProductPicture() {
  return (
    <div className="picture" role="img" aria-label="Example: an OTP on the patient's phone opens a one-page summary on the doctor's screen. Allergies come first.">
      <div className="picture-phone" aria-hidden="true">
        <p className="picture-label">On your phone</p>
        <div className="picture-card">
          <span>MediBridge health ID</span>
          <b>4821 7395 2046</b>
          <span>Ramesh Kumar</span>
        </div>
        <div className="picture-otp">
          <p><KeyRound />Hope Hospital wants to open your record</p>
          <div>{"482913".split("").map((d, i) => <span key={i}>{d}</span>)}</div>
          <small>Tell this OTP to the reception</small>
        </div>
      </div>
      <div className="picture-link" aria-hidden="true"><span>OTP</span></div>
      <div className="picture-desk" aria-hidden="true">
        <p className="picture-label">On the doctor's screen</p>
        <div className="picture-sheet">
          <p className="picture-allergy"><ShieldAlert />Allergy: Penicillin</p>
          <dl>
            <div><dt>Takes now</dt><dd>Metformin 1000 mg, Telmisartan 40 mg</dd></div>
            <div><dt>Conditions</dt><dd>Type 2 diabetes, high blood pressure</dd></div>
            <div><dt>Last HbA1c</dt><dd>7.4 %, down from 8.1 %</dd></div>
          </dl>
        </div>
      </div>
    </div>
  );
}

export function Landing() {
  return (
    <div className="landing">
      <header className="landing-top">
        <Logo />
        <nav aria-label="Account"><Link to="/login" className={buttonClass("ghost")}>Log in</Link></nav>
      </header>
      <main>
        <section className="hero">
          <div className="hero-text">
            <h1>Your doctor should know your history before you sit down.</h1>
            <p>Keep prescriptions, reports and allergies from every hospital in one place. Open them for your doctor with an OTP.</p>
            <div className="hero-actions">
              <Link className={buttonClass("primary")} to="/register">Create a patient account</Link>
              <Link className={buttonClass("secondary")} to="/register?doctor">I am a doctor</Link>
            </div>
            <p className="hero-note">Free to try. All people and hospitals in this prototype are imaginary.</p>
          </div>
          <ProductPicture />
        </section>

        <section className="how" aria-labelledby="how-title">
          <h2 id="how-title">What happens at the hospital</h2>
          <ol>
            <li>
              <span className="how-icon"><FileText aria-hidden /></span>
              <h3>You keep your papers here</h3>
              <p>Take a photo or choose a PDF. Medicines, allergies, conditions and test results are copied out.</p>
            </li>
            <li>
              <span className="how-icon"><KeyRound aria-hidden /></span>
              <h3>You tell the reception an OTP</h3>
              <p>Give your health ID. An OTP appears on your phone. Without it, nobody can open your record.</p>
            </li>
            <li>
              <span className="how-icon"><Stethoscope aria-hidden /></span>
              <h3>The doctor reads one page</h3>
              <p>Allergies come first. Today's visit is added, and you get medicine reminders and food advice at home.</p>
            </li>
          </ol>
        </section>

        <section className="limits" aria-labelledby="limits-title">
          <h2 id="limits-title">What the app reads, and what your doctor decides</h2>
          <div>
            <article>
              <h3>AI does the paperwork</h3>
              <p>It reads printed and handwritten papers, sorts them by date, explains your record in simple words, suggests everyday food and helps you prepare questions for the doctor.</p>
            </article>
            <article>
              <h3>Your doctor decides</h3>
              <p>AI does not diagnose or change medicines. Everything it copies says “Not checked yet” until a doctor confirms it.</p>
            </article>
          </div>
        </section>
      </main>
      <footer className="landing-foot">
        <p>MediBridge is a student prototype. Do not use it for real medical decisions. In an emergency in India, call 112 or 108.</p>
      </footer>
    </div>
  );
}
