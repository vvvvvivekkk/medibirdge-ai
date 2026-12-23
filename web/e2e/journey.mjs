import { createRequire } from "module"; const { chromium } = createRequire("/opt/npm-tools/node_modules/")("playwright");
/**
 * The whole product in one browser journey, on a fresh demo database:
 * reception asks -> OTP on the patient's phone -> doctor preview -> doctor checks a fact -> visit with the allergy stop
 * -> reminders, 7-day strip, calendar file, food -> ask -> booking -> coverage -> profile and export -> stop access -> doctor timings.
 * It also takes the screenshots in docs/screens. Exits with 1 if any step, overflow check or console check fails.
 *
 *   bash web/e2e/run.sh
 */
const SCREENS = new URL("../../docs/screens/", import.meta.url).pathname;
const URL_BASE = process.env.MEDIBRIDGE_URL ?? "http://127.0.0.1:8000";
const PASSWORD = "demo-1234";
const PHONE = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true };
const DESKTOP = { viewport: { width: 1280, height: 860 } };

const browser = await chromium.launch();
const problems = [];
const EXPECTED = /status of (401|409)/; // not logged in yet; allergy stop

async function open(kind, name) {
  const context = await browser.newContext({ ...(kind === "phone" ? PHONE : DESKTOP), acceptDownloads: true });
  const page = await context.newPage();
  page.setDefaultTimeout(10_000);
  page.on("pageerror", (e) => problems.push(`${name}: page error: ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error" && !EXPECTED.test(m.text())) problems.push(`${name}: console: ${m.text()} (${page.url()})`); });
  page.kind = kind;
  page.label = name;
  return page;
}

const step = (text) => console.log(`  - ${text}`);
function check(ok, text) { if (!ok) throw new Error(`Check failed: ${text}`); }

/** No sideways scrolling, at this width and (on phones) at 360px too. */
async function noOverflow(page, where) {
  const widths = page.kind === "phone" ? [390, 360] : [1280];
  for (const width of widths) {
    if (page.kind === "phone") await page.setViewportSize({ width, height: 844 });
    const [scroll, inner] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
    if (scroll > inner) problems.push(`${page.label}: sideways overflow on "${where}" at ${width}px (${scroll} > ${inner})`);
  }
  if (page.kind === "phone") await page.setViewportSize(PHONE.viewport);
}

async function shot(page, name, { full = false } = {}) {
  await page.waitForTimeout(450); // let sheets and toasts finish moving
  await noOverflow(page, name);
  const size = page.viewportSize();
  if (full) {
    // Grow the window to the page instead of stitching, so the tab bar and side navigation sit where they belong.
    await page.locator(".toast").first().waitFor({ state: "detached" }).catch(() => {});
    const height = await page.evaluate(() => document.documentElement.scrollHeight);
    await page.setViewportSize({ width: size.width, height: Math.min(Math.max(height, size.height), 6000) });
    const grown = await page.evaluate(() => document.documentElement.scrollHeight);
    await page.setViewportSize({ width: size.width, height: Math.min(Math.max(grown, size.height), 6000) });
    await page.waitForTimeout(150);
  }
  await page.screenshot({ path: `${SCREENS}${name}.png` });
  if (full) await page.setViewportSize(size);
}

const nav = (page) => page.getByRole("navigation", { name: "Main" });
const goTo = (page, name) => nav(page).getByRole("link", { name, exact: true }).click();
/** Places behind "More" on a phone; in the side navigation on a computer. */
async function goToMore(page, name) {
  if (page.kind === "phone") {
    await nav(page).getByRole("button", { name: "More" }).click();
    await page.getByTestId("more-sheet").getByRole("link", { name: new RegExp(`^${name}`) }).click();
  } else await goTo(page, name);
}
async function login(page, email) {
  await page.goto(`${URL_BASE}/login`);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
  await nav(page).first().waitFor();
}
const fact = (page, name) => page.getByTestId("fact").filter({ hasText: name }).first();
const toast = (page, text) => page.locator(".toast", { hasText: text }).waitFor();

async function journey() {
  const patient = await open("phone", "patient phone");
  const doctor = await open("phone", "doctor phone");
  const doctorDesk = await open("desktop", "doctor computer");
  const reception = await open("desktop", "reception computer");
  const patientDesk = await open("desktop", "patient computer");
  const visitor = await open("phone", "visitor phone");

  step("Landing, log in and register pages");
  await patient.goto(URL_BASE);
  await patient.getByRole("heading", { level: 1 }).waitFor();
  await shot(patient, "phone-welcome", { full: true });
  await doctorDesk.goto(URL_BASE);
  await shot(doctorDesk, "web-welcome", { full: true });
  await visitor.goto(`${URL_BASE}/login`);
  await shot(visitor, "phone-login");
  await visitor.goto(`${URL_BASE}/register`);
  await visitor.getByText("Hospital reception").click();
  await visitor.getByLabel("Hospital", { exact: true }).waitFor();
  await noOverflow(visitor, "register as reception");
  await visitor.getByText("Doctor", { exact: true }).click();
  await visitor.getByLabel("Full name").fill("Dr. Test Person");
  await visitor.getByLabel("Email").fill(`new-doctor-${Date.now()}@example.com`);
  await visitor.getByLabel("Password").fill("a-long-password");
  await visitor.getByLabel("Speciality").fill("General physician");
  await visitor.getByLabel("Hospital or clinic").fill("Test Clinic");
  await visitor.getByLabel("Medical registration number").fill("TEST-1");
  await shot(visitor, "phone-register", { full: true });
  await visitor.getByRole("button", { name: "Create account" }).click();
  await visitor.getByTestId("waiting").waitFor();
  await shot(visitor, "phone-waiting-approval");
  await doctorDesk.goto(`${URL_BASE}/register`);
  await shot(doctorDesk, "web-register");

  step("Patient with an almost empty record logs in and out");
  await login(patient, "lakshmi@example.com");
  await patient.getByTestId("health-card").waitFor();
  await patient.getByTestId("summary").waitFor();
  await noOverflow(patient, "home, small record");
  await nav(patient).getByRole("button", { name: "More" }).click();
  await shot(patient, "phone-more");
  await patient.getByTestId("more-sheet").getByRole("button", { name: "Log out" }).click();
  await patient.getByRole("link", { name: "Create a patient account" }).waitFor();

  step("Patient home, summary and fact detail");
  await login(patient, "ramesh@example.com");
  await patient.getByTestId("summary").getByText("Penicillin").waitFor();
  check((await patient.getByTestId("health-id").textContent()) === "4821 7395 2046", "health ID is shown in groups of four");
  await shot(patient, "phone-home");
  await shot(patient, "phone-summary", { full: true });
  check(await patient.locator(".spark svg").count() > 0, "a test result with earlier values shows a trend line");
  await fact(patient, "HbA1c").click();
  await patient.getByTestId("fact-sheet").getByText("Earlier").waitFor();
  await shot(patient, "phone-fact");
  await patient.getByTestId("fact-sheet").getByRole("button", { name: "Close" }).click();

  step("Papers and one paper beside what was copied");
  await goTo(patient, "Papers");
  await patient.getByTestId("timeline").waitFor();
  await shot(patient, "phone-papers");
  await patient.getByRole("link", { name: "Blood test" }).click();
  await patient.locator(".file pre").waitFor();
  check((await patient.locator(".file pre").textContent()).includes("HbA1c"), "the original text paper is shown through an authenticated fetch");
  check((await patient.locator(".file a").getAttribute("href")).startsWith("blob:"), "the full-size link is an object URL, not an API path");
  await shot(patient, "phone-paper", { full: true });
  await patient.getByRole("button", { name: "Back" }).click();
  await goTo(patient, "Hospital");
  await patient.getByTestId("consents").getByText("Dr. Anita Rao").waitFor();
  await noOverflow(patient, "hospital");

  step("Reception asks for the record");
  await login(reception, "desk@example.com");
  await reception.getByLabel("Patient's health ID or phone number").fill("4821 7395 2046");
  await reception.getByLabel("Which doctor will they see?").selectOption({ label: "Dr. Imran Ali, Heart specialist" });
  await shot(reception, "web-reception");
  await reception.getByRole("button", { name: "Send OTP to the patient" }).click();
  await reception.getByLabel("OTP from the patient").waitFor();

  step("The OTP opens over the patient's screen, then stays as a bar on every screen");
  const sheet = patient.getByTestId("otp-sheet");
  await sheet.waitFor();
  await sheet.getByText("Never tell this OTP to anyone who phones you.").waitFor();
  await sheet.getByRole("button", { name: "I did not ask for this" }).waitFor();
  const otp = await sheet.getByTestId("otp-code").getAttribute("data-otp");
  check(/^\d{6}$/.test(otp ?? ""), "the OTP has six digits");
  await shot(patient, "phone-otp");
  await sheet.getByRole("button", { name: "Hide for now" }).click();
  await patient.getByTestId("otp-bar").waitFor();
  await goTo(patient, "Daily");
  await patient.getByTestId("otp-bar").waitFor();
  await shot(patient, "phone-otp-bar");

  step("Reception types the OTP and confirms the person");
  await reception.getByLabel("OTP from the patient").fill(otp);
  await reception.getByRole("button", { name: "Open record" }).click();
  await reception.getByTestId("opened").getByText("Check that this is the person in front of you.").waitFor();
  await reception.getByTestId("desk-list").getByText("Ramesh Kumar").waitFor();
  await shot(reception, "web-reception-opened");
  await patient.getByTestId("otp-bar").waitFor({ state: "detached" });

  step("Doctor sees the pre-visit preview");
  await login(doctor, "imran@example.com");
  await doctor.getByTestId("patient-card").getByText("Penicillin").waitFor();
  await shot(doctor, "phone-doctor-patients", { full: true });
  await login(doctorDesk, "imran@example.com");
  await doctorDesk.getByTestId("patient-card").waitFor();
  await shot(doctorDesk, "web-doctor-patients");
  await doctorDesk.getByRole("link", { name: "Open record" }).click();
  await doctorDesk.getByTestId("summary").waitFor();
  await shot(doctorDesk, "web-doctor-record", { full: true });

  step("Doctor checks a fact");
  await doctor.getByRole("link", { name: "Open record" }).click();
  await doctor.getByTestId("summary").waitFor();
  await fact(doctor, "Telmisartan").click();
  await doctor.getByTestId("fact-sheet").getByRole("button", { name: "This is correct" }).click();
  await doctor.locator('[data-testid="fact"][data-trust="verified"]', { hasText: "Telmisartan" }).waitFor();
  await shot(doctor, "phone-doctor-record");
  await doctor.getByRole("button", { name: "Full history" }).click();
  await doctor.getByTestId("timeline").waitFor();
  await noOverflow(doctor, "doctor full history");

  step("Doctor adds the visit; the allergy stop appears");
  await doctor.getByRole("button", { name: "Add today's visit" }).click();
  const visit = doctor.getByTestId("visit-form");
  await visit.getByLabel("Why did they come?").fill("Fever and sore throat");
  await visit.getByLabel("Diagnosis").fill("Throat infection");
  await visit.locator("label", { hasText: "500 mg" }).first().click();
  await visit.getByLabel("Medicine", { exact: true }).fill("Amoxicillin");
  await visit.getByLabel("Dose").fill("500 mg");
  await visit.getByLabel("How often").fill("1-0-1");
  await visit.getByLabel("Days").fill("5");
  await visit.getByLabel("Food advice").fill("Warm, soft food for three days. Less salt.");
  await noOverflow(doctor, "visit form");
  await visit.getByRole("button", { name: "Save visit and update the record" }).click();
  const stop = doctor.getByTestId("allergy-stop");
  await stop.getByRole("heading", { name: "Stop and check" }).waitFor();
  await stop.getByRole("button", { name: "I have checked, save anyway" }).waitFor();
  await shot(doctor, "phone-allergy-warning");
  await stop.getByRole("button", { name: "Go back and change it" }).click();
  await visit.getByLabel("Medicine", { exact: true }).fill("Azithromycin");
  await visit.getByRole("button", { name: "Save visit and update the record" }).click();
  await doctor.waitForURL(`${URL_BASE}/`);
  await toast(doctor, "Visit saved");

  step("Patient sets reminder times (suggested times must be confirmed)");
  await patient.reload();
  await patient.getByTestId("reminder").first().waitFor();
  for (const medicine of ["Azithromycin", "Telmisartan"]) {
    const row = patient.getByTestId("reminder").filter({ hasText: medicine });
    await row.getByRole("button", { name: "Set times" }).click();
    const times = patient.getByTestId("times-sheet");
    await times.getByText("Check these times with your prescription before saving.").waitFor();
    if (medicine === "Azithromycin") await shot(patient, "phone-set-times");
    await times.getByRole("button", { name: "Save times" }).click();
    await row.getByText("Reminder at").waitFor();
  }
  const unchecked = patient.getByTestId("reminder").filter({ hasText: "Metformin" }).first();
  await unchecked.getByText("once a doctor has checked this medicine").waitFor();

  step("Taken, Undo, Not taken, the 7-day strip and the calendar file");
  const firstDose = patient.getByTestId("dose").first();
  await firstDose.getByRole("button", { name: "Taken", exact: true }).click();
  await patient.locator('[data-testid="dose"][data-status="taken"]').first().waitFor();
  await firstDose.getByRole("button", { name: "Undo" }).click();
  await firstDose.getByRole("button", { name: "Not taken" }).click();
  await patient.locator('[data-testid="dose"][data-status="skipped"]').first().waitFor();
  await firstDose.getByRole("button", { name: "Undo" }).click();
  await firstDose.getByRole("button", { name: "Taken", exact: true }).click();
  await patient.locator('[data-testid="dose"][data-status="taken"]').first().waitFor();
  await patient.getByText("Missed one? Do not take two together.").waitFor();
  const week = patient.getByTestId("week");
  await week.waitFor();
  check(await week.locator("li").count() === 7, "the strip shows seven days");
  await week.locator("li.week-today", { hasText: /1\/\d/ }).waitFor();
  const [ics] = await Promise.all([patient.waitForEvent("download"), patient.getByRole("button", { name: "Add alarms to my phone calendar" }).click()]);
  check(ics.suggestedFilename().endsWith(".ics"), "the calendar file downloads through an authenticated fetch");

  step("Food: the doctor's advice first, then the suggested day with its caveats");
  await patient.getByTestId("food-advice").getByText("Warm, soft food for three days").waitFor();
  await patient.getByRole("button", { name: "Suggest food for today" }).click();
  await patient.getByTestId("food-plan").locator("dl").waitFor();
  await patient.getByText("A doctor has not checked it.").waitFor();
  await patient.evaluate(() => scrollTo(0, 0));
  await shot(patient, "phone-daily", { full: true });

  step("Ask");
  await goToMore(patient, "Ask");
  await patient.getByText("It cannot diagnose you or change a medicine.").waitFor();
  await patient.getByRole("button", { name: "My last sugar test (HbA1c)" }).click();
  await patient.getByTestId("answer").getByTestId("fact").first().waitFor();
  await patient.getByRole("button", { name: "What should I ask my doctor?" }).click();
  await patient.getByTestId("answer").nth(1).waitFor();
  await patient.evaluate(() => scrollTo(0, 0));
  await shot(patient, "phone-ask", { full: true });

  step("Booking: doctor, day, time, reason, and the sharing choice with no default");
  await goToMore(patient, "Book a doctor");
  await patient.getByRole("button", { name: "Book an appointment" }).click();
  const booking = patient.getByTestId("booking-sheet");
  await booking.getByText("Dr. Imran Ali").click();
  await booking.getByRole("button", { name: "Next" }).click();
  await booking.locator(".day-strip label").nth(2).click();
  await booking.locator(".slots label").nth(2).click();
  await shot(patient, "phone-booking-time");
  await booking.getByRole("button", { name: "Next" }).click();
  await booking.getByLabel("Why do you need the doctor?").fill("Blood pressure check");
  check(await booking.locator('input[name="share"]:checked').count() === 0, "sharing has no default answer");
  await booking.getByRole("button", { name: "Book appointment" }).click();
  await booking.getByText("Choose whether to share your history.").waitFor();
  await booking.getByText("Yes, share it").click();
  await shot(patient, "phone-booking");
  await booking.getByRole("button", { name: "Book appointment" }).click();
  await toast(patient, "Booked with Dr. Imran Ali");
  await patient.getByTestId("appointment").filter({ hasText: "Dr. Imran Ali" }).waitFor();
  await shot(patient, "phone-appointments", { full: true });

  step("Coverage: government schemes");
  await goToMore(patient, "Schemes and insurance");
  await patient.getByLabel("Your state").selectOption("Telangana");
  await patient.getByText("No", { exact: true }).click();
  await patient.getByRole("button", { name: "Check schemes" }).click();
  const schemes = patient.getByTestId("scheme-results");
  await schemes.getByTestId("scheme").first().waitFor();
  await schemes.getByText(/official check/i).first().waitFor();
  check(await schemes.locator('a[href^="https://"]').count() > 0, "schemes link to official websites");
  await patient.evaluate(() => scrollTo(0, 0));
  await shot(patient, "phone-coverage-schemes", { full: true });

  step("Coverage: insurance policy upload, question with exact quotes, delete");
  await patient.getByRole("button", { name: "My insurance policy" }).click();
  await patient.getByTestId("policies").locator("li").first().waitFor(); // the demo patient starts with one policy
  const policy = [
    "Arogya Family Policy (imaginary). Policy number IMG-001.",
    "Section 4. Cataract surgery is covered after a waiting period of 24 months, up to Rs. 40,000 for each eye.",
    "Section 5. Room rent is covered up to Rs. 3,000 a day.",
    "Section 9. Cosmetic surgery is not covered.",
  ].join("\n\n");
  await patient.locator('input[type="file"]').setInputFiles({ name: "Arogya family policy.txt", mimeType: "text/plain", buffer: Buffer.from(policy) });
  await patient.getByTestId("policies").getByText("Arogya family policy").waitFor();
  await patient.getByLabel("Your question").fill("Is cataract surgery covered?");
  await patient.getByRole("button", { name: "Look in my policy" }).click();
  const answer = patient.getByTestId("policy-answer");
  await answer.locator(".quote", { hasText: "Cataract surgery is covered after a waiting period of 24 months" }).waitFor();
  await answer.getByText(/Plain search of your policy/).waitFor();
  await patient.getByText("Your insurer decides every claim.").waitFor();
  await patient.evaluate(() => scrollTo(0, 0));
  await shot(patient, "phone-coverage-insurance", { full: true });
  await patient.getByRole("button", { name: "Delete Arogya family policy" }).click();
  await patient.getByTestId("confirm-sheet").getByRole("button", { name: "Delete policy" }).click();
  await patient.getByTestId("policies").getByText("Arogya family policy").waitFor({ state: "detached" });

  step("Profile: edit details, download my data");
  await goToMore(patient, "Profile");
  await patient.getByTestId("details").getByText("4821 7395 2046").waitFor();
  await shot(patient, "phone-profile", { full: true });
  await patient.getByRole("button", { name: "Edit your details" }).click();
  const details = patient.getByTestId("details-sheet");
  await details.getByLabel("Emergency contact").fill("Sita Kumar (wife) 90000 00003");
  await noOverflow(patient, "edit details");
  await details.getByRole("button", { name: "Save details" }).click();
  await patient.getByTestId("details").getByText("Sita Kumar (wife) 90000 00003").waitFor();
  const [file] = await Promise.all([patient.waitForEvent("download"), patient.getByRole("button", { name: "Download my data" }).click()]);
  check(file.suggestedFilename() === "medibridge-my-data.json", "the export is named medibridge-my-data.json");
  const text = (await (await import("fs/promises")).readFile(await file.path(), "utf8"));
  JSON.parse(text);
  check(text.includes("Penicillin") && !/password|"otp"|token/i.test(text), "the export has the record and no passwords, tokens or OTPs");

  step("Hospital: who can see the record, the activity log, stop access");
  await goTo(patient, "Hospital");
  const consents = patient.getByTestId("consents");
  await consents.getByText("Dr. Imran Ali").first().waitFor();
  await patient.getByTestId("access-log").getByText(/with the patient's OTP/).first().waitFor();
  await shot(patient, "phone-hospital", { full: true });
  const before = await consents.locator("li").count();
  await consents.getByRole("button", { name: "Stop access" }).first().click();
  await patient.getByTestId("confirm-sheet").getByRole("button", { name: "Stop access" }).click();
  await toast(patient, "can no longer open your record");
  await patient.waitForFunction((n) => document.querySelectorAll('[data-testid="consents"] li').length < n, before);

  step("Doctor timings");
  await goTo(doctorDesk, "Timings");
  const timings = doctorDesk.getByTestId("timings-form");
  await timings.getByLabel("Length of one appointment").selectOption("20");
  await timings.getByLabel("Sunday").check({ force: true });
  await shot(doctorDesk, "web-doctor-timings");
  await timings.getByRole("button", { name: "Save timings" }).click();
  await toast(doctorDesk, "Timings saved");
  await doctorDesk.reload();
  await doctorDesk.getByTestId("timings-form").waitFor();
  check(await doctorDesk.getByLabel("Length of one appointment").inputValue() === "20", "the slot length was saved");
  check(await doctorDesk.getByLabel("Sunday").isChecked(), "Sunday was saved as a working day");
  await goTo(doctor, "Timings");
  await doctor.getByTestId("timings-form").waitFor();
  await shot(doctor, "phone-doctor-timings", { full: true });
  await goTo(doctor, "Account");
  await doctor.getByRole("button", { name: "Log out" }).waitFor();
  await noOverflow(doctor, "doctor account");

  step("The same patient on a computer");
  await login(patientDesk, "ramesh@example.com");
  await patientDesk.getByTestId("summary").getByText("Penicillin").waitFor();
  await shot(patientDesk, "web-patient-home", { full: true });
  await goTo(patientDesk, "Papers");
  await patientDesk.getByRole("link", { name: "Follow-up prescription" }).click();
  await patientDesk.locator(".file pre").waitFor();
  await shot(patientDesk, "web-paper");
  await goTo(patientDesk, "Daily");
  await patientDesk.getByTestId("week").waitFor();
  await shot(patientDesk, "web-daily", { full: true });
  await goTo(patientDesk, "Schemes and insurance");
  await noOverflow(patientDesk, "coverage on a computer");
  await patientDesk.getByRole("button", { name: "Log out" }).click();
  await patientDesk.getByRole("button", { name: "Log in" }).waitFor();
}

let failed = false;
try {
  await journey();
} catch (e) {
  failed = true;
  console.error(`\nFAILED: ${e.message}`);
}
await browser.close();
if (problems.length) console.error(`\n${problems.length} problem(s):\n` + problems.map((p) => `  ! ${p}`).join("\n"));
if (failed || problems.length) process.exit(1);
console.log("\nJourney passed: every step, no sideways overflow at 390px, 360px or 1280px, no unexpected console errors.");
