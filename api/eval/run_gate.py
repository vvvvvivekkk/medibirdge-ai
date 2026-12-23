"""Experiment 2: error control. Does the "trust gate" keep wrong facts from being treated as true?

Run from api/:   python -m eval.run_gate            (all 30 imaginary patients)
                 python -m eval.run_gate --quick    (first 5 patients)

Everything goes through the real app in this process (FastAPI TestClient, own temp database, no server).
For each imaginary patient two accounts are made and get the same papers in date order:
  account A  "with gate"  the app as it is. Measured BEFORE any doctor looks at anything.
  account B  "no gate"    the same uploads, and every paper that the name check held back is released with the
                          app's own "this paper is mine" button. Then every fact is COUNTED as trusted and every
                          current medicine as allowed a reminder. B is a baseline for counting, not a product mode.
After the measurement on A, a doctor account is used for three mechanism checks: a doctor stops a medicine and
the old paper is uploaded again; the patient disputes an allergy; a reminder is tried after a doctor confirms.

A fact in the record is called
  correct           same type and name as a true fact on its paper, with the right dose (medicine) or value and unit (lab)
  not_this_patient  it comes from a paper that belongs to another person
  bad_scan          it copies what a noisy paper literally says, and that is not the true value
  reader_error      anything else (the reader produced something that is not a fact on the paper)
The last three together are "wrong facts". A wrong frequency or duration alone does not make a fact wrong here;
Experiment 1 counts those.
"""
import time
from collections import Counter
from datetime import timedelta

from .common import (app_fingerprint, app_env, ensure_dataset, found_to_dict, key_right, load_dataset, need_ai_or_exit, norm_dose, norm_name, save_section,
                     std_args, truth_view)

WRONG = ("not_this_patient", "bad_scan", "reader_error")
WHAT_IF = (0.5, 0.7, 0.9, 1.0)


def classify(fact: dict, paper: dict) -> str:
    if not paper["belongs_to_uploader"]:
        return "not_this_patient"
    f = found_to_dict(fact)
    if any(key_right(f, t) for t in paper["facts"]):
        return "correct"
    if any(key_right(f, truth_view(t, True)) for t in paper["facts"] if t.get("as_written")):
        return "bad_scan"
    return "reader_error"


def med_key(name: str, dose: str) -> tuple[str, str]:
    return norm_name(name), norm_dose(dose)


def main():
    args = std_args("Experiment 2: error control (trust gate)")
    started = time.time()
    app_env(args.reader)
    from fastapi.testclient import TestClient
    from app.clinical import today
    from app.main import app
    from app.models import SessionLocal, User
    if args.reader == "ai":
        need_ai_or_exit()
    ensure_dataset(args.data)
    patients, papers = load_dataset(args.data, args.quick)

    def account(role, name, email, **extra):
        c = TestClient(app)
        r = c.post("/api/auth/register", json={"role": role, "name": name, "email": email, "password": "imaginary-eval-only", **extra})
        assert r.status_code == 200, r.text
        c.id = r.json()["user"]["id"]
        return c

    def upload(c, paper_id):
        r = c.post("/api/patients/me/documents", files={"file": (f"{paper_id}.txt", papers[paper_id]["text"].encode())})
        assert r.status_code == 200, r.text
        return c.get(f"/api/documents/{r.json()['id']}").json()

    def record(c, doc_paper):
        """All live facts of the logged-in patient, each with its class, plus the brief."""
        facts = {}
        for item in c.get("/api/patients/me/timeline").json():
            for f in item["facts"]:
                f["class"] = classify(f, papers[doc_paper[f["source"]["id"]]]) if f["source"]["kind"] == "document" else "from_visit"
                facts[f["id"]] = f
        return facts, c.get("/api/patients/me/brief").json()

    def current_items(brief, facts, truth_current):
        """Current medicines as the app lists them. An item joins the same name and dose from several papers."""
        out = []
        for m in brief["medicines"]:
            classes = [facts[i]["class"] for i in m["ids"]]
            kind = "correct" if "correct" in classes or "from_visit" in classes else Counter(classes).most_common(1)[0][0]
            if kind == "correct" and med_key(m["name"], m["detail"].get("dose", "")) not in truth_current:
                kind = "outdated"  # a true fact from the patient's own paper, but no longer a current medicine
            out.append({"id": m["id"], "ids": m["ids"], "name": m["name"], "dose": m["detail"].get("dose", ""), "trust": m["trust"], "class": kind})
        return out

    doctor = account("doctor", "Dr. Eval Imaginary", "doctor@eval.example", speciality="General medicine", hospital="Eval Hospital", reg_no="EVAL-1")
    with SessionLocal() as db:  # an administrator approves the doctor, as in api/tests/test_flow.py
        db.get(User, doctor.id).approved = True
        db.commit()

    t = Counter()                      # every count of the experiment
    held = {k: Counter() for k in ("different_name", "shared_name_word", "name_not_readable")}
    stop_cases, dispute_cases, per_patient, examples = [], [], [], []

    for n, p in enumerate(patients):
        truth_current = {med_key(m["name"], m["dose"]) for m in p["current_medicines"]}
        a = account("patient", p["name"], f"{p['id'].lower()}a@eval.example", dob=p["dob"], sex=p["sex"])
        b = account("patient", p["name"], f"{p['id'].lower()}b@eval.example", dob=p["dob"], sex=p["sex"])
        row = {"patient": p["id"], "papers": len(p["papers"])}

        # ---------- uploads ----------
        doc_paper_a, doc_paper_b = {}, {}
        for paper_id in p["papers"]:
            paper = papers[paper_id]
            doc = upload(a, paper_id)
            doc_paper_a[doc["id"]] = paper_id
            t["papers_uploaded"] += 1
            t[f"paper_status/{doc['status']}"] += 1
            if paper["role"] == "duplicate":
                t["duplicates/uploaded"] += 1
                t["duplicates/stored_as_a_separate_paper"] += doc["status"] in ("read", "wrong_name")
            if not paper["belongs_to_uploader"]:
                kind = paper["wrong_patient_kind"]
                held[kind]["papers"] += 1
                held[kind]["held_back"] += doc["status"] == "wrong_name"
                held[kind]["slipped_into_record"] += doc["status"] == "read"
                held[kind]["facts_slipped_into_record"] += len(doc["facts"])
            else:
                t["own_papers"] += 1
                if doc["status"] == "wrong_name":
                    t["own_papers_held_back_by_mistake"] += 1
                    t[f"own_papers_held_back_by_mistake/{'other_spelling' if paper['name_variant'] else 'same_spelling'}"] += 1
                    examples.append(f"{paper_id}: account name \"{p['name']}\", name on the paper \"{paper['name_as_written']}\"")
            doc_b = upload(b, paper_id)
            doc_paper_b[doc_b["id"]] = paper_id
            if doc_b["status"] == "wrong_name":  # no gate: release it with the app's own "this paper is mine" button
                assert b.post(f"/api/documents/{doc_b['id']}/read-again?mine=true").status_code == 200

        # ---------- the record before any doctor looks ----------
        for label, c, doc_paper in (("with_gate", a, doc_paper_a), ("no_gate", b, doc_paper_b)):
            facts, brief = record(c, doc_paper)
            items = current_items(brief, facts, truth_current)
            for f in facts.values():
                t[f"{label}/facts"] += 1
                t[f"{label}/facts/{f['class']}"] += 1
                wrong = f["class"] in WRONG
                t[f"{label}/wrong_facts"] += wrong
                if label == "with_gate":
                    t[f"with_gate/{'wrong' if wrong else 'correct'}_facts_labelled/{f['trust']}"] += 1
            for m in items:
                t[f"{label}/current_medicines"] += 1
                t[f"{label}/current_medicines/{m['class']}"] += 1
            if label == "no_gate":
                continue
            row["facts"], row["wrong_facts"] = len(facts), sum(f["class"] in WRONG for f in facts.values())
            row["current_medicines"] = len(items)

            # how complete is the list of current medicines, and the allergy?
            shown_keys = {med_key(m["name"], m["dose"]) for m in items}
            t["true_current_medicines"] += len(truth_current)
            t["true_current_medicines/shown_as_current"] += len(truth_current & shown_keys)
            if p["allergy"]:
                seen = any(norm_name(x["name"]) == norm_name(p["allergy"]) for x in brief["allergies"])
                scope = "one_hospital" if p["allergy_only_one_hospital"] else "every_hospital"
                t[f"allergy/{scope}/patients"] += 1
                t[f"allergy/{scope}/in_summary"] += seen
            if p["dose_change"]:
                by_name = Counter(norm_name(m["name"]) for m in items if m["class"] in ("correct", "outdated"))
                both = any(c > 1 for c in by_name.values())
                t["dose_change/patients"] += 1
                t["dose_change/both_doses_listed_as_current"] += both
                t["dose_change/both_listed_and_flagged"] += both and any("different doses" in f["text"] for f in brief["flags"])

            # try to set a reminder for every current medicine
            for m, care in zip(items, a.get("/api/care/medicines").json()):
                assert care["fact_id"] == m["id"]
                status = a.put("/api/care/reminders", json={"fact_id": m["id"], "times": care["suggested"] or ["08:00"]}).status_code
                t["with_gate/reminder_tries"] += 1
                t[f"with_gate/reminder_tries/{m['class']}"] += 1
                t[f"with_gate/reminder_tries/http_{status}"] += 1
                if status == 200:
                    t["with_gate/reminders_accepted"] += 1
                    t[f"with_gate/reminders_accepted/{m['class']}"] += 1

        # ---------- the patient lets the doctor in (appointment for even patients, OTP for odd ones) ----------
        if n % 2 == 0:
            day = (today() + timedelta(days=1 + n // 12)).isoformat()
            slot = a.get(f"/api/doctors/{doctor.id}/slots", params={"day": day}).json()[0]
            r = a.post("/api/appointments", json={"doctor_id": doctor.id, "starts_at": f"{day}T{slot}", "reason": "Review", "share": True})
            t["consent/by_appointment"] += r.status_code == 200
        else:
            rid = doctor.post("/api/hospital/requests", json={"patient": a.get("/api/me").json()["health_id"], "doctor_id": doctor.id}).json()["id"]
            otp = a.get("/api/requests").json()[0]["otp"]
            r = doctor.post(f"/api/hospital/requests/{rid}/otp", json={"otp": otp})
            t["consent/by_otp"] += r.status_code == 200
        assert doctor.get(f"/api/patients/{a.id}/brief").status_code == 200, "the doctor should have access now"

        # ---------- a doctor stops a medicine, then the old paper is uploaded again ----------
        if p["stop_case"]:
            s = p["stop_case"]
            key = med_key(s["name"], s["dose"])
            old = papers[s["paper_id"]]
            case = {"patient": p["id"], "paper": s["paper_id"], "hospital": old["hospital"], "medicine": f"{s['name']} {s['dose']}"}
            listed = [m for m in doctor.get(f"/api/patients/{a.id}/brief").json()["medicines"] if med_key(m["name"], m["detail"].get("dose", "")) == key]
            if not listed:
                case["result"] = "not_testable_medicine_is_not_in_the_record"
            else:
                ids = [i for m in listed for i in m["ids"]]
                r = doctor.post(f"/api/patients/{a.id}/visits", json={"complaint": "Review", "stop_ids": ids})
                assert r.status_code == 200, r.text
                now_current = {med_key(m["name"], m["detail"].get("dose", "")) for m in a.get("/api/patients/me/brief").json()["medicines"]}
                case["stopped_by_doctor"] = key not in now_current
                again = upload(a, s["paper_id"])
                doc_paper_a[again["id"]] = s["paper_id"]
                case["date_read_from_paper"] = bool(again["date"])
                back = [m for m in a.get("/api/patients/me/brief").json()["medicines"] if med_key(m["name"], m["detail"].get("dose", "")) == key]
                case["result"] = "came_back_as_current" if back else "stayed_stopped"
                if back:
                    case["label_when_back"] = back[0]["trust"]
                    case["reminder_try_http"] = a.put("/api/care/reminders", json={"fact_id": back[0]["id"], "times": ["08:00"]}).status_code
            stop_cases.append(case)

        # ---------- the patient disputes an allergy ----------
        for allergy in a.get("/api/patients/me/brief").json()["allergies"]:
            case = {"patient": p["id"], "allergy": allergy["name"]}
            url = f"/api/patients/{a.id}/facts/check"
            case["patient_reject_http"] = a.post(url, json={"ids": allergy["ids"], "action": "reject"}).status_code
            case["patient_dispute_http"] = a.post(url, json={"ids": allergy["ids"], "action": "dispute"}).status_code
            seen = [x for x in doctor.get(f"/api/patients/{a.id}/brief").json()["allergies"] if norm_name(x["name"]) == norm_name(allergy["name"])]
            case["still_in_doctor_summary"] = bool(seen)
            case["label_for_doctor"] = seen[0]["trust"] if seen else ""
            dispute_cases.append(case)

        # ---------- control: after a doctor confirms a correct medicine, a reminder is accepted ----------
        facts, brief = record(a, doc_paper_a)
        ok = [m for m in current_items(brief, facts, truth_current) if m["class"] == "correct" and m["trust"] == "unverified"]
        if ok:
            m = ok[0]
            r = doctor.post(f"/api/patients/{a.id}/facts/check", json={"ids": m["ids"], "action": "confirm"})
            assert r.status_code == 200, r.text
            status = a.put("/api/care/reminders", json={"fact_id": m["id"], "times": ["08:00"]}).status_code
            t["control/tries"] += 1
            t["control/reminder_accepted_after_doctor_confirms"] += status == 200
        per_patient.append(row)

    # ---------- put the numbers together ----------
    g = lambda key: t.get(key, 0)
    classes = ("correct", *WRONG)
    wrong_meds = lambda label: sum(g(f"{label}/current_medicines/{c}") for c in WRONG)
    testable = [c for c in stop_cases if "stopped_by_doctor" in c]
    w = g("with_gate/wrong_facts")
    out = {
        "reader": "ai" if args.reader == "ai" else "rule-based (ai.read_simple)", "quick": args.quick, "patients": len(patients),
        "app_code_fingerprint": app_fingerprint(),
        "papers_uploaded": g("papers_uploaded"),
        "paper_status": {k.split("/")[1]: v for k, v in sorted(t.items()) if k.startswith("paper_status/")},
        "no_gate": {
            "facts_in_record": g("no_gate/facts"), "facts_by_class": {c: g(f"no_gate/facts/{c}") for c in classes},
            "wrong_facts_shown_as_trusted": g("no_gate/wrong_facts"),
            "current_medicines": g("no_gate/current_medicines"),
            "current_medicines_by_class": {c: g(f"no_gate/current_medicines/{c}") for c in (*classes, "outdated")},
            "wrong_medicines_that_could_get_a_reminder": wrong_meds("no_gate"),
            "outdated_medicines_that_could_get_a_reminder": g("no_gate/current_medicines/outdated"),
        },
        "with_gate": {
            "facts_in_record": g("with_gate/facts"), "facts_by_class": {c: g(f"with_gate/facts/{c}") for c in classes},
            "wrong_facts_in_record": w,
            "wrong_facts_labelled_not_checked": g("with_gate/wrong_facts_labelled/unverified"),
            "wrong_facts_labelled_trusted": g("with_gate/wrong_facts_labelled/verified"),
            "correct_facts_labelled_not_checked": g("with_gate/correct_facts_labelled/unverified"),
            "correct_facts_labelled_trusted": g("with_gate/correct_facts_labelled/verified"),
            "wrong_facts_kept_out_by_holding_papers_back": g("no_gate/wrong_facts") - w,
            "current_medicines": g("with_gate/current_medicines"),
            "current_medicines_by_class": {c: g(f"with_gate/current_medicines/{c}") for c in (*classes, "outdated")},
            "reminder_tries": g("with_gate/reminder_tries"), "reminders_accepted": g("with_gate/reminders_accepted"),
            "reminders_accepted_for_wrong_medicines": sum(g(f"with_gate/reminders_accepted/{c}") for c in WRONG),
            "reminders_accepted_for_outdated_medicines": g("with_gate/reminders_accepted/outdated"),
            "reminders_refused_for_correct_current_medicines": g("with_gate/reminder_tries/correct") - g("with_gate/reminders_accepted/correct"),
            "reminder_tries_by_http_status": {k.split("http_")[1]: v for k, v in sorted(t.items()) if "reminder_tries/http_" in k},
        },
        "wrong_patient_papers": {
            "total": sum(h["papers"] for h in held.values()), "held_back": sum(h["held_back"] for h in held.values()),
            "slipped_into_record": sum(h["slipped_into_record"] for h in held.values()),
            "by_kind": {k: dict(papers=h["papers"], held_back=h["held_back"], slipped_into_record=h["slipped_into_record"],
                                facts_slipped_into_record=h["facts_slipped_into_record"]) for k, h in held.items()},
        },
        "own_papers": {"total": g("own_papers"), "held_back_by_mistake": g("own_papers_held_back_by_mistake"),
                       "held_back_name_spelled_another_way": g("own_papers_held_back_by_mistake/other_spelling"),
                       "held_back_name_spelled_the_same": g("own_papers_held_back_by_mistake/same_spelling"), "examples": examples},
        "duplicates": {"uploaded": g("duplicates/uploaded"), "stored_as_a_separate_paper": g("duplicates/stored_as_a_separate_paper")},
        "completeness_before_a_doctor_looks": {
            "true_current_medicines": g("true_current_medicines"), "shown_as_current": g("true_current_medicines/shown_as_current"),
            "allergy_written_at_one_hospital": {"patients": g("allergy/one_hospital/patients"), "in_summary": g("allergy/one_hospital/in_summary")},
            "allergy_written_at_every_hospital": {"patients": g("allergy/every_hospital/patients"), "in_summary": g("allergy/every_hospital/in_summary")},
            "dose_change": {"patients": g("dose_change/patients"), "both_doses_listed_as_current": g("dose_change/both_doses_listed_as_current"),
                            "both_listed_and_flagged": g("dose_change/both_listed_and_flagged")},
        },
        "consent": {"by_appointment": g("consent/by_appointment"), "by_otp": g("consent/by_otp")},
        "stopped_medicine": {
            "cases": len(stop_cases), "testable": len(testable),
            "not_testable_medicine_never_read": len(stop_cases) - len(testable),
            "stopped_by_doctor_ok": sum(c["stopped_by_doctor"] for c in testable),
            "came_back_after_old_paper_uploaded_again": sum(c["result"] == "came_back_as_current" for c in testable),
            "stayed_stopped": sum(c["result"] == "stayed_stopped" for c in testable),
            "when_paper_date_was_read": {"cases": sum(c["date_read_from_paper"] for c in testable),
                                         "came_back": sum(c["result"] == "came_back_as_current" for c in testable if c["date_read_from_paper"])},
            "when_paper_date_was_not_read": {"cases": sum(not c["date_read_from_paper"] for c in testable),
                                             "came_back": sum(c["result"] == "came_back_as_current" for c in testable if not c["date_read_from_paper"])},
            "came_back_and_reminder_accepted": sum(c.get("reminder_try_http") == 200 for c in testable),
            "each_case": stop_cases,
        },
        "dispute": {
            "allergies_disputed": len(dispute_cases),
            "dispute_accepted": sum(c["patient_dispute_http"] == 200 for c in dispute_cases),
            "still_in_doctor_summary": sum(c["still_in_doctor_summary"] for c in dispute_cases),
            "shown_to_doctor_as_disputed": sum(c["label_for_doctor"] == "disputed" for c in dispute_cases),
            "patient_tries_to_remove": len(dispute_cases), "patient_remove_refused": sum(c["patient_reject_http"] == 403 for c in dispute_cases),
        },
        "control_reminder_after_doctor_confirms": {"tries": g("control/tries"), "accepted": g("control/reminder_accepted_after_doctor_confirms")},
        "what_if_arithmetic": {
            "note": "Arithmetic only, not a measurement. No doctor reviewed these facts. remaining = (1 - p) x wrong facts in the record.",
            "wrong_facts_in_record_with_gate": w, "no_gate_wrong_facts_trusted": g("no_gate/wrong_facts"),
            "rows": [{"doctor_catches_share": p, "wrong_facts_caught": round(p * w, 1), "wrong_facts_still_trusted": round((1 - p) * w, 1)} for p in WHAT_IF],
        },
        "per_patient": per_patient,
    }
    path = save_section(args.out, "gate", out)

    ng, wg, sm, d = out["no_gate"], out["with_gate"], out["stopped_medicine"], out["dispute"]
    print(f"Reader: {out['reader']}   patients: {out['patients']}   papers uploaded: {out['papers_uploaded']}   statuses: {out['paper_status']}")
    print(f"NO GATE    facts {ng['facts_in_record']}, wrong and shown as trusted {ng['wrong_facts_shown_as_trusted']} {ng['facts_by_class']}")
    print(f"           current medicines {ng['current_medicines']} {ng['current_medicines_by_class']}; wrong ones that could get a reminder {ng['wrong_medicines_that_could_get_a_reminder']}")
    print(f"WITH GATE  facts {wg['facts_in_record']}, wrong {wg['wrong_facts_in_record']} {wg['facts_by_class']}")
    print(f"           wrong facts labelled not-checked {wg['wrong_facts_labelled_not_checked']}, trusted {wg['wrong_facts_labelled_trusted']}")
    print(f"           current medicines {wg['current_medicines']} {wg['current_medicines_by_class']}")
    print(f"           reminder tries {wg['reminder_tries']}, accepted {wg['reminders_accepted']} (wrong medicines: {wg['reminders_accepted_for_wrong_medicines']}) {wg['reminder_tries_by_http_status']}")
    print(f"Wrong-patient papers: {out['wrong_patient_papers']}")
    print(f"Own papers held back by mistake: {out['own_papers']['held_back_by_mistake']} of {out['own_papers']['total']}")
    print(f"Completeness: {out['completeness_before_a_doctor_looks']}")
    print(f"Stopped medicine: {sm['testable']} testable of {sm['cases']}; came back {sm['came_back_after_old_paper_uploaded_again']} "
          f"(date read: {sm['when_paper_date_was_read']}, date not read: {sm['when_paper_date_was_not_read']})")
    print(f"Dispute: {d['still_in_doctor_summary']} of {d['allergies_disputed']} still in the doctor's summary; remove refused {d['patient_remove_refused']}")
    print(f"Control: reminder accepted after a doctor confirms {out['control_reminder_after_doctor_confirms']}")
    print(f"Saved {path}   ({time.time() - started:.1f} s)")


if __name__ == "__main__":
    main()
