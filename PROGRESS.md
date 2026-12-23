# Progress

The living status file for MediBridge AI. Update it in the same pull request as the work it describes (see the last section).

Last updated: 2026-12-23

## Where we are

- The prototype works end to end on the website: a patient keeps papers, a hospital opens the record with the patient's OTP (one-time password), the doctor sees a summary and saves the visit.
- An independent security review on 2026-12-23 found 2 high and 8 medium problems. All 10 were fixed the same day, each with a test.
- The rule-based reader (the reader used when AI is off) was measured on imaginary typed papers. It finds about half of the facts. The AI reader has **not** been measured, because no API key was available.
- The Android app is in progress. Nothing has been tested with real patients or real data.

## Feature status

Status words: **Done** = built and has an automatic check. **Partly** = works, with a known gap written in the notes. **Not started** = no code yet.

"e2e" means the browser journey in `web/e2e/journey.mjs` (run with `bash web/e2e/run.sh`). Test files are in `api/tests/`.

| Area | Status | How it is checked | Notes |
| --- | --- | --- | --- |
| Accounts: register, log in, log out, approval of doctor and reception accounts | Done | `test_flow.py` (`test_login`, `test_unapproved_or_other_hospital_accounts_cannot_ask`); e2e "Landing, log in and register pages" | Register still says when a phone or email is already used (see Known problems) |
| Upload a paper, keep the original, copy out facts | Partly | `test_flow.py` (`test_upload_becomes_a_brief`, `test_files`); e2e "Papers and one paper" | Works for typed text. Photos, scans and handwriting need the AI reader, which is not evaluated |
| Rule-based reader | Partly | `test_flow.py` (`test_reader_and_allergy_rules`); `api/eval/run_reading.py` | Recall 54.6% on 105 imaginary typed papers. Reads simple layouts only |
| AI reader (Claude API) | Partly | Not checked | Code exists in `api/app/ai.py`. Never run in an evaluation |
| Wrong-name check (paper held back) | Partly | `test_flow.py` (`test_paper_with_another_name_is_held_back`); `test_review_fixes.py` (`test_a_paper_for_a_relative_with_the_same_surname_is_held`) | A paper whose name cannot be read is not checked |
| Trust labels: not checked, confirmed, corrected, rejected, disputed | Partly | `test_flow.py` (`test_checking_facts`); `test_review_fixes.py`; `api/eval/run_gate.py` | Corrections keep the old version. Confirm, reject and dispute change the label in place |
| Doctor's summary (front sheet) | Done | `test_flow.py` (`test_upload_becomes_a_brief`, `test_stopping_one_dose_keeps_the_other`); e2e "Doctor sees the pre-visit preview" | Brand and generic names are not joined |
| Hospital opens a record with an OTP (reception and doctor) | Done | `test_flow.py` (`test_reception_opens_the_record_with_the_patients_otp`, `test_otp_guessing_is_blocked`, `test_hospital_cannot_learn_who_has_an_account`); `test_review_fixes.py`; e2e "Reception asks for the record" to "Reception types the OTP" | The OTP is shown in the app, not sent by SMS |
| Permission: 24 hours, one doctor, stop any time, access log | Done | `test_flow.py` (`test_no_sharing_means_no_access_anywhere`, `test_revoke_expiry_and_cancel_end_access`, `test_one_patient_cannot_open_another`); `test_review_fixes.py` (`test_a_doctor_opening_the_file_is_logged`); e2e "Hospital: who can see the record" | |
| Doctor adds a visit, allergy warning, stop a medicine | Done | `test_flow.py` (`test_visit_warns_about_allergy_then_updates_the_record`); `test_review_fixes.py`; e2e "Doctor adds the visit" | The allergy list is a small demo list |
| Appointments and doctor timings | Done | `test_flow.py` (`test_a_slot_is_booked_once`); `test_additions.py` (`test_schedule_changes_slots_and_booking`, `test_invalid_schedule_is_rejected`); e2e "Booking", "Doctor timings" | |
| Medicine reminders, dose history, calendar file | Done | `test_flow.py` (`test_reminders_only_for_checked_medicines`, `test_medicine_times`); `test_additions.py` (`test_history_counts`); e2e "Patient sets reminder times", "Taken, Undo, Not taken" | Only for medicines a doctor has checked |
| Food suggestions | Partly | `test_flow.py` (`test_food_plan_respects_allergies_and_risky_conditions`); e2e "Food" | The AI part is not evaluated. No dietitian has reviewed it |
| Ask, explain, prepare for a visit | Partly | `test_flow.py` (`test_ask_shows_sources_or_says_no`, `test_prepare_for_a_visit`); e2e "Ask" | Tested with AI off only |
| Coverage: government scheme check, insurance policy questions | Partly | `test_additions.py` (`test_schemes_follow_the_age_in_the_profile`, `test_insurance_search_answers_with_real_quotes`, `test_ai_answers_are_kept_only_with_quotes_from_the_policy`); e2e "Coverage" | Scheme rules are not reviewed by an expert. The AI answer is tested with a stand-in, not the real API |
| Profile and "download my data" | Done | `test_additions.py` (`test_export_has_everything_but_no_secrets`); e2e "Profile" | Account deletion is not built |
| Web app on phone and computer widths | Done | `cd web && npm run build`; e2e checks no sideways scrolling at 390, 360 and 1280 px | Tested in one browser engine only |
| App login with a token (for Android) | Done on the server | `test_additions.py` (`test_bearer_token_works_for_files_and_new_endpoints`, `test_cors_lets_the_app_in_and_nobody_else`) | |
| Android app (Capacitor 8) | Partly | The debug app builds (`npm run android:apk`). Not run on an emulator or phone yet | Project in `web/android`, medicine alarms and token login in `web/src/platform.ts`. See `docs/ANDROID.md` |
| OTP by SMS | Not started | | Needs an SMS provider and sender registration |
| Telugu and Hindi on all screens | Not started | | The assistant can answer in these languages; the screens are English |
| Nurse accounts, reception adding new patients | Not started | | |
| ABHA / ABDM connection | Not started | | Phase 4 study, see `docs/DEVELOPMENT_PLAN.md` |
| PostgreSQL and a real deployment | Not started | | `DATABASE_URL` is read from the environment, but only SQLite has been used |
| Emergency access without OTP | Not started | | Needs legal and clinical rules first |
| CI (automatic checks that run on every push) | Not started | | Tests are run by hand today |

## Done this round (2026-12-23)

- Security review, and fixes for all high (H) and medium (M) findings, with tests in `api/tests/test_review_fixes.py`:
  - H1 An unbounded "for N days" value crashed the summary.
  - H2 Correcting a stopped medicine made it current again.
  - M1 A correction wiped dose and frequency, and a multi-fact correction dropped facts.
  - M2 OTP responses revealed whether an account exists.
  - M3 OTP guesses were limited per request, not per patient.
  - M4 Guesses sent at the same time could beat the 5-try counter.
  - M5 An old paper without a date brought back a stopped medicine.
  - M6 Doctor file downloads were not in the access log.
  - M7 Reading a policy PDF blocked the server.
  - M8 Error logs could contain medical text.
- Evaluation scripts and report: `api/eval/`, results in `api/eval/RESULTS.md`.
- New server features (contract in `docs/API_ADDITIONS.md`): doctor timings, medicine history, data export, coverage help, token login for the app.
- Web app rebuilt into pages and components (`web/src/pages/`, `web/src/components/`), with a browser journey test (`web/e2e/`).
- Team documents: this file, `CONTRIBUTING.md`, `docs/DEVELOPMENT_PLAN.md`, `docs/TESTING.md`, `docs/SECURITY.md`, GitHub templates.

## Known problems

From `api/eval/RESULTS.md`, "Problems found". The numbers there belong to the code fingerprint printed at the top of that file. Re-run the evaluation before quoting them for newer code.

| # | Problem | State |
| --- | --- | --- |
| E1 | A stopped medicine came back when the paper's date was not read (5 of 7 cases in commit `c84ed7e`) | Fixed (same as M5). 0 of 7 in the re-run |
| E2 | A paper with no readable patient name is not name-checked. 3 of 3 such wrong-patient papers went into the record, labelled "not checked" | Open |
| E3 | A family paper with only an initial and the surname (`Mrs. L. Kumar` in Ramesh Kumar's account) is not in the dataset | Fixed: a single letter now has to match the first name. Test `test_names_with_initials_and_extra_words_on_the_line` |
| E4 | 16 of 125 of the patient's own papers were held back by mistake (spelling variants, or extra words kept on the name line) | Mostly fixed. Evaluation re-run: 4 of 125, all spelling variants (Laxmi / Lakshmi). The patient can release such a paper by hand |
| E5 | Brand and generic names are not joined (`GLYCOMET` and `Metformin`), so the "different doses" flag is missed | Open |
| E6 | The rule-based reader turned `Age:` and `Weight:` lines into lab results (22 extra "results") | Fixed. Evaluation re-run: lab precision 59.3% to 100% |
| E7 | 32 of 78 medicines listed as current were out of date (short courses not ended, dates not read, old dose kept) | Open. They are labelled "not checked" and cannot get a reminder |
| E8 | The rule-based reader reads only simple layouts: recall 54.6% overall; 0% for lab results and conditions on medium and hard layouts | Open. This is the reason Phase 1 evaluates the AI reader |

From the security review, still open and accepted for the prototype (details in `docs/SECURITY.md`):

- Register says "phone/email already used", so someone can find out whether an account exists.
- Upload size is checked after the body is received.
- No rate limit (a cap on how often something can be tried) on document uploads.
- Confirm, reject and dispute change the trust label in place. Only corrections keep the old version.
- Fact names typed by a patient reach the assistant prompt unescaped.
- The cookie `Secure` flag needs `COOKIE_SECURE=1` in production.
- Expired sessions are not deleted from the database.
- The rate limiter is kept in memory, so it resets on restart and works for one server only.
- The database is SQLite.
- The OTP is shown in the app, not sent by SMS.

## Not tested yet

- The AI reader, the AI answers and the AI food plan with a real API key.
- Photos, handwriting and scanned PDFs. Every evaluation paper is typed text.
- Real patients, real hospitals, real papers.
- Load (many users at once) and long-running use.
- Real phones and tablets. The browser journey uses an emulated phone screen.
- The Android app in this repository.
- PostgreSQL.
- Other browsers than the one Playwright starts.
- Accessibility with a screen reader.

## Next up

1. Get an API key and run `python -m eval.run_reading --reader ai`, then add the results to the report (backlog B1).
2. Install the Android app on an emulator and see a medicine alarm ring (`docs/ANDROID.md`).
3. Fix the open items from the accessibility review: error messages tied to fields, heading order on Home, a language switch.
4. Check that the automatic checks (`.github/workflows/ci.yml`) pass on GitHub.
5. Name-check papers whose patient name cannot be read: hold them until the patient confirms (B5).

The backlog IDs are in `docs/DEVELOPMENT_PLAN.md`.

## How to update this file

- Change it in the same pull request as the work. A feature is "Done" only when the "How it is checked" column names a real test or e2e step.
- Move a problem to "Fixed" only when a test proves it. Name the test.
- Copy numbers from `api/eval/RESULTS.md` only. Do not type a number from memory.
- Add a new dated "Done this round" section at the top of the old one; keep the old ones.
- Change the "Last updated" date.
