# Testing

Which checks exist, how to run them, what they cover and what they do not.

All commands assume the setup in [`CONTRIBUTING.md`](../CONTRIBUTING.md): a virtual environment at the repository root (`.venv`) that is active, and `npm install` done in `web/`.

## 1. The layers

| Layer | Command | Time | Needs a server? |
| --- | --- | --- | --- |
| Unit and API tests | `cd api && python -m pytest tests -q` | About 10 seconds | No |
| Evaluation smoke test | `cd api && python -m pytest eval/test_eval_smoke.py -q` | A few seconds | No |
| Full evaluation | See section 4 | Under a minute per script | No |
| Web type check and build | `cd web && npm run build` | Under a minute | No |
| Browser journey (e2e) | `bash web/e2e/run.sh` | A few minutes | Starts and stops its own |

"e2e" means end to end: a real browser clicks through the real app.

Run the first, second and fourth before every pull request. Run the browser journey when you changed a screen or a route that screens use, and before every release.

## 2. Unit and API tests

```bash
cd api
python -m pytest tests -q
```

52 tests at the time of writing (2026-12-23). The number grows; count the current ones with `python -m pytest tests -q --collect-only | tail -1`.

These tests call the server's routes in the same process, with a fresh empty database for every test. They never call the AI and need no API key.

| File | Covers |
| --- | --- |
| `api/tests/test_flow.py` | The main journey: upload becomes a summary, sharing by appointment, no access without permission, one patient cannot open another, OTP by reception, OTP guessing blocked, reminders only for checked medicines, medicine times, food safety rules, visit with allergy warning, stopping a dose, checking facts, wrong-name papers held back, file types, double booking, ask with sources, login, the reader and allergy rules |
| `api/tests/test_additions.py` | Doctor timings and slots, dose history, data export without secrets, scheme check, insurance policy search with exact quotes, a patient cannot touch another's policy, hospital accounts blocked from patient-only routes, CORS for the app, token login |
| `api/tests/test_review_fixes.py` | One test for each problem the 2026-12-23 security review found, plus later reader fixes, so none can come back |

The shared helpers (`person`, `upload`, `book`, the `ramesh` and `doctor` fixtures) are at the top of `test_flow.py`. A fixture is a helper that pytest runs before a test to prepare something, here a logged-in user.

## 3. Evaluation smoke test

```bash
cd api
python -m pytest eval/test_eval_smoke.py -q
```

One test. It runs the evaluation scripts on the first 5 imaginary patients, in separate processes with temporary folders, with the AI key forced empty. It proves the scripts still run; it does not produce the reported numbers.

## 4. Full evaluation

The evaluation measures (1) how well the reader copies facts from papers and (2) whether the trust gate stops wrong facts being used. The commands, from `api/eval/RESULTS.md`:

```bash
cd api
python -m eval.make_records            # writes the imaginary dataset to eval/data/ (fixed seed)
python -m eval.run_reading             # Experiment 1, updates eval/results.json
python -m eval.run_gate                # Experiment 2, updates eval/results.json and RESULTS.md
python -m eval.run_at_commit c84ed7e   # optional: the same experiments on that git commit
python -m eval.repro_problems          # smallest examples of the problems found
```

- Add `--quick` to run only the first 5 patients (results go to a temporary folder).
- `python -m eval.run_reading --reader ai` uses the AI reader. It needs `ANTHROPIC_API_KEY`. Without the key it prints a message and stops. **This has never been run.**
- The scripts use their own temporary database, never `api/data/`, and start no server.
- `RESULTS.md` is written by `python -m eval.report` from `results.json`. Never edit it by hand.
- The numbers belong to the code fingerprint printed at the top of `RESULTS.md`. Re-run before quoting numbers for newer code.

## 5. Web build

```bash
cd web
npm run build
```

Runs the TypeScript type check (`tsc --noEmit`) and then builds the website into `web/dist`. It catches type errors and broken imports. There are no unit tests for the web code; the browser journey covers the screens.

## 6. Browser journey

```bash
cd web && npm run build && cd ..
bash web/e2e/run.sh
```

What the script does: stops any server on port 8000, makes a fresh demo database in a temporary folder (`/tmp/mb-e2e`, or `MEDIBRIDGE_DATA` if set), starts the server, runs `web/e2e/journey.mjs` with Playwright (a tool that drives a real browser), stops the server, and exits with 1 if anything failed.

The journey, in order: landing, log in and register; patient home, summary and one fact; papers; reception asks for the record; the OTP on the patient's screen; reception types the OTP; the doctor's preview; the doctor checks a fact; the visit with the allergy stop; reminder times; taken / not taken, the 7-day strip and the calendar file; food; ask; booking; coverage (schemes and insurance); profile and data export; stopping access and the activity log; doctor timings; the same patient on a computer screen.

On every screen it also checks that there is no sideways scrolling (at 390 and 360 px for phone, 1280 px for computer) and that the browser console shows no unexpected error.

Things to know:

- **It rewrites the screenshots in `docs/screens/`.** Those are the pictures in the README. Look at `git status` afterwards and commit only screenshots you meant to change.
- It needs the virtual environment at the repository root (`.venv`).
- `journey.mjs` loads Playwright from `/opt/npm-tools/node_modules/`. Playwright is not in `web/package.json`. On another machine, install Playwright and its browser and change that path in the first line of `journey.mjs`. Making this portable is to be decided (it belongs with the CI task, backlog B4).
- It uses port 8000. Close your own server first.

## 7. What is not covered

Be honest about this in reports and demos.

| Not covered | Why it matters |
| --- | --- |
| The AI reader, AI answers and AI food plan with a real key | All tests and the evaluation ran with AI off. The quality of the AI reader is unknown |
| Photos, handwriting and scanned PDFs | Every evaluation paper is typed text. "Noisy" papers only change a few characters |
| Load: many users at once, large records, long uptime | Never measured. SQLite and the in-memory rate limiter are single-machine choices |
| Real devices | The journey uses an emulated phone screen in one browser engine. No real Android phone, no iPhone, no other browsers |
| The Android app | In progress. See `docs/ANDROID.md` |
| PostgreSQL | Only SQLite has been used |
| Real papers and real patients | Not allowed until consent and ethics approval |
| Accessibility with a screen reader | Not tested |
| Whether doctors really catch wrong facts | The evaluation shows the gate's rules work, not how people use them |

## 8. How to add a test for a bug

Use `api/tests/test_review_fixes.py` as the pattern: one test per problem, named as a sentence that says what must stay true.

1. Reproduce the bug in the smallest way you can, as a test. Reuse the helpers from `test_flow.py` (see the import at the top of `test_review_fixes.py`).
2. Name it for the rule, not the bug number: `test_correcting_a_stopped_medicine_keeps_it_stopped`, not `test_h2`.
3. Run it and **see it fail**. A test that never failed proves nothing.
4. Fix the code. Run the test again, then the whole suite.
5. Commit the test and the fix (one file per commit, see `CONTRIBUTING.md`), and move the problem to "Fixed" in `PROGRESS.md` with the test's name.

Run one test while you work:

```bash
cd api
python -m pytest tests/test_review_fixes.py -q -k stopped_medicine
```

For a bug in a screen, add a step or a `check(...)` line to `web/e2e/journey.mjs` near the step that uses that screen.

For a bug in what the reader copies from a paper, add a three-line paper to the test (see `test_reader_and_allergy_rules` in `test_flow.py`), and if it changes the measured results, re-run the evaluation.

## 9. CI

CI means automatic checks that run on every push. It is not set up yet (backlog B4). Until then, the pull-request checklist is the only guard, so run the commands above yourself.
