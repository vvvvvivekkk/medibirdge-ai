# Development plan

What we build next, in what order, and how we know a phase is finished. Current status is in [`PROGRESS.md`](../PROGRESS.md). How the system is built is in [`ARCHITECTURE.md`](ARCHITECTURE.md).

This is a B.Tech final-year project. The final review is in 2027. Exact dates for each phase are to be decided with the guide.

## 1. Goal

A patient-held health record: the patient keeps the history, and a hospital opens it with the patient's OTP (one-time password). The project must show two things with evidence:

1. The access rules work (nobody opens a record without the patient's permission).
2. Facts copied from papers are not trusted until a doctor checks them, and we can measure how well papers are read.

## 2. Phases

A phase is finished only when every exit criterion is true. Do not start the pilot (Phase 3) early.

### Phase 0: Prototype (done)

| | |
| --- | --- |
| Goal | The whole journey works on the website with imaginary data |
| Built | Records, OTP access, reception, doctor's summary, visits, reminders, food, assistant, coverage help, data export |
| Evidence | `api/tests/`, `web/e2e/journey.mjs`, `api/eval/RESULTS.md`, security review of 2026-12-23 |

### Phase 1: Hardening and AI reader evaluation with a real key

Goal: know how good the AI reader is, and close the open problems that matter before anyone outside the team uses the app.

Tasks:

- Get an Anthropic API key for the project. Run `python -m eval.run_reading --reader ai` and the gate experiment with the AI reader.
- Add imaginary photo, scan and handwriting papers to the dataset (today all papers are typed text).
- Re-run the evaluation on the current code and update `RESULTS.md` through `python -m eval.report`.
- Fix the open reader and gate problems (E2, E5, E7 in `PROGRESS.md`).
- Close the open security items that are cheap: upload rate limit, size check before the body is read, delete expired sessions, generic register message.
- Add CI (automatic checks that run on every push): unit tests and web build.

Exit criteria:

- `RESULTS.md` has AI reader numbers next to the rule-based numbers, from the same dataset.
- Every problem in `PROGRESS.md` "Known problems" is fixed with a test, or has a written reason for staying open.
- CI is green on `main`.

### Phase 2: Android app beta

Goal: the same screens as an Android app that the team and the guide can install. Status: in progress, see `docs/ANDROID.md`.

Tasks:

- Add the Capacitor 8 project under `web/` (Capacitor puts the web app inside an Android app, so screens are not built twice).
- Log in with a token kept in Android's secure storage (the server already supports `"client": "mobile"`).
- Local notifications at medicine times.
- Test on at least two real phones; write the results in `PROGRESS.md`.
- Decide how the OTP reaches a patient whose app is closed (SMS or push notification). To be decided.

Exit criteria:

- A debug APK (the Android install file) builds from this repository with documented steps.
- The journey in `docs/TESTING.md` passes by hand on a real phone.
- A stopped medicine never rings: test written and passing.

### Phase 3: Pilot with one clinic, using consented test data

Goal: watch real reception staff and a doctor use the flow, without putting real patient records at risk.

Tasks:

- Get written approval from the university ethics committee (or the body the guide names) and written agreement from the clinic. **This comes first.**
- Have a lawyer or the ethics committee confirm what India's Digital Personal Data Protection (DPDP) Act requires for this pilot. The team does not decide this.
- Prepare consent forms and a plain-language notice that AI reads the papers.
- Start with imaginary patients and volunteers from the team. Real papers only from people who gave written consent, and only if the approval allows it.
- Record: time to open a record, how many facts the doctor corrects, where staff get stuck.

Exit criteria:

- Approvals are filed in the project folder (not in this public repository if they contain names).
- Pilot report written: what was measured, how many sessions, what went wrong.
- No real record was stored without consent.

### Phase 4: ABDM/ABHA integration study, PostgreSQL and deployment

Goal: decide how MediBridge would connect to India's national health ID system, and run the server the way a real service runs.

ABDM is the Ayushman Bharat Digital Mission. ABHA is the health account number it gives each person. This phase is a **study** first: read the official ABDM documentation and sandbox rules, then write what a connection needs. Building it is to be decided after the study.

Tasks:

- Write `docs/ABDM_STUDY.md`: what ABDM offers, what registration it needs, what would change in our design.
- Move from SQLite to PostgreSQL. Add database migrations (scripts that change the tables safely).
- Deploy behind https with `COOKIE_SECURE=1`, backups, and a tested restore.
- Replace the in-memory rate limiter with a shared one (for example Redis).
- Encrypt stored files.

Exit criteria:

- The study is reviewed by the guide.
- All tests pass on PostgreSQL.
- A restore from backup has been done once and written down.

### Phase 5: Final-year report and paper

Goal: a report and a paper that claim only what was measured.

Tasks:

- Report chapters: problem, design, access rules, trust gate, evaluation, security review, pilot, limits.
- Copy every number from `api/eval/RESULTS.md` and the pilot report. Include the "What this does and does not show" section.
- Choose a venue for the paper. To be decided with the guide.
- Demo script and a recorded demo for the review.

Exit criteria:

- The guide has signed off the report.
- Every figure and table can be reproduced with a command in `docs/TESTING.md`.

## 3. Team roles

Team: A Vivek Reddy, N Akshith Sai, K Uday. Guide: Mr. S. Ravi Kumar.

These are roles, not people. Who takes which role is to be decided by the team. One person can hold more than one role, and roles can rotate between phases.

| Role | Responsible for |
| --- | --- |
| Backend and security owner | `api/app/`, the access rule (`open_record`), database changes, fixing review findings |
| Web and Android owner | `web/`, the Capacitor project, the browser journey test, screenshots |
| Evaluation and documentation owner | `api/eval/`, the dataset, `RESULTS.md`, `PROGRESS.md`, the report and paper |
| Reviewer (rotates) | Reads every pull request with the checklist in `CONTRIBUTING.md`. Never the author of that change |
| Guide | Approves phase exits, the ethics application and the report. Decides when the team disagrees |

Rules for the team:

- Every change is reviewed by one other student.
- Anything that touches `api/app/security.py` or permissions is reviewed by the backend and security owner as well.
- A short weekly meeting updates `PROGRESS.md`. Day and time: to be decided.

## 4. Backlog

Highest priority first. Size: S = up to a day, M = a few days, L = a week or more (rough guesses, for one student).

| ID | Item | Why | Size | Depends on |
| --- | --- | --- | --- | --- |
| B1 | Evaluate the AI reader with a real API key | The main claim of the project is not measured yet | M | An API key |
| B2 | Re-run the evaluation on the current code | `RESULTS.md` describes older files; three fixes are unmeasured | S | – |
| B3 | Android project in `web/` and `docs/ANDROID.md` | Phase 2; in progress | L | – |
| B4 | CI: run unit tests and web build on every push | Today a broken change can reach `main` unnoticed | S | – |
| B5 | Hold a paper whose patient name cannot be read | 3 of 3 such wrong-patient papers went into the record | S | – |
| B6 | Join brand and generic medicine names | The "different doses" flag is missed | M | A reviewed name list (to be decided where it comes from) |
| B7 | Read more date and duration formats in the rule-based reader | Out-of-date medicines stay "current" | M | – |
| B8 | Add photo, scan and handwriting papers to the dataset | No evidence on these today | L | B1 |
| B9 | Rate limit on uploads; check size before reading the body | Open review items | S | – |
| B10 | Generic message on register | Stops finding out who has an account | S | – |
| B11 | Delete expired sessions | Open review item | S | – |
| B12 | Keep versions for confirm, reject and dispute | "Facts are never edited in place" is only true for corrections today | M | – |
| B13 | Escape patient-typed fact names before they reach the assistant prompt | Open review item | S | – |
| B14 | OTP by SMS or push | A patient without the app open cannot see the OTP | M | SMS provider and sender registration |
| B15 | Telugu and Hindi on all screens | Many patients do not read English | L | – |
| B16 | Ethics application and consent forms | Nothing real can be tested without them | M | Guide |
| B17 | PostgreSQL and migrations | SQLite is for one machine | M | – |
| B18 | Deployment with https, backups, tested restore | Needed for any pilot outside a laptop | L | B17 |
| B19 | Shared rate limiter | The in-memory one resets on restart | S | B18 |
| B20 | ABDM/ABHA study document | Phase 4 | M | – |
| B21 | Account deletion | A patient must be able to leave | M | – |
| B22 | Nurse accounts; reception adds new patients | Asked for in the README roadmap | L | – |
| B23 | Final report and paper | Phase 5 | L | B1, B8, pilot report |

## 5. Risks

| Risk | What could happen | What we do about it |
| --- | --- | --- |
| Health-data law (India's DPDP Act, and possibly medical device rules) | The project handles real records in a way the law does not allow | We do not give or take legal advice from this document. A lawyer or the ethics committee must confirm the requirements before any real data is used. Until then: imaginary data only |
| No consent or ethics approval | Real patient data is collected without permission | No real patient data until written consent and ethics approval exist (Phase 3 gate). The README warns users. Seed and evaluation data are invented |
| The AI misreads a paper | A wrong medicine, dose or allergy enters the record | Every copied fact is "not checked" until a doctor confirms it. Reminders work only for checked medicines. Every fact links to its source paper. Phase 1 measures the error rate before anyone relies on it |
| The AI gives medical advice | A patient acts on it | Product rule: the AI never diagnoses and never changes a dose. Warnings come from plain rules. Reviewers check this on every pull request |
| OTP social engineering (someone tricks the patient into telling the OTP, for example by phone) | A stranger with a hospital account opens the record | The OTP screen names the hospital and doctor. Hospital accounts need approval. Access goes to one doctor for 24 hours, is shown in the access log, and can be stopped. Still open: patient education text and a real hospital registry |
| Papers and questions are sent to an outside AI service | Private data leaves the server | Tell users and get consent before real data (README note). Privacy and contract review before Phase 3. The app runs with AI off |
| No API key or budget for evaluation | The main result is missing from the report | Ask the guide and department early. The rule-based results and the gate results stand on their own if needed |
| Three students, one codebase, exams | Work stalls or collides | Roles above, small pull requests, `PROGRESS.md` updated weekly |
| The clinic withdraws | No pilot | Keep a second option. A pilot with volunteers and imaginary papers still gives usability results |
| Demo data mistaken for real | Someone thinks Ramesh Kumar is a patient | All people are imaginary and the README says so. Keep saying it in the demo and the report |

## 6. Definition of done

A piece of work is done when all of these are true:

- It does what the backlog item says, and nothing extra.
- A test covers it: a unit or API test for server changes, an e2e step for a new screen. A bug fix has a test that failed before the fix.
- `cd api && python -m pytest tests -q` passes, and `cd web && npm run build` passes.
- The product rules in `CONTRIBUTING.md` still hold.
- Another student reviewed it.
- `PROGRESS.md` is updated. If the API changed, the docs that describe it are updated too.
- No real data, keys or `api/.env` in the commit.

## 7. Release checklist

A "release" here means a version we show to the guide, a reviewer or a clinic.

- [ ] All unit and API tests pass.
- [ ] The evaluation smoke test passes: `python -m pytest eval/test_eval_smoke.py -q` in `api/`.
- [ ] `npm run build` passes in `web/`.
- [ ] The browser journey passes: `bash web/e2e/run.sh`.
- [ ] `api/eval/RESULTS.md` was produced from the code being released (check the fingerprint at the top).
- [ ] `PROGRESS.md` is up to date, including "Known problems" and "Not tested yet".
- [ ] No real data in the database, the file store or the screenshots.
- [ ] `api/.env` is not in the repository. Keys are not in any file.
- [ ] If the server is reachable from outside: https is on, `COOKIE_SECURE=1`, demo accounts are removed or their passwords changed.
- [ ] For Android: the APK was installed and tried on a real phone.
- [ ] The version is tagged in git, and the tag is written in `PROGRESS.md`.
- [ ] The guide has seen the list of known problems.
