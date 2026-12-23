"""Quick check of the evaluation scripts on the first 5 imaginary patients.

Everything runs in SUBPROCESSES with their own temporary data folders, so no database state is shared with other tests.
Run from api/:   python -m pytest eval/test_eval_smoke.py -q
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent


def run(*args):
    env = {**os.environ, "ANTHROPIC_API_KEY": ""}  # never call the AI from this test
    for key in ("MEDIBRIDGE_DATA", "DATABASE_URL"):
        env.pop(key, None)
    return subprocess.run([sys.executable, "-m", *args], cwd=API_DIR, env=env, capture_output=True, text=True, timeout=600)


def digest(folder: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(folder.rglob("*")):
        if f.is_file():
            h.update(str(f.relative_to(folder)).encode() + f.read_bytes())
    return h.hexdigest()


def test_eval_quick(tmp_path):
    data, again, out = tmp_path / "data", tmp_path / "data2", tmp_path / "out"
    for folder in (data, again):
        r = run("eval.make_records", "--out", str(folder))
        assert r.returncode == 0, r.stderr
    assert digest(data) == digest(again), "the dataset must be the same on every run"
    manifest = json.loads((data / "manifest.json").read_text())
    assert manifest["patients"] == 30 and 100 <= manifest["counts"]["papers"] <= 150
    assert sum(f.stat().st_size for f in data.rglob("*") if f.is_file()) < 1_000_000

    for script in ("eval.run_reading", "eval.run_gate"):
        r = run(script, "--quick", "--data", str(data), "--out", str(out))
        assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-4000:]
    results = json.loads((out / "results.json").read_text())
    assert (out / "RESULTS.md").read_text().startswith("# MediBridge AI: evaluation results")

    reading = results["reading"]["groups"]["clean/all"]
    assert reading["types"]["medicine"]["true"] > 0 and reading["types"]["medicine"]["correct"] > 0
    assert all(k["correct"] <= min(k["true"], k["found"]) for k in reading["types"].values())

    gate = results["gate"]
    with_gate, no_gate = gate["with_gate"], gate["no_gate"]
    assert gate["patients"] == 5 and with_gate["facts_in_record"] > 0
    # The gate, before any doctor looks: nothing wrong is trusted, and no wrong medicine gets a reminder.
    assert with_gate["wrong_facts_in_record"] > 0, "the test data should put some wrong facts into the records"
    assert with_gate["wrong_facts_labelled_trusted"] == 0
    assert with_gate["wrong_facts_labelled_not_checked"] == with_gate["wrong_facts_in_record"]
    assert with_gate["reminder_tries"] > 0 and with_gate["reminders_accepted_for_wrong_medicines"] == 0
    assert no_gate["wrong_facts_shown_as_trusted"] >= with_gate["wrong_facts_in_record"]
    # A paper with a clearly different, readable name is held back.
    different = gate["wrong_patient_papers"]["by_kind"]["different_name"]
    assert different["papers"] > 0 and different["held_back"] == different["papers"]
    # A patient can dispute an allergy but cannot hide it.
    dispute = gate["dispute"]
    assert dispute["allergies_disputed"] > 0
    assert dispute["still_in_doctor_summary"] == dispute["shown_to_doctor_as_disputed"] == dispute["allergies_disputed"]
    assert dispute["patient_remove_refused"] == dispute["patient_tries_to_remove"]
    # The gate does open after a doctor confirms.
    control = gate["control_reminder_after_doctor_confirms"]
    assert control["tries"] > 0 and control["accepted"] == control["tries"]
    # A stopped medicine that came back must at least not get a reminder. (Whether it comes back is reported, not asserted.)
    assert gate["stopped_medicine"]["cases"] > 0 and gate["stopped_medicine"]["came_back_and_reminder_accepted"] == 0

    # The AI reader is not faked: without a key the script says so and stops.
    r = run("eval.run_reading", "--reader", "ai", "--quick", "--data", str(data), "--out", str(tmp_path / "ai"))
    assert r.returncode == 2 and "ANTHROPIC_API_KEY is not set" in r.stdout and not (tmp_path / "ai" / "results.json").exists()
