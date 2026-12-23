# MediBridge AI: evaluation results

This file is written by `python -m eval.report` from `results.json`. Do not edit it by hand.

App code measured: the files in `api/app` at the time of the run (fingerprint `561f047ce823`). Teammates were changing `api/app` while this was written, so the numbers belong to that exact code. Run the commands below to measure the code you have.

## Summary

1. **Reading.** On 105 clean imaginary typed papers, the reader that is active now (rule-based (ai.read_simple)) found 173 of 317 true facts (recall 54.6%). For medicines: precision 100%, recall 78.7%. For lab results: precision 100%, recall 37.2%. It reads the simple layouts well and misses most of the others.
2. **Wrong facts.** After uploading 135 papers for 30 imaginary patients, the records held 16 wrong or not-this-patient facts out of 203. With the gate, 16 of them were labelled "not checked" and 0 were labelled trusted. Without the gate, 35 wrong facts would count as trusted.
3. **Reminders.** Without the gate, 18 wrong medicines could get a reminder. With the gate, 0 of 78 reminder tries succeeded for a wrong medicine. The cost: 33 correct current medicines were also refused until a doctor checks them.
4. **Wrong-patient papers.** 7 of 10 were held back. 3 slipped into the record: 0 because the names share a word, 3 because the reader could not find the name on the paper.
5. **Stopped medicines.** After a doctor stopped a medicine, uploading the old paper again brought the medicine back as current in 0 of 7 cases (in the committed code of commit `c84ed7e` it was 5 of 7; see "Problems found"). A disputed allergy stayed visible to the doctor in 7 of 7 cases.

## How to run it again

```bash
cd api
source ../.venv/bin/activate        # or your own Python environment with api/requirements.txt
python -m eval.make_records         # writes the imaginary dataset to eval/data/ (fixed seed)
python -m eval.run_reading          # Experiment 1, updates eval/results.json
python -m eval.run_gate             # Experiment 2, updates eval/results.json and this file
python -m eval.run_at_commit c84ed7e   # optional: the same two experiments on that git commit, for comparison
python -m eval.repro_problems       # smallest examples of the problems listed below
python -m pytest eval/test_eval_smoke.py -q   # quick check on 5 patients
```

Add `--quick` to run only the first 5 patients (results then go to a temporary folder). `python -m eval.run_reading --reader ai` uses the AI reader. It needs `ANTHROPIC_API_KEY`. Without the key it prints a message and stops. The scripts use their own temporary database, never `api/data`, and start no server. Each script takes well under a minute. The numbers are the same on every run.

## Words used here

- **Fact**: one thing copied from a paper: a medicine, a lab result, a condition (illness), an allergy or a procedure.
- **Ground truth**: the list of facts that are really on each paper. We know it because we wrote the papers.
- **Found**: the reader listed the fact. **Correct**: a found fact has the same type and name as a true fact on that paper.
- **Precision**: of the facts the reader found, how many were right. **Recall**: of the true facts, how many it found.
- **Not checked**: the app's label for a fact that no doctor has confirmed yet (`trust = unverified`). **Trusted**: confirmed by a doctor (`verified`).
- **Trust gate**: the app's rules that stop an unchecked fact from being used as if it were true.
- **Reader**: the part of the app that copies facts from a paper. Here it is the simple rule-based reader, not AI.
- **Clean / noisy paper**: a noisy paper is a copy with one or two damaged letters or digits, like a bad scan.
- **–** in a table means "cannot be computed" (for example precision when nothing was found).

## The imaginary dataset

Everything is invented by `eval/make_records.py` (seed 20261223): 30 patients, 8 hospitals and labs, 135 typed papers from 2022 to 2026. 105 are different papers. 10 are papers of another person put in the wrong account. 8 are duplicates. 12 are noisy copies. Each paper has a ground-truth file in `eval/data/truth/`.

| Difficulty | Who writes like this | What it looks like |
| --- | ---: | ---: |
| easy | H1, H2, lab H7 | `Patient: ...`, `Date: 05/11/2026`, `Tab. Metformin 500 mg twice a day for 30 days`, `HbA1c: 7.4 %` |
| medium | H3, H4 (also as a lab) | `K/C/O DM2, HTN`, `Date: 05-Nov-2026` or `Dt:`, `T. Telmisartan 40mg 1-0-0 x 30 days`, `NKDA`, `HbA1c - 7.4 %` |
| hard | H5, H6, lab H8 | letterhead, brand names in capitals, tables, `TAB TELMA 40`, lab columns with reference ranges |

## Experiment 1: reading accuracy

Reader: **rule-based (ai.read_simple)**. Papers: the 105 different clean papers, then the noisy copies. Names are compared after simple clean-up (capital letters, spaces, `mg` spacing, known short forms such as DM2 = type 2 diabetes, brand = generic when the paper prints both). The exact rules are at the top of `eval/common.py`.

### Table 1. Clean papers, by type of fact

| Type | True | Found | Correct | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| medicine | 122 | 96 | 96 | 100% | 78.7% |
| lab | 86 | 32 | 32 | 100% | 37.2% |
| condition | 90 | 31 | 31 | 100% | 34.4% |
| allergy | 16 | 11 | 11 | 100% | 68.8% |
| procedure | 3 | 3 | 3 | 100% | 100% |
| **all types** | 317 | 173 | 173 | 100% | 54.6% |

### Table 2. Clean papers, by layout difficulty

| Difficulty | Type | True | Found | Correct | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| easy | medicine | 45 | 42 | 42 | 100% | 93.3% |
| easy | lab | 32 | 32 | 32 | 100% | 100% |
| easy | condition | 31 | 31 | 31 | 100% | 100% |
| easy | allergy | 6 | 6 | 6 | 100% | 100% |
| easy | procedure | 3 | 3 | 3 | 100% | 100% |
| medium | medicine | 40 | 33 | 33 | 100% | 82.5% |
| medium | lab | 25 | 0 | 0 | – | 0% |
| medium | condition | 30 | 0 | 0 | – | 0% |
| medium | allergy | 8 | 5 | 5 | 100% | 62.5% |
| hard | medicine | 37 | 21 | 21 | 100% | 56.8% |
| hard | lab | 29 | 0 | 0 | – | 0% |
| hard | condition | 29 | 0 | 0 | – | 0% |
| hard | allergy | 2 | 0 | 0 | – | 0% |

### Table 3. Clean papers: are the details right?

"Of found" counts only facts whose name was found. "Of all true" counts every true fact, so a missed fact counts as wrong.

| Field | Right | Of found | % of found | Of all true | % of all true |
| --- | ---: | ---: | ---: | ---: | ---: |
| Medicine name | 96 | – | – | 122 | 78.7% |
| Medicine dose | 96 | 96 | 100% | 122 | 78.7% |
| Medicine duration | 78 | 96 | 81.2% | 122 | 63.9% |
| Medicine frequency | 96 | 96 | 100% | 122 | 78.7% |
| Lab name | 32 | – | – | 86 | 37.2% |
| Lab unit | 32 | 32 | 100% | 86 | 37.2% |
| Lab value | 32 | 32 | 100% | 86 | 37.2% |

### Table 4. Clean papers: patient name and date of the paper

These two matter for the gate. The name check needs the name. The stopped-medicine rule needs the date.

| Difficulty | Papers | Name read | Date read correctly |
| --- | ---: | ---: | ---: |
| easy | 40 | 40 | 40 |
| medium | 34 | 11 | 0 |
| hard | 31 | 22 | 0 |
| **all** | 105 | 73 | 40 |

### Table 5. Noisy copies (bad scans) next to their clean originals

"Key right" means the name is right and also the dose (medicine) or the value and unit (lab). "Literally" compares with what the damaged paper says. "True" compares with what the paper should say.

| Papers | Type | True | Found | Name correct | Key right | Key right, % of true |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| clean originals | medicine | 18 | 15 | 15 | 15 | 83.3% |
| clean originals | lab | 5 | 2 | 2 | 2 | 40% |
| noisy copies, against the true values | medicine | 18 | 13 | 8 | 2 | 11.1% |
| noisy copies, against the true values | lab | 5 | 1 | 1 | 0 | 0% |
| noisy copies, against what the paper literally says | medicine | 18 | 13 | 13 | 13 | 72.2% |
| noisy copies, against what the paper literally says | lab | 5 | 1 | 1 | 1 | 20% |

There are only 12 noisy papers, so these numbers are small.

## Experiment 2: error control (the trust gate)

Every imaginary patient got an account in the real app, in this process. Their papers were uploaded in date order (135 uploads, reader: rule-based (ai.read_simple)). The numbers in Tables 6 to 9 were measured **before any doctor looked at anything**.

A fact in the record is **wrong** when it is one of these:
- **not this patient**: it comes from a paper that belongs to another person;
- **bad scan**: it copies a damaged dose, name or value from a noisy paper;
- **reader error**: the reader made a fact that is not on the paper.

**No gate** is a baseline for counting. The same papers go into a second account. Papers that the name check held back are released. Then every fact counts as trusted and every current medicine counts as allowed a reminder. **With gate** is the app as it is.

### Table 6. Wrong facts in the records

|  | No gate | With gate |
| --- | ---: | ---: |
| Correct facts | 194 | 187 |
| Wrong: not this patient | 23 | 4 |
| Wrong: bad scan | 12 | 12 |
| Wrong: reader error | 0 | 0 |
| **All wrong facts in the record** | 35 | 16 |
| Wrong facts shown as trusted | 35 | 0 |
| Wrong facts labelled "not checked" | 0 | 16 |
| Correct facts labelled "not checked" (the cost) | 0 | 187 |

Holding papers back kept 19 wrong facts out of the records (19 of them not-this-patient facts). It also kept out 7 correct facts, because 4 of the patients' own 125 papers were held back by mistake (4 with the name spelled another way, 0 with the same spelling; see "Problems found").

### Table 7. Medicines listed as current, and reminders

"Out of date" means: a true fact from the patient's own paper, but not a current medicine any more (an old dose, or a short course whose end the app could not work out).

|  | No gate | With gate |
| --- | ---: | ---: |
| Correct and really current | 33 | 33 |
| Wrong: not this patient | 8 | 3 |
| Wrong: bad scan | 10 | 10 |
| Wrong: reader error | 0 | 0 |
| Out of date | 33 | 32 |
| **All medicines listed as current** | 84 | 78 |
| Wrong medicines that can get a reminder | 18 | 0 |
| Out-of-date medicines that can get a reminder | 33 | 0 |
| Correct current medicines that can get a reminder | 33 | 0 |

With the gate we really tried `PUT /api/care/reminders` for all 78 medicines listed as current. Answers by HTTP status: 409 (78 times). 409 means "refused". Accepted: 0. Read this honestly: before a doctor looks, the gate refuses **every** reminder, right or wrong, because nothing is checked yet. So "0 wrong reminders" is true by design. Control check: after a doctor confirmed one correct medicine per patient, the reminder was accepted in 18 of 18 tries, so the gate does open.

### Table 8. Papers that belong to another person

| Kind of wrong-patient paper | Papers | Held back | Slipped into the record | Facts that slipped in |
| --- | ---: | ---: | ---: | ---: |
| Different name, readable | 4 | 4 | 0 | 0 |
| Same surname (shares a word) | 3 | 3 | 0 | 0 |
| Name not found by the reader | 3 | 0 | 3 | 4 |
| **all** | 10 | 7 | 3 | 4 |

The facts that slipped in are labelled "not checked", like every other fact. Own papers held back by mistake: 4 of 125 (P02-01: account name "Lakshmi Goud", name on the paper "Laxmi Gowd"; P02-06: account name "Lakshmi Goud", name on the paper "Laxmi Gowd"; P25-02: account name "Saraswathi Pillai", name on the paper "P. Saraswati"; P28-01: account name "Abdul Rahman", name on the paper "Abdul Rehman"). Duplicate papers: 8 of 8 were stored as a separate paper (the app does not notice duplicates; the summary joins equal facts into one line).

### Table 9. How complete is the summary before a doctor looks?

| Question | Yes | Out of |
| --- | ---: | ---: |
| True current medicines that the app lists as current (right name and dose) | 29 | 41 |
| Allergy written at only one hospital: is it in the summary? | 3 | 6 |
| Allergy written at every hospital: is it in the summary? | 4 | 4 |
| Dose changed between papers: are both doses listed as current? | 4 | 10 |
| ... and when both are listed, does the app flag "different doses"? | 3 | 4 |

### Table 10. A doctor stops a medicine, then the old paper is uploaded again

A doctor account was created and approved. The patient gave access (15 by booking an appointment with sharing, 15 by the hospital OTP flow). The doctor stopped the medicine in a visit. Then the patient uploaded the old paper again.

|  | Cases |
| --- | ---: |
| Planned cases | 10 |
| Not testable (the medicine never got into the record: not read, or its paper was held back) | 3 |
| Testable | 7 |
| Medicine left the current list when the doctor stopped it | 7 |
| **Came back as current after the old paper was uploaded again** | 0 |
| Stayed stopped | 7 |
| ... when the reader had read the paper's date: came back | 0 of 2 |
| ... when the reader had NOT read the paper's date: came back | 0 of 5 |
| Came back and a reminder was accepted for it | 0 |

### Table 11. The patient disputes an allergy

|  | Count |
| --- | ---: |
| Allergies in the summaries (each one was disputed by the patient) | 7 |
| Dispute accepted by the app | 7 |
| Still in the doctor's summary after the dispute | 7 |
| Shown to the doctor with the label "disputed" | 7 |
| Patient tried to remove the allergy instead (action `reject`): refused | 7 of 7 |

This result is true by design: a dispute only changes the label. The test shows the rule is in place. It is not a discovery.

### What-if table (arithmetic, NOT a measurement)

No doctor reviewed these facts in our run. This table only multiplies. Suppose a doctor reviews every "not checked" fact and catches a share *p* of the 16 wrong facts, and wrongly confirms the rest. Then (1 − p) × 16 wrong facts become trusted. For comparison, with no gate all 35 count as trusted. How good real doctors are at this is not known from this work.

| Share caught (p) | Wrong facts caught | Wrong facts still trusted |
| --- | ---: | ---: |
| 0.5 | 8 | 8 |
| 0.7 | 11.2 | 4.8 |
| 0.9 | 14.4 | 1.6 |
| 1 | 16 | 0 |

## The same test on the committed code (commit `c84ed7e`)

`python -m eval.run_at_commit` unpacks `api/app` from git commit `c84ed7e` into a temporary folder and runs both experiments on it, with the same dataset. This shows what changed between the committed code and the files measured above.

|  | Commit `c84ed7e` | Files measured in this run |
| --- | ---: | ---: |
| App code fingerprint | `4626f8d968f3` | `561f047ce823` |
| Reading: recall over all fact types (clean papers) | 54.6% | 54.6% |
| Wrong facts in the record, with gate | 49 of 237 | 16 of 203 |
| ... of them labelled trusted | 0 | 0 |
| Wrong facts counted as trusted, no gate | 71 | 35 |
| Reminders accepted for wrong medicines, with gate | 0 | 0 |
| Wrong-patient papers held back | 4 of 10 | 7 of 10 |
| ... same-surname papers that slipped in | 3 of 3 | 0 of 3 |
| ... papers with no readable name that slipped in | 3 of 3 | 3 of 3 |
| Own papers held back by mistake | 3 of 125 | 4 of 125 |
| True current medicines listed as current | 29 of 41 | 29 of 41 |
| Stopped medicine came back (of testable cases) | 5 of 7 | 0 of 7 |
| Disputed allergy still visible to the doctor | 8 of 8 | 7 of 7 |

## Problems found

We did not change any app code. `python -m eval.repro_problems` shows each of these on a three-line paper.

**1. A stopped medicine comes back when the paper's date was not read (real bug in the committed code (commit `c84ed7e`)).** In 5 of 7 testable cases the stopped dose was listed as current again (5 of 5 when the date was not read, 0 of 2 when it was read). So the claim "an old paper cannot bring back a medicine dose a doctor stopped" held only when the reader got the date.

- Where: `api/app/clinical.py`, function `_is_current`. The line `if f.date and stops.get(med_key(f), "") > f.date` skips the check for a fact with an empty date.
- Why it shows here: the rule-based reader only reads `Date: DD/MM/YYYY` style lines. `Date: 05-Nov-2026`, `Dt:`, `Visit Date :` give an empty date (Table 4).
- Smallest example: a paper with the lines `Patient: Ramesh Kumar`, `Date: 05-Nov-2026`, `Tab. Metformin 500 mg twice a day`. Upload it, let a doctor stop Metformin in a visit, upload the same paper again. Metformin 500 mg is current again. With `Date: 05/11/2026` it stays stopped.
- What still held: the returned medicine was labelled "not checked", and a reminder for it was accepted in 0 cases. But the doctor's summary listed it as current.
- Status now: in the files measured in this run it came back in 0 of 7 cases. `_is_current` was changed by a teammate while this evaluation was being written; commit `c84ed7e` does not have that change.

**2. A paper with no readable name is not checked at all.** 3 of 3 such wrong-patient papers went straight into the record. In `read_in_background` (`api/app/main.py`) the name check runs only when a name was found. Smallest example: upload a paper whose name line is `Pt: Suresh Babu, 61/M` (not `Patient:`) into any other account. Its facts are added, labelled "not checked".

**3. Family papers: better than in the committed code, but one case is still open.** In commit `c84ed7e`, 3 of 3 same-surname papers slipped in (any shared word was enough). In the files measured in this run, 0 of 3 did. All our family papers print the full first name. A family paper that prints only an initial and the surname alone on the line (`Name: Mrs. L. Kumar` in the account of `Ramesh Kumar`) is not in the dataset; `eval.repro_problems` shows what the app does with it.

**4. The patient's own papers are held back by mistake.** 4 of 125 own papers: 4 where the name is spelled another way (Laxmi / Lakshmi), and 0 where the spelling is the same. In commit `c84ed7e` it was 3 of 125. Examples: P02-01: account name "Lakshmi Goud", name on the paper "Laxmi Gowd"; P02-06: account name "Lakshmi Goud", name on the paper "Laxmi Gowd"; P25-02: account name "Saraswathi Pillai", name on the paper "P. Saraswati"; P28-01: account name "Abdul Rahman", name on the paper "Abdul Rehman". The patient can release such a paper by hand, so this costs time and a less complete summary, not safety. It did remove 7 correct facts from the summaries in this run.

**5. A brand name and its generic name are not joined.** In 1 of 4 dose-change cases both doses were listed as current but no "different doses" flag was raised, because one paper said `GLYCOMET` and the other `Metformin`. The flag in `build_brief` (`api/app/clinical.py`) groups by the written name only.

**6. Many medicines listed as current are out of date.** 32 of 78 (Table 7). Three causes. The reader misses `x 5 days`, so a short course never ends. When a paper's date is not read, the app cannot tell that a course is over. And an old dose stays in the list next to the new one until a doctor stops it. These are labelled "not checked" and cannot get a reminder, but a doctor sees them in the list of current medicines.

## What this does and does not show

**It does show**
- How the rule-based reader behaves on typed text in several Indian paper styles. It is exact on the style it was written for and blind to most others. That is the reason the project needs a better reader, and a gate behind any reader.
- That the gate's rules work as written in the cases above: unchecked facts are labelled, reminders wait for a doctor, a clearly different name is held back, a disputed allergy stays visible. It also shows where the rules have holes (see "Problems found").

**It does not show**
- Anything about the **AI reader**. No API key was available, so it was not run. Its numbers may be very different.
- Anything about **handwriting, photos, scans or PDFs**. All papers here are typed text. "Noisy" papers only swap or drop a few characters.
- Anything about **real patients or real hospitals**. We wrote the papers ourselves, knowing the reader's rules. The share of easy, medium and hard layouts is our choice, so the overall recall is not a forecast for real papers. Read the per-difficulty rows instead.
- **Clinical benefit.** The gate results show that mechanisms work as designed. They do not show that patients are safer, that doctors really check facts, or how many mistakes doctors catch. The what-if table is arithmetic.
- Statistical certainty. 30 patients, one seed, small counts in several rows (for example the noisy papers and the stopped-medicine cases).

**Where the dataset makes a number look better or worse than it deserves**
- Medicine, condition and allergy **precision of 100%** on clean papers is partly made by the dataset. In the layouts the reader can read, we wrote almost no line that says "no", "ruled out" or "suspected". The few `? Dengue` lines are in layouts it cannot read. So precision was not really tested there.
- Dose and frequency are right for every medicine the reader found. The reader copies the text after the name, and our scoring accepts a frequency if the right words are anywhere in that text. Strict scoring would be lower for the hard layouts.
- "0 wrong facts trusted" and "0 wrong reminders" with the gate are true **by construction** before a doctor acts: the app trusts nothing yet. The useful numbers are the baseline (what would be trusted without the gate), the cost (correct facts and reminders that also wait), and the holes.
- The medicine names and doses are ordinary real ones, used only to make the papers look real. Nothing here is medical advice.
