"""Writes RESULTS.md from results.json, so the text and the numbers cannot drift apart.

Run from api/:   python -m eval.report        (run_reading and run_gate also call this)
"""
import json

from .common import EVAL_DIR

TYPES = ("medicine", "lab", "condition", "allergy", "procedure")


def show(v):
    return "–" if v is None else f"{v:g}%" if isinstance(v, float) else str(v)


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(" --- " if i == 0 else " ---: " for i in range(len(head))) + "|"]
    return "\n".join(out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def type_rows(group, label=None):
    rows = []
    for t in TYPES:
        k = group["types"][t]
        if k["true"] or k["found"]:
            rows.append(([label] if label else []) + [t, k["true"], k["found"], k["correct"], show(k["precision_pct"]), show(k["recall_pct"])])
    return rows


def render(results) -> str:
    r, g = results["reading"], results["gate"]
    G = r["groups"]
    clean = G["clean/all"]
    ng, wg, wp, sm, d = g["no_gate"], g["with_gate"], g["wrong_patient_papers"], g["stopped_medicine"], g["dispute"]
    comp, own, ctl, ds = g["completeness_before_a_doctor_looks"], g["own_papers"], g["control_reminder_after_doctor_confirms"], r["dataset"]
    med, lab = clean["types"]["medicine"], clean["types"]["lab"]
    quick = " (QUICK RUN: only the first 5 patients)" if r["quick"] or g["quick"] else ""
    L = []
    add = L.append

    add(f"# MediBridge AI: evaluation results{quick}\n")
    add("This file is written by `python -m eval.report` from `results.json`. Do not edit it by hand.\n")
    g.setdefault("app_code_fingerprint", "unknown")
    r.setdefault("app_code_fingerprint", "unknown")
    if r["app_code_fingerprint"] != g["app_code_fingerprint"]:
        add(f"**Warning: Experiment 1 was run on app code `{r['app_code_fingerprint']}` and Experiment 2 on `{g['app_code_fingerprint']}`. Run both again.**\n")
    add(f"App code measured: the files in `api/app` at the time of the run (fingerprint `{g['app_code_fingerprint']}`). "
        "Teammates were changing `api/app` while this was written, so the numbers belong to that exact code. Run the commands below to measure the code you have.\n")
    old = results.get("earlier_code")
    few = lambda items, n=4: "; ".join(items[:n]) + (f"; and {len(items) - n} more (all are in `results.json`)" if len(items) > n else "")
    add("## Summary\n")
    add(f"1. **Reading.** On {clean['papers']} clean imaginary typed papers, the reader that is active now ({r['reader']}) found "
        f"{clean['all_types']['correct']} of {clean['all_types']['true']} true facts (recall {show(clean['all_types']['recall_pct'])}). "
        f"For medicines: precision {show(med['precision_pct'])}, recall {show(med['recall_pct'])}. For lab results: precision "
        f"{show(lab['precision_pct'])}, recall {show(lab['recall_pct'])}. It reads the simple layouts well and misses most of the others.")
    add(f"2. **Wrong facts.** After uploading {g['papers_uploaded']} papers for {g['patients']} imaginary patients, the records held "
        f"{wg['wrong_facts_in_record']} wrong or not-this-patient facts out of {wg['facts_in_record']}. With the gate, "
        f"{wg['wrong_facts_labelled_not_checked']} of them were labelled \"not checked\" and {wg['wrong_facts_labelled_trusted']} were labelled trusted. "
        f"Without the gate, {ng['wrong_facts_shown_as_trusted']} wrong facts would count as trusted.")
    add(f"3. **Reminders.** Without the gate, {ng['wrong_medicines_that_could_get_a_reminder']} wrong medicines could get a reminder. With the gate, "
        f"{wg['reminders_accepted_for_wrong_medicines']} of {wg['reminder_tries']} reminder tries succeeded for a wrong medicine. The cost: "
        f"{wg['reminders_refused_for_correct_current_medicines']} correct current medicines were also refused until a doctor checks them.")
    add(f"4. **Wrong-patient papers.** {wp['held_back']} of {wp['total']} were held back. {wp['slipped_into_record']} slipped into the record: "
        f"{wp['by_kind']['shared_name_word']['slipped_into_record']} because the names share a word, "
        f"{wp['by_kind']['name_not_readable']['slipped_into_record']} because the reader could not find the name on the paper.")
    add(f"5. **Stopped medicines.** After a doctor stopped a medicine, uploading the old paper again brought the medicine back as current in "
        f"{sm['came_back_after_old_paper_uploaded_again']} of {sm['testable']} cases"
        + (". This is a real problem in the app; see \"Problems found\"." if sm["came_back_after_old_paper_uploaded_again"] else
           f" (in the committed code of commit `{old['commit']}` it was {old['gate']['stopped_medicine']['came_back_after_old_paper_uploaded_again']} of "
           f"{old['gate']['stopped_medicine']['testable']}; see \"Problems found\")." if old and old["gate"]["stopped_medicine"]["came_back_after_old_paper_uploaded_again"] else ".")
        + f" A disputed allergy stayed visible to the doctor in {d['still_in_doctor_summary']} of {d['allergies_disputed']} cases.\n")

    add("## How to run it again\n")
    add("```bash\ncd api\nsource ../.venv/bin/activate        # or your own Python environment with api/requirements.txt\n"
        "python -m eval.make_records         # writes the imaginary dataset to eval/data/ (fixed seed)\n"
        "python -m eval.run_reading          # Experiment 1, updates eval/results.json\n"
        "python -m eval.run_gate             # Experiment 2, updates eval/results.json and this file\n"
        + (f"python -m eval.run_at_commit {old['commit']}   # optional: the same two experiments on that git commit, for comparison\n" if old else
           "python -m eval.run_at_commit        # optional: the same two experiments on the last git commit, for comparison\n") +
        "python -m eval.repro_problems       # smallest examples of the problems listed below\n"
        "python -m pytest eval/test_eval_smoke.py -q   # quick check on 5 patients\n```\n")
    add("Add `--quick` to run only the first 5 patients (results then go to a temporary folder). "
        "`python -m eval.run_reading --reader ai` uses the AI reader. It needs `ANTHROPIC_API_KEY`. Without the key it prints a message and stops. "
        "The scripts use their own temporary database, never `api/data`, and start no server. "
        "Each script takes well under a minute. The numbers are the same on every run.\n")

    add("## Words used here\n")
    add("- **Fact**: one thing copied from a paper: a medicine, a lab result, a condition (illness), an allergy or a procedure.\n"
        "- **Ground truth**: the list of facts that are really on each paper. We know it because we wrote the papers.\n"
        "- **Found**: the reader listed the fact. **Correct**: a found fact has the same type and name as a true fact on that paper.\n"
        "- **Precision**: of the facts the reader found, how many were right. **Recall**: of the true facts, how many it found.\n"
        "- **Not checked**: the app's label for a fact that no doctor has confirmed yet (`trust = unverified`). **Trusted**: confirmed by a doctor (`verified`).\n"
        "- **Trust gate**: the app's rules that stop an unchecked fact from being used as if it were true.\n"
        "- **Reader**: the part of the app that copies facts from a paper. Here it is the simple rule-based reader, not AI.\n"
        "- **Clean / noisy paper**: a noisy paper is a copy with one or two damaged letters or digits, like a bad scan.\n"
        "- **–** in a table means \"cannot be computed\" (for example precision when nothing was found).\n")

    add("## The imaginary dataset\n")
    c = ds["papers_in_dataset"]
    add(f"Everything is invented by `eval/make_records.py` (seed {ds['seed']}): {ds['patients_in_dataset']} patients, {ds['hospitals_and_labs']} hospitals and labs, "
        f"{c['papers']} typed papers from 2022 to 2026. {c['base']} are different papers. {c['wrong_patient']} are papers of another person put in the wrong account. "
        f"{c['duplicate']} are duplicates. {c['noisy']} are noisy copies. Each paper has a ground-truth file in `eval/data/truth/`.\n")
    add(table(["Difficulty", "Who writes like this", "What it looks like"], [
        ["easy", "H1, H2, lab H7", "`Patient: ...`, `Date: 05/11/2026`, `Tab. Metformin 500 mg twice a day for 30 days`, `HbA1c: 7.4 %`"],
        ["medium", "H3, H4 (also as a lab)", "`K/C/O DM2, HTN`, `Date: 05-Nov-2026` or `Dt:`, `T. Telmisartan 40mg 1-0-0 x 30 days`, `NKDA`, `HbA1c - 7.4 %`"],
        ["hard", "H5, H6, lab H8", "letterhead, brand names in capitals, tables, `TAB TELMA 40`, lab columns with reference ranges"]]) + "\n")
    if r["quick"]:
        add(f"This run used {r['patients']} patients and these papers: {ds['papers_of_these_patients']}.\n")

    # ------------------------------------------------------------------ Experiment 1
    add("## Experiment 1: reading accuracy\n")
    add(f"Reader: **{r['reader']}**. Papers: the {clean['papers']} different clean papers, then the noisy copies. "
        "Names are compared after simple clean-up (capital letters, spaces, `mg` spacing, known short forms such as DM2 = type 2 diabetes, "
        "brand = generic when the paper prints both). The exact rules are at the top of `eval/common.py`.\n")
    add("### Table 1. Clean papers, by type of fact\n")
    add(table(["Type", "True", "Found", "Correct", "Precision", "Recall"], type_rows(clean)
              + [["**all types**", clean["all_types"]["true"], clean["all_types"]["found"], clean["all_types"]["correct"],
                  show(clean["all_types"]["precision_pct"]), show(clean["all_types"]["recall_pct"])]]) + "\n")
    add("### Table 2. Clean papers, by layout difficulty\n")
    rows = []
    for level in ("easy", "medium", "hard"):
        if f"clean/difficulty/{level}" in G:
            rows += type_rows(G[f"clean/difficulty/{level}"], level)
    add(table(["Difficulty", "Type", "True", "Found", "Correct", "Precision", "Recall"], rows) + "\n")
    add("### Table 3. Clean papers: are the details right?\n")
    add("\"Of found\" counts only facts whose name was found. \"Of all true\" counts every true fact, so a missed fact counts as wrong.\n")
    rows = []
    for t, name in (("medicine", "Medicine"), ("lab", "Lab")):
        k = clean["types"][t]
        rows.append([f"{name} name", k["correct"], "–", "–", k["true"], show(k["recall_pct"])])
        for f, v in clean["field_accuracy"][t].items():
            rows.append([f"{name} {f}", v["right"], v["of_found_names"], show(v["of_found_names_pct"]), v["of_all_true"], show(v["of_all_true_pct"])])
    add(table(["Field", "Right", "Of found", "% of found", "Of all true", "% of all true"], rows) + "\n")
    add("### Table 4. Clean papers: patient name and date of the paper\n")
    add("These two matter for the gate. The name check needs the name. The stopped-medicine rule needs the date.\n")
    rows = [[level, G[k]["papers"], G[k]["name_read"], G[k]["date_right"]] for level in ("easy", "medium", "hard")
            if (k := f"clean/difficulty/{level}") in G]
    add(table(["Difficulty", "Papers", "Name read", "Date read correctly"], rows + [["**all**", clean["papers"], clean["name_read"], clean["date_right"]]]) + "\n")
    if "noisy/against_true_values" in G:
        add("### Table 5. Noisy copies (bad scans) next to their clean originals\n")
        add("\"Key right\" means the name is right and also the dose (medicine) or the value and unit (lab). "
            "\"Literally\" compares with what the damaged paper says. \"True\" compares with what the paper should say.\n")
        rows = []
        for label, key in (("clean originals", "noisy/their_clean_originals"), ("noisy copies, against the true values", "noisy/against_true_values"),
                           ("noisy copies, against what the paper literally says", "noisy/against_what_the_paper_literally_says")):
            for t in ("medicine", "lab"):
                k = G[key]["types"][t]
                rows.append([label, t, k["true"], k["found"], k["correct"], k["key_right"], show(k["key_right_recall_pct"])])
        add(table(["Papers", "Type", "True", "Found", "Name correct", "Key right", "Key right, % of true"], rows) + "\n")
        add(f"There are only {G['noisy/against_true_values']['papers']} noisy papers, so these numbers are small.\n")
    if r["extra_facts_not_on_the_paper"]:
        add("### Extra \"facts\" the reader made from lines that are not facts\n")
        add(table(["Type", "Name", "Times"], [[x["type"], f"`{x['name']}`", x["times"]] for x in r["extra_facts_not_on_the_paper"]]) + "\n")

    # ------------------------------------------------------------------ Experiment 2
    add("## Experiment 2: error control (the trust gate)\n")
    add(f"Every imaginary patient got an account in the real app, in this process. Their papers were uploaded in date order "
        f"({g['papers_uploaded']} uploads, reader: {g['reader']}). The numbers in Tables 6 to 9 were measured **before any doctor looked at anything**.\n")
    add("A fact in the record is **wrong** when it is one of these:\n"
        "- **not this patient**: it comes from a paper that belongs to another person;\n"
        "- **bad scan**: it copies a damaged dose, name or value from a noisy paper;\n"
        "- **reader error**: the reader made a fact that is not on the paper.\n")
    add("**No gate** is a baseline for counting. The same papers go into a second account. Papers that the name check held back are released. "
        "Then every fact counts as trusted and every current medicine counts as allowed a reminder. **With gate** is the app as it is.\n")
    add("### Table 6. Wrong facts in the records\n")
    rows = [[label, ng["facts_by_class"][c], wg["facts_by_class"][c]] for label, c in
            (("Correct facts", "correct"), ("Wrong: not this patient", "not_this_patient"), ("Wrong: bad scan", "bad_scan"), ("Wrong: reader error", "reader_error"))]
    rows += [["**All wrong facts in the record**", ng["wrong_facts_shown_as_trusted"], wg["wrong_facts_in_record"]],
             ["Wrong facts shown as trusted", ng["wrong_facts_shown_as_trusted"], wg["wrong_facts_labelled_trusted"]],
             ["Wrong facts labelled \"not checked\"", 0, wg["wrong_facts_labelled_not_checked"]],
             ["Correct facts labelled \"not checked\" (the cost)", 0, wg["correct_facts_labelled_not_checked"]]]
    add(table(["", "No gate", "With gate"], rows) + "\n")
    add(f"Holding papers back kept {wg['wrong_facts_kept_out_by_holding_papers_back']} wrong facts out of the records "
        f"({ng['facts_by_class']['not_this_patient'] - wg['facts_by_class']['not_this_patient']} of them not-this-patient facts). "
        f"It also kept out {ng['facts_by_class']['correct'] - wg['facts_by_class']['correct']} correct facts, because "
        f"{own['held_back_by_mistake']} of the patients' own {own['total']} papers were held back by mistake "
        f"({own['held_back_name_spelled_another_way']} with the name spelled another way, {own['held_back_name_spelled_the_same']} with the same spelling; see \"Problems found\").\n")
    add("### Table 7. Medicines listed as current, and reminders\n")
    add("\"Out of date\" means: a true fact from the patient's own paper, but not a current medicine any more "
        "(an old dose, or a short course whose end the app could not work out).\n")
    names = (("Correct and really current", "correct"), ("Wrong: not this patient", "not_this_patient"), ("Wrong: bad scan", "bad_scan"),
             ("Wrong: reader error", "reader_error"), ("Out of date", "outdated"))
    rows = [[label, ng["current_medicines_by_class"][c], wg["current_medicines_by_class"][c]] for label, c in names]
    rows += [["**All medicines listed as current**", ng["current_medicines"], wg["current_medicines"]],
             ["Wrong medicines that can get a reminder", ng["wrong_medicines_that_could_get_a_reminder"], wg["reminders_accepted_for_wrong_medicines"]],
             ["Out-of-date medicines that can get a reminder", ng["outdated_medicines_that_could_get_a_reminder"], wg["reminders_accepted_for_outdated_medicines"]],
             ["Correct current medicines that can get a reminder", ng["current_medicines_by_class"]["correct"],
              wg["current_medicines_by_class"]["correct"] - wg["reminders_refused_for_correct_current_medicines"]]]
    add(table(["", "No gate", "With gate"], rows) + "\n")
    add(f"With the gate we really tried `PUT /api/care/reminders` for all {wg['reminder_tries']} medicines listed as current. "
        "Answers by HTTP status: " + ", ".join(f"{k} ({v} times)" for k, v in wg["reminder_tries_by_http_status"].items())
        + f". 409 means \"refused\". Accepted: {wg['reminders_accepted']}. "
        "Read this honestly: before a doctor looks, the gate refuses **every** reminder, right or wrong, because nothing is checked yet. "
        f"So \"0 wrong reminders\" is true by design. Control check: after a doctor confirmed one correct medicine per patient, the reminder was accepted in "
        f"{ctl['accepted']} of {ctl['tries']} tries, so the gate does open.\n")
    add("### Table 8. Papers that belong to another person\n")
    kinds = (("Different name, readable", "different_name"), ("Same surname (shares a word)", "shared_name_word"), ("Name not found by the reader", "name_not_readable"))
    rows = [[label, wp["by_kind"][k]["papers"], wp["by_kind"][k]["held_back"], wp["by_kind"][k]["slipped_into_record"],
             wp["by_kind"][k]["facts_slipped_into_record"]] for label, k in kinds]
    add(table(["Kind of wrong-patient paper", "Papers", "Held back", "Slipped into the record", "Facts that slipped in"],
              rows + [["**all**", wp["total"], wp["held_back"], wp["slipped_into_record"], sum(wp["by_kind"][k]["facts_slipped_into_record"] for _, k in kinds)]]) + "\n")
    add("The facts that slipped in are labelled \"not checked\", like every other fact. "
        f"Own papers held back by mistake: {own['held_back_by_mistake']} of {own['total']}"
        + (" (" + few(own["examples"]) + ")." if own["examples"] else ".")
        + f" Duplicate papers: {g['duplicates']['stored_as_a_separate_paper']} of {g['duplicates']['uploaded']} were stored as a separate paper "
          "(the app does not notice duplicates; the summary joins equal facts into one line).\n")
    add("### Table 9. How complete is the summary before a doctor looks?\n")
    a1, a2, dc = comp["allergy_written_at_one_hospital"], comp["allergy_written_at_every_hospital"], comp["dose_change"]
    add(table(["Question", "Yes", "Out of"], [
        ["True current medicines that the app lists as current (right name and dose)", comp["shown_as_current"], comp["true_current_medicines"]],
        ["Allergy written at only one hospital: is it in the summary?", a1["in_summary"], a1["patients"]],
        ["Allergy written at every hospital: is it in the summary?", a2["in_summary"], a2["patients"]],
        ["Dose changed between papers: are both doses listed as current?", dc["both_doses_listed_as_current"], dc["patients"]],
        ["... and when both are listed, does the app flag \"different doses\"?", dc["both_listed_and_flagged"], dc["both_doses_listed_as_current"]]]) + "\n")
    add("### Table 10. A doctor stops a medicine, then the old paper is uploaded again\n")
    add(f"A doctor account was created and approved. The patient gave access ({g['consent']['by_appointment']} by booking an appointment with sharing, "
        f"{g['consent']['by_otp']} by the hospital OTP flow). The doctor stopped the medicine in a visit. Then the patient uploaded the old paper again.\n")
    add(table(["", "Cases"], [
        ["Planned cases", sm["cases"]],
        ["Not testable (the medicine never got into the record: not read, or its paper was held back)", sm["not_testable_medicine_never_read"]],
        ["Testable", sm["testable"]],
        ["Medicine left the current list when the doctor stopped it", sm["stopped_by_doctor_ok"]],
        ["**Came back as current after the old paper was uploaded again**", sm["came_back_after_old_paper_uploaded_again"]],
        ["Stayed stopped", sm["stayed_stopped"]],
        ["... when the reader had read the paper's date: came back", f"{sm['when_paper_date_was_read']['came_back']} of {sm['when_paper_date_was_read']['cases']}"],
        ["... when the reader had NOT read the paper's date: came back", f"{sm['when_paper_date_was_not_read']['came_back']} of {sm['when_paper_date_was_not_read']['cases']}"],
        ["Came back and a reminder was accepted for it", sm["came_back_and_reminder_accepted"]]]) + "\n")
    add("### Table 11. The patient disputes an allergy\n")
    add(table(["", "Count"], [
        ["Allergies in the summaries (each one was disputed by the patient)", d["allergies_disputed"]],
        ["Dispute accepted by the app", d["dispute_accepted"]],
        ["Still in the doctor's summary after the dispute", d["still_in_doctor_summary"]],
        ["Shown to the doctor with the label \"disputed\"", d["shown_to_doctor_as_disputed"]],
        ["Patient tried to remove the allergy instead (action `reject`): refused", f"{d['patient_remove_refused']} of {d['patient_tries_to_remove']}"]]) + "\n")
    add("This result is true by design: a dispute only changes the label. The test shows the rule is in place. It is not a discovery.\n")
    w = g["what_if_arithmetic"]
    add("### What-if table (arithmetic, NOT a measurement)\n")
    add(f"No doctor reviewed these facts in our run. This table only multiplies. Suppose a doctor reviews every \"not checked\" fact and catches a share *p* of the "
        f"{w['wrong_facts_in_record_with_gate']} wrong facts, and wrongly confirms the rest. Then (1 − p) × {w['wrong_facts_in_record_with_gate']} wrong facts become trusted. "
        f"For comparison, with no gate all {w['no_gate_wrong_facts_trusted']} count as trusted. How good real doctors are at this is not known from this work.\n")
    add(table(["Share caught (p)", "Wrong facts caught", "Wrong facts still trusted"],
              [[f"{x['doctor_catches_share']:g}", f"{x['wrong_facts_caught']:g}", f"{x['wrong_facts_still_trusted']:g}"] for x in w["rows"]]) + "\n")

    # ------------------------------------------------------------------ Earlier code
    if old:
        og, orr = old["gate"], old["reading"]
        osm, owp, oown = og["stopped_medicine"], og["wrong_patient_papers"], og["own_papers"]
        add(f"## The same test on the committed code (commit `{old['commit']}`)\n")
        add(f"`python -m eval.run_at_commit` unpacks `api/app` from git commit `{old['commit']}` into a temporary folder and runs both experiments on it, "
            "with the same dataset. This shows what changed between the committed code and the files measured above.\n")
        frac = lambda a, b: f"{a} of {b}"
        rows = [
            ["App code fingerprint", f"`{og['app_code_fingerprint']}`", f"`{g['app_code_fingerprint']}`"],
            ["Reading: recall over all fact types (clean papers)", show(orr["groups"]["clean/all"]["all_types"]["recall_pct"]), show(clean["all_types"]["recall_pct"])],
            ["Wrong facts in the record, with gate", frac(og["with_gate"]["wrong_facts_in_record"], og["with_gate"]["facts_in_record"]), frac(wg["wrong_facts_in_record"], wg["facts_in_record"])],
            ["... of them labelled trusted", og["with_gate"]["wrong_facts_labelled_trusted"], wg["wrong_facts_labelled_trusted"]],
            ["Wrong facts counted as trusted, no gate", og["no_gate"]["wrong_facts_shown_as_trusted"], ng["wrong_facts_shown_as_trusted"]],
            ["Reminders accepted for wrong medicines, with gate", og["with_gate"]["reminders_accepted_for_wrong_medicines"], wg["reminders_accepted_for_wrong_medicines"]],
            ["Wrong-patient papers held back", frac(owp["held_back"], owp["total"]), frac(wp["held_back"], wp["total"])],
            ["... same-surname papers that slipped in", frac(owp["by_kind"]["shared_name_word"]["slipped_into_record"], owp["by_kind"]["shared_name_word"]["papers"]),
             frac(wp["by_kind"]["shared_name_word"]["slipped_into_record"], wp["by_kind"]["shared_name_word"]["papers"])],
            ["... papers with no readable name that slipped in", frac(owp["by_kind"]["name_not_readable"]["slipped_into_record"], owp["by_kind"]["name_not_readable"]["papers"]),
             frac(wp["by_kind"]["name_not_readable"]["slipped_into_record"], wp["by_kind"]["name_not_readable"]["papers"])],
            ["Own papers held back by mistake", frac(oown["held_back_by_mistake"], oown["total"]), frac(own["held_back_by_mistake"], own["total"])],
            ["True current medicines listed as current", frac(og["completeness_before_a_doctor_looks"]["shown_as_current"], og["completeness_before_a_doctor_looks"]["true_current_medicines"]),
             frac(comp["shown_as_current"], comp["true_current_medicines"])],
            ["Stopped medicine came back (of testable cases)", frac(osm["came_back_after_old_paper_uploaded_again"], osm["testable"]),
             frac(sm["came_back_after_old_paper_uploaded_again"], sm["testable"])],
            ["Disputed allergy still visible to the doctor", frac(og["dispute"]["still_in_doctor_summary"], og["dispute"]["allergies_disputed"]),
             frac(d["still_in_doctor_summary"], d["allergies_disputed"])],
        ]
        add(table(["", f"Commit `{old['commit']}`", "Files measured in this run"], rows) + "\n")

    # ------------------------------------------------------------------ Problems
    add("## Problems found\n")
    add("We did not change any app code. `python -m eval.repro_problems` shows each of these on a three-line paper.\n")
    n = 0
    old_back = old["gate"]["stopped_medicine"]["came_back_after_old_paper_uploaded_again"] if old else 0
    if sm["came_back_after_old_paper_uploaded_again"] or old_back:
        n += 1
        which = sm if sm["came_back_after_old_paper_uploaded_again"] else old["gate"]["stopped_medicine"]
        where = "in the files measured in this run" if sm["came_back_after_old_paper_uploaded_again"] else f"in the committed code (commit `{old['commit']}`)"
        add(f"**{n}. A stopped medicine comes back when the paper's date was not read (real bug {where}).** "
            f"In {which['came_back_after_old_paper_uploaded_again']} of {which['testable']} testable cases the stopped dose was listed as current again "
            f"({which['when_paper_date_was_not_read']['came_back']} of {which['when_paper_date_was_not_read']['cases']} when the date was not read, "
            f"{which['when_paper_date_was_read']['came_back']} of {which['when_paper_date_was_read']['cases']} when it was read). "
            "So the claim \"an old paper cannot bring back a medicine dose a doctor stopped\" held only when the reader got the date.\n")
        add("- Where: `api/app/clinical.py`, function `_is_current`. The line `if f.date and stops.get(med_key(f), \"\") > f.date` skips the check for a fact with an empty date.\n"
            "- Why it shows here: the rule-based reader only reads `Date: DD/MM/YYYY` style lines. `Date: 05-Nov-2026`, `Dt:`, `Visit Date :` give an empty date (Table 4).\n"
            "- Smallest example: a paper with the lines `Patient: Ramesh Kumar`, `Date: 05-Nov-2026`, `Tab. Metformin 500 mg twice a day`. Upload it, let a doctor stop Metformin "
            "in a visit, upload the same paper again. Metformin 500 mg is current again. With `Date: 05/11/2026` it stays stopped.\n"
            f"- What still held: the returned medicine was labelled \"not checked\", and a reminder for it was accepted in {which['came_back_and_reminder_accepted']} cases. "
            "But the doctor's summary listed it as current.\n"
            + (f"- Status now: in the files measured in this run it came back in {sm['came_back_after_old_paper_uploaded_again']} of {sm['testable']} cases. "
               f"`_is_current` was changed by a teammate while this evaluation was being written; commit `{old['commit']}` does not have that change.\n" if not sm["came_back_after_old_paper_uploaded_again"] else ""))
    slipped_name = wp["by_kind"]["name_not_readable"]["slipped_into_record"]
    if slipped_name:
        n += 1
        add(f"**{n}. A paper with no readable name is not checked at all.** {slipped_name} of {wp['by_kind']['name_not_readable']['papers']} such wrong-patient papers "
            "went straight into the record. In `read_in_background` (`api/app/main.py`) the name check runs only when a name was found. "
            "Smallest example: upload a paper whose name line is `Pt: Suresh Babu, 61/M` (not `Patient:`) into any other account. Its facts are added, labelled \"not checked\".\n")
    shared = wp["by_kind"]["shared_name_word"]
    if shared["slipped_into_record"]:
        n += 1
        add(f"**{n}. The name check passes a family member's paper (known weakness).** "
            f"{shared['slipped_into_record']} of {shared['papers']} same-surname papers slipped in. "
            "Example: a paper for `Mrs. Lakshmi Goud` in the account of `Ramesh Goud`.\n")
    elif old and old["gate"]["wrong_patient_papers"]["by_kind"]["shared_name_word"]["slipped_into_record"]:
        n += 1
        o = old["gate"]["wrong_patient_papers"]["by_kind"]["shared_name_word"]
        add(f"**{n}. Family papers: better than in the committed code, but one case is still open.** In commit `{old['commit']}`, {o['slipped_into_record']} of {o['papers']} "
            f"same-surname papers slipped in (any shared word was enough). In the files measured in this run, {shared['slipped_into_record']} of {shared['papers']} did. "
            "All our family papers print the full first name. A family paper that prints only an initial and the surname alone on the line "
            "(`Name: Mrs. L. Kumar` in the account of `Ramesh Kumar`) is not in the dataset; `eval.repro_problems` shows what the app does with it.\n")
    if own["held_back_by_mistake"]:
        n += 1
        add(f"**{n}. The patient's own papers are held back by mistake.** {own['held_back_by_mistake']} of {own['total']} own papers: "
            f"{own['held_back_name_spelled_another_way']} where the name is spelled another way (Laxmi / Lakshmi), and {own['held_back_name_spelled_the_same']} where the spelling is the same. "
            + (f"In commit `{old['commit']}` it was {old['gate']['own_papers']['held_back_by_mistake']} of {old['gate']['own_papers']['total']}. " if old else "")
            + "Examples: " + few(own["examples"]) + ". "
            + ("For the same-spelling cases the cause is in two places together. The rule-based reader keeps the whole rest of the line as the name "
               "(`Mr. R. Goud     Age/Sex: 57/M`), and `same_person` in `api/app/main.py` then compares those extra words too. " if own["held_back_name_spelled_the_same"] else "")
            + "The patient can release such a paper by hand, so this costs time and a less complete summary, not safety. "
              f"It did remove {ng['facts_by_class']['correct'] - wg['facts_by_class']['correct']} correct facts from the summaries in this run.\n")
    if dc["both_doses_listed_as_current"] != dc["both_listed_and_flagged"]:
        n += 1
        add(f"**{n}. A brand name and its generic name are not joined.** In {dc['both_doses_listed_as_current'] - dc['both_listed_and_flagged']} of "
            f"{dc['both_doses_listed_as_current']} dose-change cases both doses were listed as current but no \"different doses\" flag was raised, "
            "because one paper said `GLYCOMET` and the other `Metformin`. The flag in `build_brief` (`api/app/clinical.py`) groups by the written name only.\n")
    extras = [x for x in r["extra_facts_not_on_the_paper"] if x["type"] == "lab"]
    if extras:
        n += 1
        add(f"**{n}. The rule-based reader turns `Age: 55 Y` and `Weight: 74 kg` lines into lab results.** "
            f"{sum(x['times'] for x in extras)} such extra \"lab results\" on the clean papers (Table 1, lab precision {show(lab['precision_pct'])}). "
            "Any line of the form `Word: number unit` matches the `LAB` pattern in `api/app/ai.py`.\n")
    outdated = wg["current_medicines_by_class"]["outdated"]
    if outdated:
        n += 1
        add(f"**{n}. Many medicines listed as current are out of date.** {outdated} of {wg['current_medicines']} (Table 7). Three causes. "
            "The reader misses `x 5 days`, so a short course never ends. When a paper's date is not read, the app cannot tell that a course is over. "
            "And an old dose stays in the list next to the new one until a doctor stops it. "
            "These are labelled \"not checked\" and cannot get a reminder, but a doctor sees them in the list of current medicines.\n")
    if not n:
        add("None in this run.\n")

    # ------------------------------------------------------------------ Limits
    add("## What this does and does not show\n")
    add("**It does show**\n"
        "- How the rule-based reader behaves on typed text in several Indian paper styles. It is exact on the style it was written for and blind to most others. "
        "That is the reason the project needs a better reader, and a gate behind any reader.\n"
        "- That the gate's rules work as written in the cases above: unchecked facts are labelled, reminders wait for a doctor, a clearly different name is held back, "
        "a disputed allergy stays visible. It also shows where the rules have holes (see \"Problems found\").\n")
    add("**It does not show**\n"
        "- Anything about the **AI reader**. No API key was available, so it was not run. Its numbers may be very different.\n"
        "- Anything about **handwriting, photos, scans or PDFs**. All papers here are typed text. \"Noisy\" papers only swap or drop a few characters.\n"
        "- Anything about **real patients or real hospitals**. We wrote the papers ourselves, knowing the reader's rules. "
        "The share of easy, medium and hard layouts is our choice, so the overall recall is not a forecast for real papers. Read the per-difficulty rows instead.\n"
        "- **Clinical benefit.** The gate results show that mechanisms work as designed. They do not show that patients are safer, "
        "that doctors really check facts, or how many mistakes doctors catch. The what-if table is arithmetic.\n"
        "- Statistical certainty. 30 patients, one seed, small counts in several rows (for example the noisy papers and the stopped-medicine cases).\n")
    add("**Where the dataset makes a number look better or worse than it deserves**\n"
        f"- Medicine, condition and allergy **precision of {show(med['precision_pct'])}** on clean papers is partly made by the dataset. In the layouts the reader can read, "
        "we wrote almost no line that says \"no\", \"ruled out\" or \"suspected\". The few `? Dengue` lines are in layouts it cannot read. So precision was not really tested there.\n"
        "- Dose and frequency are right for every medicine the reader found. The reader copies the text after the name, and our scoring accepts a frequency if the right words "
        "are anywhere in that text. Strict scoring would be lower for the hard layouts.\n"
        "- \"0 wrong facts trusted\" and \"0 wrong reminders\" with the gate are true **by construction** before a doctor acts: the app trusts nothing yet. "
        "The useful numbers are the baseline (what would be trusted without the gate), the cost (correct facts and reminders that also wait), and the holes.\n"
        "- The medicine names and doses are ordinary real ones, used only to make the papers look real. Nothing here is medical advice.\n")
    return "\n".join(L)


if __name__ == "__main__":
    results = json.loads((EVAL_DIR / "results.json").read_text())
    (EVAL_DIR / "RESULTS.md").write_text(render(results))
    print(f"Wrote {EVAL_DIR / 'RESULTS.md'}")
