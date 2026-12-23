# Contributing

How to set up, run and change MediBridge AI. Read the product rules in section 6 before your first change. They are not optional.

## 1. Set up

You need Python 3.11 or newer and Node.js 22 or newer.

Run these from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r api/requirements.txt
cd web && npm install
```

A venv (virtual environment) is a private folder of Python packages for this project. Keep it at the repository root as `.venv`: the browser test script `web/e2e/run.sh` and the evaluation commands expect it there. (The README shows it inside `api/`. That also works for running the server, but not for those scripts.)

## 2. Run

**The whole app on one address** (what a demo uses):

```bash
cd web && npm run build          # builds the website into web/dist
cd ../api
python -m app.seed               # adds imaginary patients and doctors; changes nothing if the database already has people
uvicorn app.main:app             # the server, on http://localhost:8000
```

**While changing the website:** keep the server running, and in a second terminal:

```bash
cd web && npm run dev            # Vite dev server on http://localhost:5173, reloads on save
```

**Turn on AI (optional):** copy `api/.env.example` to `api/.env` and add `ANTHROPIC_API_KEY`. Without a key the app runs with AI off and reads typed text only.

**Approve a new doctor or reception account:** `python -m app.manage approve doctor@example.com` in `api/`.

The database and uploaded files live in `api/data/`, which git ignores. Delete that folder and run the seed again to start fresh.

## 3. Demo logins

Password for all of them: `demo-1234`. They are created by `api/app/seed.py`. All people are imaginary.

| Role | Email |
| --- | --- |
| Patient | `ramesh@example.com` |
| Patient | `lakshmi@example.com` |
| Doctor | `anita@example.com` |
| Doctor | `imran@example.com` |
| Reception | `desk@example.com` |

Ramesh's health ID is 4821 7395 2046. To see the OTP flow, open the patient in one browser window and reception in a private window.

## 4. Branches and commits

**Branches.** Work on a branch, not on `main`. Name it `type/short-description`:

| Type | For | Example |
| --- | --- | --- |
| `feat/` | A new feature | `feat/sms-otp` |
| `fix/` | A bug fix | `fix/unreadable-name-held` |
| `docs/` | Documents only | `docs/abdm-study` |
| `eval/` | Evaluation scripts or data | `eval/ai-reader-run` |
| `chore/` | Tools, CI, dependencies | `chore/ci-tests` |

**Commits on `main`: one file per commit.** This is the repository rule. Each commit that reaches `main` changes one file and has a clear message that says what changed in that file, for example:

```text
Hold a paper whose patient name cannot be read
Test that an unreadable name is held
```

Why: the history then shows exactly when and why each file changed, which makes review and undoing a change simple. The cost is that `main` can be broken between two commits of the same change, so push all the commits of one change together and run the tests on the last one.

Write messages as a short sentence starting with a verb: "Add", "Fix", "Test", "Update". Say what the change does, not "changes" or "wip".

## 5. Code style

Follow what the code already does.

- **Plain names.** Functions and variables say what they are in ordinary words: `open_record`, `ask_for_record`, `same_person`, `patient_only`. Tests are named as sentences: `test_an_old_paper_without_a_date_cannot_bring_a_stopped_medicine_back`.
- **Short comments that explain why.** For example in `api/app/security.py`: `# The same answer whether or not the patient exists.` Do not write comments that repeat the code.
- **One-line docstrings** on functions whose purpose is not obvious from the name.
- **Rules, not AI, for anything about safety or permission.** Put them where they can be tested: `api/app/clinical.py`, `api/app/care.py`, `api/app/security.py`.
- **Error messages are plain sentences** a patient could read: `{"detail": "Too many tries. Wait a few minutes and try again."}`.
- **Python:** type hints on function signatures. Server routes stay in `api/app/main.py`; logic goes in the module for its topic.
- **Web:** TypeScript. One file per screen in `web/src/pages/`, shared pieces in `web/src/components/`, all server calls through `web/src/api.ts`, styles in `web/src/styles/`. `npm run build` runs the type check and must pass.
- **No new dependency** without saying why in the pull request.

## 6. Product rules (non-negotiable)

A change that breaks one of these is not merged, whatever else it does.

1. **The AI never diagnoses and never changes a dose.** It copies, explains and answers from the record. Allergy and dose warnings come from plain rules.
2. **Every route that touches medical data goes through `open_record`** in `api/app/security.py`. No second way to check permission.
3. **Facts are never edited in place.** A correction adds a new fact that replaces the old one, and the old one stays in the database. (Known gap: confirm, reject and dispute still change the label in place. Do not add more cases like that; see backlog B12.)
4. **Nothing copied from a paper is trusted until a doctor checks it.** Do not add a feature that acts on a "not checked" fact as if it were true.
5. **Imaginary data only.** No real patient, no real paper, no real phone number in code, tests, seed data, evaluation data or screenshots, until consent and ethics approval exist.
6. **Never commit `api/.env`, API keys, or real records.** `.gitignore` already covers `.env` and `api/data/`. Check `git status` before you commit.
7. **Do not write medical text to logs or error messages.**
8. **Reception never sees medical details.** Only names and times.

## 7. Before you open a pull request

A pull request (PR) is a request to merge your branch, which another student reviews.

- [ ] `cd api && python -m pytest tests -q` passes.
- [ ] `cd web && npm run build` passes (if you touched `web/`).
- [ ] `bash web/e2e/run.sh` passes (if you changed a screen or a route the screens use). Build the website first.
- [ ] A new test covers the change. A bug fix has a test that failed before the fix (pattern: `api/tests/test_review_fixes.py`).
- [ ] New medical routes call `open_record`.
- [ ] No AI output is used for a diagnosis, a dose, a permission decision or a reminder time.
- [ ] No fact is changed in place.
- [ ] Only imaginary data. No `api/.env`, keys or real records in the diff.
- [ ] `PROGRESS.md` is updated. Other docs are updated if behaviour changed.
- [ ] The PR is small enough to read in one sitting, and says how you tested it.

More on tests: [`docs/TESTING.md`](docs/TESTING.md). Security: [`docs/SECURITY.md`](docs/SECURITY.md). Plan and backlog: [`docs/DEVELOPMENT_PLAN.md`](docs/DEVELOPMENT_PLAN.md).

## 8. Reporting a security problem

Do not open a public issue with the details. Tell the team and the guide directly. See `docs/SECURITY.md`.
