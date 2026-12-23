"""Turns a list of facts into the one-page brief a doctor reads before a visit.

Everything here is plain rules, not AI, so the same facts always give the same brief.
The allergy groups are a small DEMO list. A pharmacist must supply and review a proper
drug database before any real use.
"""
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from .models import Fact, User

IST = timezone(timedelta(hours=5, minutes=30))
LIVE = ("unverified", "verified", "disputed")

ALLERGY_GROUPS = {
    "penicillin": ["penicillin", "amoxicillin", "amoxycillin", "ampicillin", "amoxiclav",
                   "augmentin", "cloxacillin", "piperacillin"],
    "sulfa": ["sulfa", "sulfamethoxazole", "cotrimoxazole", "co-trimoxazole", "bactrim", "septran"],
    "nsaid": ["nsaid", "aspirin", "ibuprofen", "diclofenac", "naproxen", "brufen", "aceclofenac"],
}


def today() -> date:
    return datetime.now(IST).date()


def _day(value: str) -> date | None:
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def nice(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def clean_name(name: str) -> str:
    n = re.sub(r"^(tab|tablet|cap|capsule|syp|syrup|inj|injection)\b\.?\s*", "", name.lower().strip())
    n = re.sub(r"\b\d+(\.\d+)?\s*(mg|mcg|g|ml|iu|units?)\b", "", n)
    return re.sub(r"\s+", " ", n).strip(" .-")


def clean_dose(dose: str) -> str:
    return re.sub(r"\s+", "", (dose or "").lower())


def allergy_match(allergy: str, medicine: str) -> bool:
    a, m = clean_name(allergy), clean_name(medicine)
    if not a or not m:
        return False
    if a in m or m in a:
        return True
    return any(any(w in a for w in words) and any(w in m for w in words)
               for words in ALLERGY_GROUPS.values())


def source_of(f: Fact) -> dict:
    if f.document:
        label = f.document.title + (f", {f.document.provider}" if f.document.provider else "")
        return {"kind": "document", "id": f.document_id, "label": label}
    if f.visit:
        return {"kind": "visit", "id": f.visit_id, "label": f"Visit with {f.visit.doctor.name}"}
    return {"kind": "patient", "id": None, "label": "Told by the patient"}


def fact_out(f: Fact) -> dict:
    return {"id": f.id, "type": f.type, "name": f.name, "detail": f.detail or {}, "date": f.date,
            "trust": f.trust, "unclear": f.unclear, "quote": f.quote, "stopped_on": f.stopped_on,
            "source": source_of(f)}


def _merge(facts: list[Fact], key) -> list[dict]:
    """The same fact often appears in many papers. Show it once with all its sources."""
    groups: dict = defaultdict(list)
    for f in facts:
        groups[key(f)].append(f)
    out = []
    for group in groups.values():
        group.sort(key=lambda f: (f.trust == "verified", f.date), reverse=True)
        item = fact_out(group[0])
        item["ids"] = [f.id for f in group]
        item["sources"] = [source_of(f) for f in group]
        item["last_seen"] = max(max(f.date, f.checked_on or "") for f in group)
        if any(f.trust == "disputed" for f in group):
            item["trust"] = "disputed"
        out.append(item)
    return sorted(out, key=lambda i: i["last_seen"], reverse=True)


def med_key(f: Fact) -> tuple[str, str]:
    return clean_name(f.name), clean_dose((f.detail or {}).get("dose", ""))


def _is_current(f: Fact, stops: dict[tuple[str, str], str]) -> bool:
    if f.stopped_on:
        return False
    # An old paper uploaded later must not bring back a medicine a doctor has stopped.
    # A paper with no date, or the stop day's date, cannot bring it back either: only a newer one can.
    stop = stops.get(med_key(f), "")
    if stop and (not f.date or stop > f.date or (stop == f.date and f.trust != "verified")):
        return False
    start, days = _day(f.date), (f.detail or {}).get("duration_days")
    try:
        return not (start and days and start + timedelta(days=int(days)) < today())
    except (OverflowError, ValueError, TypeError):  # a misread number of days
        return True


def build_brief(patient: User, facts: list[Fact]) -> dict:
    live = [f for f in facts if f.trust in LIVE]
    by = defaultdict(list)
    for f in live:
        by[f.type].append(f)

    stops: dict[tuple[str, str], str] = {}
    for f in by["medicine"]:
        if f.stopped_on:
            stops[med_key(f)] = max(stops.get(med_key(f), ""), f.stopped_on)

    current = _merge([f for f in by["medicine"] if _is_current(f, stops)], med_key)
    past = _merge([f for f in by["medicine"] if not _is_current(f, stops)], med_key)
    name_key = lambda f: clean_name(f.name)
    allergies = _merge(by["allergy"], name_key)
    conditions = _merge(by["condition"], name_key)
    procedures = _merge(by["procedure"], lambda f: (clean_name(f.name), f.date))

    labs = []
    groups: dict = defaultdict(list)
    for f in by["lab"]:
        groups[clean_name(f.name)].append(f)
    for group in groups.values():
        group.sort(key=lambda f: f.date, reverse=True)
        item = fact_out(group[0])
        item["earlier"] = [{"date": f.date, "value": f.detail.get("value", ""),
                            "unit": f.detail.get("unit", "")} for f in group[1:4]]
        labs.append(item)
    labs.sort(key=lambda i: i["date"], reverse=True)

    flags = []
    doses = defaultdict(list)
    for m in current:
        doses[clean_name(m["name"])].append(m)
        for a in allergies:
            if allergy_match(a["name"], m["name"]):
                flags.append({"level": "high", "text": f"{m['name']} is listed as current, but an allergy to "
                              f"{a['name']} is recorded.", "fact_ids": m["ids"] + a["ids"]})
        seen = _day(m["last_seen"])
        if seen and not m["detail"].get("duration_days") and today() - seen > timedelta(days=180):
            flags.append({"level": "check", "text": f"{m['name']} was last recorded on {nice(seen)}. "
                          "Ask whether the patient still takes it.", "fact_ids": m["ids"]})
    for meds in doses.values():
        if len(meds) > 1:
            listed = " and ".join(m["detail"].get("dose") or "no dose written" for m in meds)
            flags.append({"level": "check", "text": f"{meds[0]['name']} appears with different doses: {listed}.",
                          "fact_ids": [i for m in meds for i in m["ids"]]})
    for item in allergies + conditions + current:
        if item["trust"] == "disputed":
            flags.append({"level": "check", "text": f"The patient says the record of {item['name']} is wrong.",
                          "fact_ids": item["ids"]})
    flags.sort(key=lambda f: f["level"] != "high")

    missing = []
    if not allergies:
        missing.append("No allergy is recorded. Ask the patient.")
    if not current:
        missing.append("No current medicine is recorded.")
    if not any(_day(l["date"]) and today() - _day(l["date"]) < timedelta(days=365) for l in labs):
        missing.append("No lab result from the last 12 months.")

    born = _day(patient.dob)
    age = None
    if born:
        t = today()
        age = t.year - born.year - ((t.month, t.day) < (born.month, born.day))
    return {
        "patient": {"id": patient.id, "name": patient.name, "age": age, "dob": patient.dob, "sex": patient.sex,
                    "blood_group": patient.blood_group, "emergency_contact": patient.emergency_contact},
        "allergies": allergies, "conditions": conditions, "medicines": current, "past_medicines": past,
        "labs": labs, "procedures": procedures, "flags": flags, "missing": missing,
        "unverified": sum(f.trust == "unverified" for f in live), "total": len(live),
    }
