"""Experiment 1: how well does the paper reader copy facts from the imaginary papers?

Run from api/:   python -m eval.run_reading            (rule-based reader, all papers)
                 python -m eval.run_reading --quick    (first 5 patients)
                 python -m eval.run_reading --reader ai   (needs ANTHROPIC_API_KEY; exits with a message without it)

Which papers: each different paper once (the "base" papers) and the noisy copies. Duplicates and wrong-patient
copies have the same text as a base paper, so they are left out here. They matter in Experiment 2.

How a fact is scored (normalisation is described at the top of eval/common.py):
  found    the reader listed a fact
  correct  a found fact has the same type and the same name as a true fact on that paper
  precision = correct / found      recall = correct / true
  "key right" is stricter: for a medicine the dose must also be right, for a lab the value and unit.
  Field accuracy is counted for facts whose name was found, and also out of all true facts.
"""
import time
from collections import Counter, defaultdict

from .common import (app_env, ensure_dataset, fields_right, found_to_dict, key_right, load_dataset, match, need_ai_or_exit, pct, app_fingerprint,
                     save_section, std_args)

TYPES = ("medicine", "lab", "condition", "allergy", "procedure")
FIELDS = {"medicine": ("dose", "frequency", "duration"), "lab": ("value", "unit")}


def empty():
    return {"papers": 0, "name_read": 0, "date_right": 0,
            "types": {t: {"true": 0, "found": 0, "correct": 0, "key_right": 0} for t in TYPES},
            "fields": {t: {f: 0 for f in fs} for t, fs in FIELDS.items()}, "all_fields_right": {t: 0 for t in FIELDS}}


def score(stats, extras, paper, result, literal=False):
    found = [found_to_dict(f) for f in result.facts]
    stats["papers"] += 1
    stats["name_read"] += bool(result.patient_name.strip())
    stats["date_right"] += result.doc_date == paper["date"]
    for f, t in match(found, paper["facts"], literal):
        if f is not None:
            stats["types"][f["type"]]["found"] += 1
        if t is not None:
            stats["types"][t["type"]]["true"] += 1
        if f is not None and t is not None:
            kind = stats["types"][t["type"]]
            kind["correct"] += 1
            kind["key_right"] += key_right(f, t)
            right = fields_right(f, t)
            for field, ok in right.items():
                stats["fields"][t["type"]][field] += ok
            if right:
                stats["all_fields_right"][t["type"]] += all(right.values())
        if f is not None and t is None and extras is not None:
            extras[(f["type"], f["name"])] += 1


def finish(stats):
    for kind in stats["types"].values():
        kind["precision_pct"], kind["recall_pct"] = pct(kind["correct"], kind["found"]), pct(kind["correct"], kind["true"])
        kind["key_right_recall_pct"] = pct(kind["key_right"], kind["true"])
    stats["field_accuracy"] = {
        t: {f: {"right": n, "of_found_names": stats["types"][t]["correct"], "of_found_names_pct": pct(n, stats["types"][t]["correct"]),
                "of_all_true": stats["types"][t]["true"], "of_all_true_pct": pct(n, stats["types"][t]["true"])}
            for f, n in fs.items()} for t, fs in stats.pop("fields").items()}
    total = {k: sum(v[k] for v in stats["types"].values()) for k in ("true", "found", "correct")}
    stats["all_types"] = total | {"precision_pct": pct(total["correct"], total["found"]), "recall_pct": pct(total["correct"], total["true"])}
    return stats


def main():
    args = std_args("Experiment 1: reading accuracy")
    started = time.time()
    app_env(args.reader)
    from app import ai
    if args.reader == "ai":
        need_ai_or_exit()
        read = lambda text: ai.read_document(text.encode(), "text/plain")
    else:
        read = ai.read_simple
    ensure_dataset(args.data)
    patients, papers = load_dataset(args.data, args.quick)

    groups = defaultdict(empty)
    extras = Counter()
    read_cache = {}
    for pid, paper in sorted(papers.items()):
        if paper["role"] not in ("base", "noisy"):
            continue
        result = read_cache[pid] = read(paper["text"])
        if paper["role"] == "base":
            for g in ("clean/all", f"clean/difficulty/{paper['difficulty']}", f"clean/kind/{paper['kind']}", f"clean/hospital/{paper['hospital']}"):
                score(groups[g], extras if g == "clean/all" else None, paper, result)
        else:
            score(groups["noisy/against_true_values"], None, paper, result)
            score(groups["noisy/against_what_the_paper_literally_says"], None, paper, result, literal=True)
    for pid, paper in sorted(papers.items()):  # the clean originals of the noisy copies, for a like-for-like comparison
        if paper["role"] == "noisy" and paper["noisy_copy_of"] in read_cache:
            score(groups["noisy/their_clean_originals"], None, papers[paper["noisy_copy_of"]], read_cache[paper["noisy_copy_of"]])

    import json
    manifest = json.loads((args.data / "manifest.json").read_text())
    used = Counter(p["role"] for p in papers.values())
    out = {"reader": "ai" if args.reader == "ai" else "rule-based (ai.read_simple)", "quick": args.quick, "patients": len(patients),
           "app_code_fingerprint": app_fingerprint(),
           "dataset": {"seed": manifest["seed"], "patients_in_dataset": manifest["patients"], "papers_in_dataset": manifest["counts"],
                       "hospitals_and_labs": len(manifest["hospitals"]), "papers_of_these_patients": dict(sorted(used.items()))},
           "groups": {g: finish(s) for g, s in sorted(groups.items())},
           "extra_facts_not_on_the_paper": [{"type": t, "name": n, "times": c} for (t, n), c in sorted(extras.items(), key=lambda x: (-x[1], x[0]))][:15]}
    path = save_section(args.out, "reading", out)

    print(f"Reader: {out['reader']}   patients: {len(patients)}")
    for g, s in out["groups"].items():
        print(f"\n{g}  ({s['papers']} papers; name read on {s['name_read']}, date right on {s['date_right']})")
        print(f"  {'type':<10}{'true':>6}{'found':>7}{'correct':>9}{'precision':>11}{'recall':>8}{'key right':>11}")
        for t, k in s["types"].items():
            if k["true"] or k["found"]:
                print(f"  {t:<10}{k['true']:>6}{k['found']:>7}{k['correct']:>9}{str(k['precision_pct']):>11}{str(k['recall_pct']):>8}{k['key_right']:>11}")
        for t, fs in s["field_accuracy"].items():
            if s["types"][t]["true"]:
                print("  " + t + " fields: " + ", ".join(f"{f} {v['right']}/{v['of_found_names']} found, /{v['of_all_true']} true" for f, v in fs.items()))
    print(f"\nSaved {path}   ({time.time() - started:.1f} s)")


if __name__ == "__main__":
    main()
