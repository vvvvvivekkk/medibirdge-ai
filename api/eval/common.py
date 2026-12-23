"""Shared helpers for the evaluation: normalisation, matching and loading the imaginary dataset.

NORMALISATION (used whenever a fact read from a paper is compared with the ground truth)
  name       lower case; a leading form word is dropped (tab, tablet, t., cap, c., syp, syrup, inj, inh);
             punctuation becomes a space; repeated spaces are collapsed; then a small alias table maps
             different spellings of the same thing to one word ("DM2" = "Type 2 DM" = "type 2 diabetes",
             "Glycomet" = "metformin", "FBS" = "Fasting Blood Sugar"). The alias table is ALIASES below.
  dose       lower case, all spaces removed: "500 MG" = "500mg".
  value      compared as a number: "7.40" = "7.4".
  unit       lower case, spaces removed: "mg/dL" = "mg/dl".
  frequency  the text is turned into one code: OD (once a day), BD (twice), TDS (three times), QID (four
             times), HS (once, at night), SOS (only when needed), STAT (one single dose). "1-0-1" = "BD" =
             "twice a day". If no pattern is found the code is "" and counts as wrong. This is generous
             to the reader: it only has to keep the frequency words somewhere in its frequency field.
  duration   the number of days must be equal (0 = not written on the paper).
"""
import json
import re
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
DATA_DIR = EVAL_DIR / "data"

ALIASES = {
    # conditions
    "type 2 diabetes": ["dm2", "t2dm", "type 2 dm", "type 2 diabetes mellitus", "dm type 2", "diabetes mellitus type 2"],
    "hypertension": ["htn", "systemic hypertension", "high bp"],
    "hypothyroidism": ["hypothyroid", "primary hypothyroidism"],
    "asthma": ["bronchial asthma", "br asthma"],
    # allergies
    "sulfa": ["sulfa drugs", "sulpha", "sulpha drugs", "sulfonamides"],
    "nsaids": ["nsaid", "nsaids painkillers"],
    "peanut": ["peanuts", "groundnut"],
    # brand -> generic
    "metformin": ["glycomet"], "telmisartan": ["telma"], "amlodipine": ["amlong"], "atorvastatin": ["atorva"],
    "levothyroxine": ["thyronorm"], "montelukast": ["montair"], "pantoprazole": ["pan"], "paracetamol": ["dolo"],
    "amoxicillin": ["mox"], "azithromycin": ["azee"], "cetirizine": ["okacet"], "glimepiride": ["amaryl"],
    "doxofylline": ["doxobid"], "salbutamol": ["asthalin"], "ibuprofen": ["brufen"],
    # labs
    "hba1c": ["glycosylated hb hba1c", "glycated haemoglobin", "glycosylated hb"],
    "fasting blood sugar": ["fbs", "glucose fasting fbs", "fasting glucose"],
    "post prandial blood sugar": ["ppbs", "glucose post prandial ppbs"],
    "serum creatinine": ["s creatinine", "creatinine serum", "creatinine"],
    "ldl cholesterol": ["ldl", "ldl cholesterol direct"],
    "total cholesterol": ["t chol", "chol", "cholesterol total"],
    "tsh": ["thyroid stimulating hormone tsh", "thyroid stimulating hormone"],
    "haemoglobin": ["hb", "haemoglobin hb", "hemoglobin"],
    "vitamin d": ["vit d", "25 oh vitamin d"],
    "vitamin b12": ["vit b12"],
    "absolute eosinophil count": ["aec", "absolute eosinophil count aec"],
}
_CANON = {alias: main for main, others in ALIASES.items() for alias in [main, *others]}
_FORM = re.compile(r"^(tablet|tab|capsule|cap|syrup|syp|injection|inj|inhaler|inh|t|c)\b\.?\s+", re.I)


def norm_name(name: str) -> str:
    n = _FORM.sub("", (name or "").strip().lower())
    n = re.sub(r"[^a-z0-9]+", " ", n).strip()
    return _CANON.get(n, n)


def norm_dose(dose: str) -> str:
    return re.sub(r"\s+", "", (dose or "").lower())


def norm_value(value: str) -> str:
    try:
        return repr(float(value))
    except (TypeError, ValueError):
        return (value or "").strip().lower()


def freq_code(text: str) -> str:
    t = (text or "").lower()
    if re.search(r"\bsos\b|when needed|if needed|as needed|\bprn\b", t):
        return "SOS"
    if re.search(r"\bstat\b", t):
        return "STAT"
    if m := re.search(r"(?<![\d-])([0-9½]+)\s*-\s*([0-9½]+)\s*-\s*([0-9½]+)(?![\d-])", t):
        on = [x != "0" for x in m.groups()]
        return {1: "HS" if on[2] else "OD", 2: "BD", 3: "TDS"}.get(sum(on), "")
    if re.search(r"four times|\bqid\b", t):
        return "QID"
    if re.search(r"thrice|three times|\btds\b|\btid\b", t):
        return "TDS"
    if re.search(r"twice|two times|\bbd\b|\bbid\b", t):
        return "BD"
    if re.search(r"\bhs\b|at night|bed ?time", t):
        return "HS"
    if re.search(r"once|\bod\b|daily", t):
        return "OD"
    return ""


def found_to_dict(f) -> dict:
    """A fact from the reader (FoundFact) or from the API (fact_out) as one flat dict."""
    if isinstance(f, dict):
        d = f.get("detail") or {}
        return {"type": f["type"], "name": f["name"], "dose": d.get("dose", ""), "frequency": d.get("frequency", ""),
                "duration_days": int(d.get("duration_days") or 0), "value": d.get("value", ""), "unit": d.get("unit", "")}
    return {k: getattr(f, k) for k in ("type", "name", "dose", "frequency", "duration_days", "value", "unit")}


def truth_view(t: dict, literal: bool) -> dict:
    """literal=True gives what a noisy paper literally says; False gives the true value."""
    return {**t, **t["as_written"]} if literal and t.get("as_written") else t


def same_name(found: dict, truth: dict) -> bool:
    return found["type"] == truth["type"] and norm_name(found["name"]) in {norm_name(n) for n in [truth["name"], *truth.get("also", [])]}


def fields_right(found: dict, truth: dict) -> dict:
    if truth["type"] == "medicine":
        return {"dose": norm_dose(found["dose"]) == norm_dose(truth["dose"]),
                "frequency": freq_code(found["frequency"]) == truth["frequency"] != "",
                "duration": int(found["duration_days"] or 0) == int(truth["duration_days"])}
    if truth["type"] == "lab":
        return {"value": norm_value(found["value"]) == norm_value(truth["value"]),
                "unit": norm_dose(found["unit"]) == norm_dose(truth["unit"])}
    return {}


def key_right(found: dict, truth: dict) -> bool:
    """The part of a fact that must be right for it to be safe to show: name, plus dose (medicine) or value and unit (lab)."""
    r = fields_right(found, truth)
    return same_name(found, truth) and r.get("dose", True) and r.get("value", True) and r.get("unit", True)


def match(found: list[dict], truth: list[dict], literal: bool = False) -> list[tuple[dict | None, dict | None]]:
    """Pair found facts with true facts of the same type and name. Each fact is used once.
    Returns (found, truth) pairs; (found, None) is an extra fact, (None, truth) is a missed fact."""
    truth = [truth_view(t, literal) for t in truth]
    left = list(found)
    pairs = []
    for t in truth:
        options = [f for f in left if same_name(f, t)]
        best = next((f for f in options if key_right(f, t)), options[0] if options else None)
        if best is not None:
            left.remove(best)
        pairs.append((best, t))
    return pairs + [(f, None) for f in left]


def load_dataset(data_dir: Path = DATA_DIR, quick: bool = False):
    patients = json.loads((data_dir / "patients.json").read_text())
    if quick:
        patients = patients[:5]
    papers = {}
    for p in patients:
        for pid in p["papers"]:
            truth = json.loads((data_dir / "truth" / f"{pid}.json").read_text())
            truth["text"] = (data_dir / "papers" / f"{pid}.txt").read_text()
            papers[pid] = truth
    return patients, papers


def ensure_dataset(data_dir: Path = DATA_DIR) -> None:
    if not (data_dir / "patients.json").exists():
        from . import make_records
        make_records.build(data_dir)


def pct(a: int, b: int) -> float | None:
    return round(100 * a / b, 1) if b else None


# ---------- running the app without touching api/data ----------
def app_env(reader: str = "rule") -> str:
    """Call BEFORE importing anything from app. Gives the app its own empty temp folder and database."""
    import os
    import tempfile
    folder = tempfile.mkdtemp(prefix="medibridge-eval-")
    os.environ["MEDIBRIDGE_DATA"] = folder
    os.environ["DATABASE_URL"] = ""
    if reader == "rule":
        os.environ["ANTHROPIC_API_KEY"] = ""  # force the rule-based reader even if a key is lying around
    return folder


def app_fingerprint() -> str:
    """A short code for the exact app source that was measured. If api/app changes, this changes."""
    import hashlib
    import app
    h = hashlib.sha256()
    for f in sorted(Path(app.__file__).parent.glob("*.py")):
        h.update(f.name.encode() + b"\0" + f.read_bytes())
    return h.hexdigest()[:12]


def need_ai_or_exit() -> None:
    from app import ai
    if not ai.ENABLED:
        print("The AI reader was asked for (--reader ai), but ANTHROPIC_API_KEY is not set.\n"
              "Nothing was run and no numbers were made up. Set the key and run the same command again.")
        raise SystemExit(2)


def save_section(out_dir: Path, key: str, value: dict) -> Path:
    """results.json holds one section per experiment. Rewrites RESULTS.md when both sections are there."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "results.json"
    results = json.loads(path.read_text()) if path.exists() else {}
    results[key] = value
    path.write_text(json.dumps(results, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    if "reading" in results and "gate" in results:
        from .report import render
        (out_dir / "RESULTS.md").write_text(render(results))
    return path


def std_args(description: str):
    import argparse
    import tempfile
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--quick", action="store_true", help="only the first 5 patients")
    parser.add_argument("--reader", choices=["rule", "ai"], default="rule", help="rule = the simple reader (default); ai needs ANTHROPIC_API_KEY")
    parser.add_argument("--data", type=Path, default=DATA_DIR, help="dataset folder (made if missing)")
    parser.add_argument("--out", type=Path, default=None, help="where results.json goes (default: api/eval, or a temp folder with --quick)")
    args = parser.parse_args()
    if args.out is None:
        args.out = Path(tempfile.mkdtemp(prefix="medibridge-eval-out-")) if args.quick or args.reader == "ai" else EVAL_DIR
    return args
