## What this changes

<!-- One or two sentences. Link the backlog ID (docs/DEVELOPMENT_PLAN.md) or the issue. -->

## How I tested it

<!-- Commands you ran and what you saw. For a bug fix: the name of the test that failed before the fix. -->

## Checks

- [ ] `cd api && python -m pytest tests -q` passes
- [ ] `cd web && npm run build` passes (if `web/` changed)
- [ ] `bash web/e2e/run.sh` passes (if a screen or a route used by a screen changed)
- [ ] A new or changed test covers this
- [ ] `PROGRESS.md` is updated

## Product rules

- [ ] The AI does not diagnose, prescribe or change a dose
- [ ] Every route that touches medical data calls `open_record` (`api/app/security.py`)
- [ ] No fact is edited in place; a correction adds a new fact
- [ ] Nothing acts on a "not checked" fact as if it were true
- [ ] Reception still sees names and times only
- [ ] Imaginary data only: no real patient, paper or phone number in code, tests or screenshots
- [ ] No `api/.env`, keys or database files in the diff
- [ ] No medical text in logs or error messages

## Notes for the reviewer

<!-- Anything risky, unfinished or left for later. -->
