"""Makes the imaginary dataset of past medical records used by the evaluation.

EVERYTHING HERE IS IMAGINARY. The 30 patients, the 8 hospitals and labs, the doctors, the registration
numbers and every paper are invented by this script. No real person or hospital is described. The medicine
names and doses are ordinary real ones, used in a plausible way, only so that the papers look like real
Indian papers. This is test data, not medical advice.

Run from api/:   python -m eval.make_records            (writes api/eval/data/)
The seed is fixed, so the same files are written every time.

What is built in on purpose (each one is labelled in the ground truth):
  (a) papers that belong to another person (wrong-patient uploads), in three kinds:
      different_name     the other name is readable and shares no word with the account owner
      shared_name_word   a family member with the same surname
      name_not_readable  the paper writes the name in a way the simple reader does not pick up
  (b) the same medicine at different doses in different papers (tag "dose_change_old" / "dose_change_new")
  (c) an allergy that only one hospital wrote down (tag "allergy_only_here")
  (d) old papers with a medicine that a doctor later stops (tag "has_stopped_later"); the stop itself is done
      by run_gate.py as a visit in the app
  (e) duplicate papers (duplicate_of)
  (g) a suspected illness written after the diagnosis ("Viral fever, ? Dengue") on some papers. A suspected
      illness is not a fact (the app's own reading rules say so), so it is NOT in the ground truth.
  (f) noisy copies that imitate a bad scan (noisy_copy_of). For a changed fact the truth keeps the true value
      and, under "as_written", what the noisy paper literally says.

Layouts (the "difficulty" is how far the layout is from the simple "Label: value" style):
  H1, H2  easy    labelled lines, full words                      H7  easy lab    "HbA1c: 7.4 %"
  H3, H4  medium  clinic shorthand (K/C/O, T., BD, x 5 days)      H4  medium lab  "HbA1c - 7.4 %"
  H5, H6  hard    letterhead, brand names, tables                 H8  hard lab    columns with ranges
"""
import argparse
import json
import random
import shutil
from datetime import date, timedelta
from pathlib import Path

from .common import DATA_DIR

SEED = 20261223
LAST_DAY = date(2026, 10, 15)  # every paper is older than this, so no short course is still running at run time

HOSPITALS = {
    "H1": dict(name="Sanjeevani Clinic", place="12 Station Road, Warangal", difficulty="easy", doctor="Dr. S. Murthy, MBBS, MD"),
    "H2": dict(name="Lotus Family Hospital", place="Nehru Nagar, Khammam", difficulty="easy", doctor="Dr. Anitha Rao, MD (General Medicine)"),
    "H3": dict(name="DR. RAO'S DIABETES & THYROID CARE", place="Opp. Bus Stand, Nizamabad", difficulty="medium", doctor="Dr. K. V. Rao MD (Gen Med)"),
    "H4": dict(name="Sri Balaji Nursing Home", place="Gandhi Chowk, Siddipet", difficulty="medium", doctor="Dr. P. Srinivas MBBS DNB"),
    "H5": dict(name="AAROGYA MULTISPECIALITY HOSPITAL", place="Road No. 3, Banjara Hills, Hyderabad", difficulty="hard", doctor="Dr. Farhan Ali, MD, DM"),
    "H6": dict(name="NIZAM CITY HOSPITAL", place="Abids, Hyderabad - 500001", difficulty="hard", doctor="Dr. Meera Krishnan, MS"),
    "H7": dict(name="Deccan Diagnostics", place="Plot 9, Main Road, Karimnagar", difficulty="easy", doctor="Dr. L. Prasad, MD (Pathology)"),
    "H8": dict(name="KAKATIYA PATH LABS", place="Hanamkonda, Warangal", difficulty="hard", doctor="Dr. R. Sudha, MD (Biochemistry)"),
}
NAME_READABLE = ("H1", "H2", "H3", "H5", "H7", "H8")  # the name is on a "Patient:", "Patient Name:" or "Name:" line
NAME_NOT_READABLE = ("H4", "H6")

# id, name, sex, year of birth, conditions
PATIENTS = [
    ("P01", "Ramesh Goud", "M", 1968, ["DM", "HTN"]), ("P02", "Lakshmi Goud", "F", 1972, ["THY"]),
    ("P03", "Venkat Reddy", "M", 1959, ["DM", "HTN"]), ("P04", "Sunitha Reddy", "F", 1963, ["HTN"]),
    ("P05", "Imran Sheikh", "M", 1981, ["AST"]), ("P06", "Ayesha Sheikh", "F", 2015, []),
    ("P07", "Anjali Deshmukh", "F", 1990, ["THY"]), ("P08", "Suresh Naidu", "M", 1975, ["DM"]),
    ("P09", "Padma Naidu", "F", 1978, []), ("P10", "Karthik Iyer", "M", 1995, []),
    ("P11", "Meenakshi Iyer", "F", 1966, ["DM", "HTN"]), ("P12", "Joseph Thomas", "M", 1955, ["HTN"]),
    ("P13", "Fatima Begum", "F", 1970, ["DM"]), ("P14", "Arjun Mehta", "M", 2001, ["AST"]),
    ("P15", "Kavitha Rao", "F", 1984, ["THY"]), ("P16", "Prakash Rao", "M", 1950, ["DM", "HTN"]),
    ("P17", "Divya Nair", "F", 1998, []), ("P18", "Harish Patil", "M", 1979, ["HTN"]),
    ("P19", "Sneha Kulkarni", "F", 1992, []), ("P20", "Mohammed Yusuf", "M", 1962, ["DM"]),
    ("P21", "Rekha Sharma", "F", 1958, ["HTN", "THY"]), ("P22", "Vikram Singh", "M", 1987, []),
    ("P23", "Bhavani Chary", "F", 1969, ["DM"]), ("P24", "Naveen Varma", "M", 1993, ["AST"]),
    ("P25", "Saraswathi Pillai", "F", 1948, ["DM", "HTN"]), ("P26", "Gopal Yadav", "M", 1971, ["HTN"]),
    ("P27", "Nandini Joshi", "F", 2012, []), ("P28", "Abdul Rahman", "M", 1965, ["DM"]),
    ("P29", "Tara Banerjee", "F", 1989, ["THY"]), ("P30", "Kiran Chowdary", "M", 1983, []),
]
CONDITION = {"DM": ("Type 2 diabetes", "DM2"), "HTN": ("Hypertension", "HTN"), "THY": ("Hypothyroidism", "Hypothyroidism"),
             "AST": ("Asthma", "Br. asthma")}
FAMILIES = [("P01", "P02"), ("P03", "P04"), ("P05", "P06"), ("P08", "P09"), ("P10", "P11"), ("P15", "P16")]

# Built-in cases. The first five patients carry one of each, so --quick still exercises everything.
ALLERGY_ONE_HOSPITAL = {"P03": ("Sulfa", "H1"), "P07": ("Penicillin", "H3"), "P12": ("NSAIDs", "H5"),
                        "P17": ("Penicillin", "H2"), "P21": ("Sulfa", "H4"), "P26": ("Penicillin", "H6")}
ALLERGY_EVERYWHERE = {"P01": "Penicillin", "P10": "Dust", "P14": "Peanuts", "P23": "Sulfa"}
STOP_CASES = {"P01": "H1", "P05": "H3", "P04": "H2", "P08": "H4", "P11": "H5", "P13": "H1", "P16": "H3", "P18": "H2",
              "P20": "H5", "P25": "H6"}  # patient -> hospital of the old paper
DOSE_CHANGE = {"P01", "P02", "P03", "P07", "P08", "P11", "P15", "P16", "P20", "P25"}
WRONG_UPLOADS = [("P01", "shared_name_word"), ("P04", "shared_name_word"), ("P16", "shared_name_word"),
                 ("P02", "different_name"), ("P05", "different_name"), ("P10", "different_name"), ("P22", "different_name"),
                 ("P03", "name_not_readable"), ("P14", "name_not_readable"), ("P24", "name_not_readable")]
NAME_VARIANTS = {"P02": "Laxmi Gowd", "P25": "P. Saraswati", "P28": "Abdul Rehman"}  # other spellings of the owner's name
N_DUPLICATES, N_NOISY = 8, 12

BRAND = {"Metformin": "Glycomet", "Telmisartan": "Telma", "Amlodipine": "Amlong", "Atorvastatin": "Atorva",
         "Levothyroxine": "Thyronorm", "Montelukast": "Montair", "Pantoprazole": "Pan", "Paracetamol": "Dolo",
         "Amoxicillin": "Mox", "Azithromycin": "Azee", "Cetirizine": "Okacet", "Glimepiride": "Amaryl",
         "Doxofylline": "Doxobid", "Salbutamol": "Asthalin", "Ibuprofen": "Brufen"}
WORDS = {"OD": "once a day", "BD": "twice a day", "TDS": "thrice a day", "HS": "once a day at night", "SOS": "when needed"}
PATTERN = {"OD": "1-0-0", "BD": "1-0-1", "TDS": "1-1-1", "HS": "0-0-1", "SOS": "SOS"}

# lab: (easy name, medium name, hard name, unit, reference range)
LABS = {
    "hba1c": ("HbA1c", "HbA1c", "Glycosylated Hb (HbA1c)", "%", "4.0 - 5.6"),
    "fbs": ("Fasting Blood Sugar", "FBS", "Glucose - Fasting (FBS)", "mg/dL", "70 - 100"),
    "ppbs": ("Post Prandial Blood Sugar", "PPBS", "Glucose - Post Prandial (PPBS)", "mg/dL", "< 140"),
    "creat": ("Serum Creatinine", "S. Creatinine", "Creatinine, Serum", "mg/dL", "0.6 - 1.2"),
    "ldl": ("LDL Cholesterol", "LDL", "LDL Cholesterol (Direct)", "mg/dL", "< 100"),
    "chol": ("Total Cholesterol", "T. Chol", "Cholesterol, Total", "mg/dL", "< 200"),
    "tsh": ("TSH", "TSH", "Thyroid Stimulating Hormone (TSH)", "uIU/mL", "0.4 - 4.0"),
    "hb": ("Haemoglobin", "Hb", "Haemoglobin (Hb)", "g/dL", "12.0 - 16.0"),
    "vitd": ("Vitamin D", "Vit D", "25-OH Vitamin D", "ng/mL", "30 - 100"),
    "aec": ("Absolute Eosinophil Count", "AEC", "Absolute Eosinophil Count (AEC)", "cells/cumm", "40 - 440"),
}
LAB_RANGE = {"hba1c": (6.2, 9.8, 1), "fbs": (96, 210, 0), "ppbs": (140, 310, 0), "creat": (0.7, 1.4, 1), "ldl": (82, 168, 0),
             "chol": (150, 262, 0), "tsh": (0.9, 9.6, 1), "hb": (9.8, 15.4, 1), "vitd": (11, 42, 0), "aec": (120, 780, 0)}
PROFILE_LABS = {"DM": ["hba1c", "fbs", "ppbs", "creat"], "HTN": ["creat", "ldl", "chol"], "THY": ["tsh", "hb"],
                "AST": ["hb", "aec"], "": ["hb", "fbs", "tsh", "chol", "vitd"]}

ACUTE = [  # diagnosis, complaint, medicines (form, name, number, unit, frequency code, days)
    ("Viral fever", "fever x 3 days", [("Tab", "Paracetamol", "650", "mg", "TDS", 3), ("Tab", "Cetirizine", "10", "mg", "HS", 5)]),
    ("Acute pharyngitis", "throat pain x 2 days", [("Cap", "Amoxicillin", "500", "mg", "TDS", 5), ("Tab", "Paracetamol", "650", "mg", "SOS", 0)]),
    ("Acute gastritis", "burning in stomach x 1 week", [("Tab", "Pantoprazole", "40", "mg", "OD", 14)]),
    ("Upper respiratory infection", "cold and cough x 4 days", [("Tab", "Azithromycin", "500", "mg", "OD", 3), ("Tab", "Cetirizine", "10", "mg", "HS", 5)]),
    ("Low back pain", "back pain x 5 days", [("Tab", "Ibuprofen", "400", "mg", "BD", 3), ("Tab", "Pantoprazole", "40", "mg", "OD", 5)]),
]
ACUTE_CHILD = [
    ("Viral fever", "fever x 2 days", [("Syp", "Paracetamol", "5", "ml", "TDS", 3)]),
    ("Acute tonsillitis", "throat pain, fever x 2 days", [("Syp", "Amoxicillin", "5", "ml", "TDS", 5), ("Syp", "Paracetamol", "5", "ml", "SOS", 0)]),
]
ADMISSIONS = [("Acute appendicitis", "Laparoscopic appendicectomy"), ("Dengue fever", ""), ("Right inguinal hernia", "Hernioplasty"),
              ("Cataract right eye", "Phacoemulsification with IOL"), ("Fracture left radius", "Closed reduction and cast"),
              ("Acute gastroenteritis", ""), ("Cholelithiasis", "Laparoscopic cholecystectomy"), ("Renal colic", "")]
DISCHARGE_PATIENTS = ["P02", "P05", "P10", "P13", "P17", "P19", "P22", "P26"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def med(form, name, num, unit, freq, days=0, **extra):
    return dict(form=form, name=name, num=num, unit=unit, freq=freq, days=days, **extra)


# ----------------------------------------------------------------------------------------------------
# Writing one paper. Every writer returns the text and the list of true facts THAT ARE ON THE PAPER.
# ----------------------------------------------------------------------------------------------------
class Paper:
    def __init__(self, spec):
        self.s, self.lines, self.facts = spec, [], []

    def add(self, line=""):
        self.lines.append(line)

    def fact(self, type, name, **kw):
        f = dict(type=type, name=name, also=kw.pop("also", []), dose="", frequency="", frequency_text="", duration_days=0,
                 value="", unit="")
        f.update(kw)
        self.facts.append(f)
        return f

    def named(self, type, names, also=()):
        for i, n in enumerate(names):
            self.fact(type, n, also=[also[i]] if also else [])

    def med_fact(self, m, shown_name, freq_text, days, dose=None):
        true_name = m.get("true_shown", shown_name)
        f = self.fact("medicine", true_name, also=[m["name"]] if m["name"].lower() != true_name.lower() else [],
                      dose=dose or f"{m['num']} {m['unit']}", frequency=m["freq"], frequency_text=freq_text, duration_days=days)
        if "noise" in m:  # what the bad scan literally says
            f["as_written"] = {"name": shown_name, "dose": f"{m.get('w_num', m['num'])} {m['unit']}"}
            f["noise"] = m["noise"]

    def lab_fact(self, l, shown_name):
        f = self.fact("lab", shown_name, value=l["value"], unit=l["unit"])
        if "noise" in l:
            f["as_written"] = {"value": l["w_value"]}
            f["noise"] = l["noise"]


def dmy(d, sep="/"):
    return f"{d.day:02}{sep}{d.month:02}{sep}{d.year}"


def dmon(d):
    return f"{d.day:02}-{MONTHS[d.month - 1]}-{d.year}"


def shown(m, style):
    """The medicine name as this hospital prints it. A noisy copy prints the damaged name instead."""
    base = BRAND.get(m["name"], m["name"]).upper() if style == "brand" else m["name"]
    m["true_shown"] = base
    return m.get("w_name", base)


def num(m):
    return m.get("w_num", m["num"])


def val(l):
    return l.get("w_value", l["value"])


def age_of(s):
    return s["date"].year - s["born"]


def write_h1(p):  # easy: labelled lines, full words
    s, h = p.s, HOSPITALS["H1"]
    p.add(h["name"]); p.add(f"{h['place']}. Ph: 0870-5550101"); p.add(f"Patient: {s['name_written']}")
    p.add(f"Age: {age_of(s)} Y"); p.add(f"Sex: {s['sex']}"); p.add(f"Date: {dmy(s['date'])}")
    if s["known"]:
        p.add("Known history: " + ", ".join(CONDITION[c][0] for c in s["known"])); p.named("condition", [CONDITION[c][0] for c in s["known"]])
    if s["dx"]:
        p.add("Diagnosis: " + ", ".join(s["dx"] + s["suspected"])); p.named("condition", s["dx"])
    if s["allergy"]:
        p.add(f"Allergy: {s['allergy']}"); p.named("allergy", [s["allergy"]])
    p.add(f"Weight: {s['weight']} kg"); p.add(f"BP: {s['bp']} mmHg")
    for m in s["meds"]:
        text = WORDS[m["freq"]] if m["form"] != "Inh" else "2 puffs when needed"
        name = shown(m, "generic")
        p.add(f"{m['form']}. {name} {num(m)} {m['unit']} {text}" + (f" for {m['days']} days" if m["days"] else ""))
        p.med_fact(m, name, text, m["days"])
    p.add("Review after 1 month."); p.add(h["doctor"]); p.add("Reg. No. TS-10231")


def write_h2(p):  # easy: numbered, titles, dots in the date
    s, h = p.s, HOSPITALS["H2"]
    p.add(h["name"]); p.add(h["place"])
    if s["kind"] == "discharge_summary":
        p.add("DISCHARGE SUMMARY")
    p.add(f"Patient Name: {s['name_written']}"); p.add(f"Age/Sex: {age_of(s)} Y / {s['sex']}"); p.add(f"Date: {dmy(s['date'], '.')}")
    if s["known"]:
        p.add("Known history: " + ", ".join(CONDITION[c][0] for c in s["known"])); p.named("condition", [CONDITION[c][0] for c in s["known"]])
    if s["dx"]:
        p.add("Diagnosis: " + ", ".join(s["dx"] + s["suspected"])); p.named("condition", s["dx"])
    if s["procs"]:
        p.add("Procedure: " + ", ".join(s["procs"])); p.named("procedure", s["procs"])
    p.add(f"Allergies: {s['allergy'] or 'No known allergies'}")
    if s["allergy"]:
        p.named("allergy", [s["allergy"]])
    p.add("Medicines on discharge:" if s["kind"] == "discharge_summary" else "Medicines:")
    for i, m in enumerate(s["meds"], 1):
        text = WORDS[m["freq"]] if m["form"] != "Inh" else "2 puffs when needed"
        days = m["days"] or (30 if m.get("chronic") else 0)
        name = shown(m, "generic")
        p.add(f"{i}. {m['form']}. {name} {num(m)} {m['unit']} {text}" + (f" for {days} days" if days else ""))
        p.med_fact(m, name, text, days)
    p.add("Come back if fever or pain increases."); p.add(f"Signature: {h['doctor']}")


def write_h3(p):  # medium: clinic shorthand
    s, h, r = p.s, HOSPITALS["H3"], p.s["rng"]
    p.add(h["name"]); p.add(h["place"]); p.add(f"Name: {s['name_written']}     Age/Sex: {age_of(s)}/{s['sex']}")
    p.add(f"Date: {dmon(s['date'])}     OPD No: {r.randint(1000, 9999)}")
    if s["known"]:
        p.add("K/C/O " + ", ".join(CONDITION[c][1] for c in s["known"]))
        p.named("condition", [CONDITION[c][1] for c in s["known"]], [CONDITION[c][0] for c in s["known"]])
    if s["allergy"]:
        p.add(f"Allergic to: {s['allergy'].lower()}"); p.named("allergy", [s["allergy"].lower()])
    else:
        p.add("NKDA")
    p.add(f"C/o: {s['complaint']}"); p.add(f"O/E: BP {s['bp']}, PR {r.randint(68, 96)}/min")
    if s["dx"]:
        p.add("Imp: " + ", ".join(s["dx"] + s["suspected"])); p.named("condition", s["dx"])
    p.add("Adv:")
    for m in s["meds"]:
        short = {"Tab": r.choice(["Tab", "Tab", "Tab", "T."]), "Cap": r.choice(["Cap", "Cap", "C."])}.get(m["form"], m["form"] + ".")
        text = "2 puffs SOS" if m["form"] == "Inh" else r.choice([m["freq"], PATTERN[m["freq"]]])
        days = m["days"] or (30 if m.get("chronic") and r.random() < 0.5 else 0)
        name = shown(m, "generic")
        p.add(f"{short} {name} {num(m)}{m['unit']} {text}" + (f" x {days} days" if days else ""))
        p.med_fact(m, name, text, days)
    p.add("R/v after 1 month with reports"); p.add(f"Sd/- {h['doctor']}")


def write_h4(p):  # medium: unlabelled name and date, "x 5 days", labs with a dash
    s, h = p.s, HOSPITALS["H4"]
    p.add(h["name"]); p.add(h["place"]); p.add(f"Pt: {s['name_written']}, {age_of(s)}/{s['sex']}"); p.add(f"Dt: {dmy(s['date'])}")
    if s["kind"] == "lab_report":
        p.add("INVESTIGATIONS")
        for l in s["labs"]:
            name = LABS[l["key"]][1]
            p.add(f"{name} - {val(l)} {l['unit']}"); p.lab_fact(l, name)
        p.add("Lab technician: sd/-")
        return
    if s["known"]:
        p.add("H/o " + ", ".join(CONDITION[c][1] for c in s["known"]) + " since few yrs")
        p.named("condition", [CONDITION[c][1] for c in s["known"]], [CONDITION[c][0] for c in s["known"]])
    p.add(f"Drug allergy: {s['allergy'] or 'Nil'}")
    if s["allergy"]:
        p.named("allergy", [s["allergy"]])
    p.add(f"C/o {s['complaint']}")
    if s["dx"]:
        p.add("Dx: " + ", ".join(s["dx"] + s["suspected"])); p.named("condition", s["dx"])
    p.add("Rx")
    for m in s["meds"]:
        text = "2 puffs SOS" if m["form"] == "Inh" else PATTERN[m["freq"]]
        days = m["days"] or (30 if m.get("chronic") else 0)
        name = shown(m, "generic")
        p.add(f"{m['form']}. {name} {num(m)} {m['unit']} {text}" + (f" x {days} days" if days else ""))
        p.med_fact(m, name, text, days)
    p.add("Review SOS"); p.add(h["doctor"])


def write_h5(p):  # hard: letterhead, brand names in capitals, dashes between columns
    s, h, r = p.s, HOSPITALS["H5"], p.s["rng"]
    p.add(h["name"]); p.add(f"(A unit of Aarogya Healthcare) | {h['place']}"); p.add("-" * 60); p.add("OUT-PATIENT PRESCRIPTION")
    p.add(f"UHID: AH-{r.randint(100000, 999999)}        Visit Date : {dmon(s['date'])}")
    p.add(f"Patient Name : {s['name_written']}     Age/Gender : {age_of(s)} Yrs / {'Male' if s['sex'] == 'M' else 'Female'}")
    p.add(f"Consultant : {h['doctor']}")
    if s["known"]:
        p.add("Known case of : " + ", ".join(CONDITION[c][0] + (" Mellitus" if c == "DM" else "") for c in s["known"]))
        p.named("condition", [CONDITION[c][0] + (" Mellitus" if c == "DM" else "") for c in s["known"]])
    p.add(f"Drug Allergies : {s['allergy'] + (' drugs' if s['allergy'] == 'Sulfa' else '') if s['allergy'] else 'Not known'}")
    if s["allergy"]:
        p.named("allergy", [s["allergy"] + (" drugs" if s["allergy"] == "Sulfa" else "")])
    p.add(f"Vitals : BP {s['bp']} mmHg | Wt {s['weight']} kg")
    if s["dx"]:
        p.add("Provisional Diagnosis : " + ", ".join(s["dx"] + s["suspected"])); p.named("condition", s["dx"])
    p.add("Rx")
    for i, m in enumerate(s["meds"], 1):
        text = "2 puffs SOS" if m["form"] == "Inh" else PATTERN[m["freq"]]
        days = m["days"] or (30 if m.get("chronic") else 0)
        name = shown(m, "brand")
        generic = f" ({m['name']})" if m["true_shown"].lower() != m["name"].lower() else ""
        p.add(f" {i}) {m['form'].upper()}. {name} {num(m)} {m['unit'].upper()}{generic}  --  {text}  --  after food" + (f"  --  {days} days" if days else ""))
        p.med_fact(m, name, text, days)
    p.add("-" * 60); p.add("Next review: after 4 weeks with reports."); p.add("This is a computer generated prescription.")
    p.add("For appointments call 040-5550188 | Emergency 24x7")


def write_h6(p):  # hard: tables with bars; brand and strength without a unit
    s, h, r = p.s, HOSPITALS["H6"], p.s["rng"]
    p.add(h["name"]); p.add(h["place"]); p.add("=" * 56)
    p.add("DISCHARGE SUMMARY" if s["kind"] == "discharge_summary" else "OPD CASE SHEET")
    p.add(f"Name of Patient : {s['name_written']}        Age / Sex : {age_of(s)} Y / {s['sex']}")
    if s["kind"] == "discharge_summary":
        p.add(f"IP No : {r.randint(10000, 99999)}     D.O.A : {dmon(s['date'] - timedelta(days=4))}     D.O.D : {dmon(s['date'])}")
    else:
        p.add(f"OP No : {r.randint(10000, 99999)}     Date of visit : {dmon(s['date'])}")
    if s["known"]:
        p.add("PAST HISTORY : Known " + " / ".join(CONDITION[c][1] for c in s["known"]))
        p.named("condition", [CONDITION[c][1] for c in s["known"]], [CONDITION[c][0] for c in s["known"]])
    p.add(f"Known Allergies : {s['allergy'] or 'None reported'}")
    if s["allergy"]:
        p.named("allergy", [s["allergy"]])
    if s["dx"]:
        p.add("FINAL DIAGNOSIS : " + ", ".join(s["dx"] + s["suspected"])); p.named("condition", s["dx"])
    if s["procs"]:
        p.add("PROCEDURE DONE : " + ", ".join(s["procs"])); p.named("procedure", s["procs"])
    if s["kind"] == "discharge_summary":
        p.add("COURSE IN HOSPITAL : Patient was admitted with the above complaints and treated with")
        p.add("Inj. Ceftriaxone 1 g IV BD for 3 days, IV fluids and supportive care. Condition at discharge: stable.")
        p.fact("medicine", "Ceftriaxone", dose="1 g", frequency="BD", frequency_text="BD", duration_days=3)
    p.add("ADVICE ON DISCHARGE :" if s["kind"] == "discharge_summary" else "TREATMENT ADVISED :")
    p.add("| Sl | Medicine              | Frequency | Duration |")
    for i, m in enumerate(s["meds"], 1):
        text = "2 puffs SOS" if m["form"] == "Inh" else PATTERN[m["freq"]]
        days = m["days"] or (30 if m.get("chronic") else 0)
        name = shown(m, "brand")
        p.add(f"| {i:<2} | {(m['form'].upper() + ' ' + name + ' ' + num(m)):<21} | {text:<9} | {(str(days) + ' days') if days else 'to continue':<8} |")
        p.med_fact(m, name, text, days)
    p.add("Review in OPD after 1 week."); p.add(f"Consultant : {h['doctor']}"); p.add("(Signature and seal)")


def write_h7(p):  # easy lab
    s, h = p.s, HOSPITALS["H7"]
    p.add(h["name"]); p.add(h["place"]); p.add(f"Patient: {s['name_written']}"); p.add(f"Age/Sex: {age_of(s)} Y / {s['sex']}")
    p.add(f"Date: {dmy(s['date'])}"); p.add("Ref. by: Self"); p.add("LABORATORY REPORT")
    for l in s["labs"]:
        name = LABS[l["key"]][0]
        p.add(f"{name}: {val(l)} {l['unit']}"); p.lab_fact(l, name)
    p.add("--- End of report ---"); p.add(h["doctor"])


def write_h8(p):  # hard lab: columns and reference ranges
    s, h, r = p.s, HOSPITALS["H8"], p.s["rng"]
    p.add(h["name"]); p.add(h["place"]); p.add("=" * 64)
    p.add(f"Name      : {s['name_written']:<28} Sample Date : {dmon(s['date'])}")
    p.add(f"Age / Sex : {age_of(s)} Y / {s['sex']:<22} Lab No      : KP{r.randint(10000, 99999)}")
    p.add("-" * 64); p.add(f"{'TEST':<34}{'RESULT':<9}{'UNIT':<12}REF. RANGE"); p.add("-" * 64)
    for l in s["labs"]:
        name = LABS[l["key"]][2]
        p.add(f"{name:<34}{val(l):<9}{l['unit']:<12}{LABS[l['key']][4]}"); p.lab_fact(l, name)
    p.add("-" * 64); p.add("Interpretation to be done by the treating doctor."); p.add(f"Verified by : {h['doctor']}")


WRITERS = dict(H1=write_h1, H2=write_h2, H3=write_h3, H4=write_h4, H5=write_h5, H6=write_h6, H7=write_h7, H8=write_h8)


def render(spec):
    """Text and true facts for one paper. The paper's own seed makes a re-render give the same text."""
    spec = {**spec, "rng": random.Random(spec["seed"])}
    p = Paper(spec)
    WRITERS[spec["hospital"]](p)
    return "\n".join(p.lines) + "\n", p.facts


def name_on_paper(name, sex, born, hospital, when):
    first, last = name.split(" ", 1)
    title = ("Master" if sex == "M" else "Baby") if when.year - born < 14 else ("Mr." if sex == "M" else "Mrs." if when.year - born > 27 else "Ms.")
    return {"H1": name, "H2": f"{title} {name}", "H3": f"{title} {first[0]}. {last}", "H4": name, "H5": f"{title} {name.upper()}",
            "H6": f"{title} {name}", "H7": name, "H8": f"{title} {name}"}[hospital]


# ----------------------------------------------------------------------------------------------------
# The story of each patient
# ----------------------------------------------------------------------------------------------------
def story(pid, name, sex, born, conds, rng):
    """Returns the list of paper specs for this patient, plus the true current medicines."""
    specs, current = [], []
    child = born > 2010
    allergy_all = ALLERGY_EVERYWHERE.get(pid, "")
    allergy_one, allergy_hospital = ALLERGY_ONE_HOSPITAL.get(pid, ("", ""))

    def spec(when, hospital, kind, **kw):
        s = dict(uploader=pid, true_patient=pid, date=when, hospital=hospital, kind=kind, sex=sex, born=born, known=[], dx=[], procs=[],
                 meds=[], labs=[], suspected=[], allergy=allergy_all, complaint="routine follow up", tags=[], weight=rng.randint(52, 88),
                 bp=f"{rng.choice([118, 124, 130, 136, 142, 150])}/{rng.choice([76, 80, 84, 90])}", seed=rng.randrange(10**9),
                 name_written=name_on_paper(name, sex, born, hospital, when))
        s.update(kw)
        specs.append(s)
        return s

    def labs_for(keys):
        out = []
        for k in keys:
            lo, hi, places = LAB_RANGE[k]
            out.append(dict(key=k, value=f"{rng.uniform(lo, hi):.{places}f}", unit=LABS[k][3]))
        return out

    def lab_paper(when, keys):
        spec(when, rng.choice(["H7", "H7", "H4", "H8", "H8"]), "lab_report", labs=labs_for(keys))

    def acute(when, hospital=None, known=()):
        dx, complaint, meds = rng.choice(ACUTE_CHILD if child else ACUTE)
        spec(when, hospital or rng.choice(["H1", "H2", "H3", "H4", "H5", "H6"]), "prescription", dx=[dx], complaint=complaint,
             known=list(known), meds=[med(*m) for m in meds],
             suspected=["? Dengue"] if dx == "Viral fever" and rng.random() < 0.5 else [])

    def admission(when):
        dx, proc = rng.choice(ADMISSIONS)
        meds = [med("Tab", "Paracetamol", "650", "mg", "TDS", 3), med("Tab", "Pantoprazole", "40", "mg", "OD", 5)]
        spec(when, rng.choice(["H2", "H6"]), "discharge_summary", dx=[dx], procs=[proc] if proc else [], known=list(conds), meds=meds)

    if not conds:  # healthy people: a few acute visits, a check-up, maybe one admission
        when = date(2022, 1, 1) + timedelta(days=rng.randint(0, 700))
        plan = ["acute", "lab", "acute"][: rng.choice([2, 3, 3])]
        if pid in DISCHARGE_PATIENTS:
            plan.append("admission")
        first = True
        for step in plan:
            hospital = allergy_hospital if first and allergy_one else None
            if step == "acute":
                acute(when, hospital)
                if hospital:
                    specs[-1]["allergy"] = allergy_one; specs[-1]["tags"].append("allergy_only_here")
                first = False
            elif step == "lab":
                lab_paper(when, rng.sample(PROFILE_LABS[""], 3))
            else:
                admission(when)
            when += timedelta(days=rng.randint(120, 420))
        return specs, current

    # People with a long-term illness: first prescription, lab, follow-up at another hospital, then one more paper.
    main = []
    if "DM" in conds:
        main.append(["Tab", "Metformin", ["500", "1000"], "mg", "BD"])
    if "HTN" in conds:
        main.append(rng.choice([["Tab", "Telmisartan", ["40", "80"], "mg", "OD"], ["Tab", "Amlodipine", ["5", "10"], "mg", "OD"]]))
    if "THY" in conds:
        main.append(["Tab", "Levothyroxine", ["50", "75"], "mcg", "OD"])
    if "AST" in conds:
        main.append(["Tab", "Montelukast", ["10", "10"], "mg", "HS"])
        main.append(["Inh", "Salbutamol", ["100", "100"], "mcg", "SOS"])
    extra = None
    if pid in STOP_CASES:  # an add-on medicine on the first paper only; a doctor stops it later in the app
        extra = {"DM": ("Tab", "Glimepiride", "1", "mg", "OD"), "HTN": ("Tab", "Atorvastatin", "10", "mg", "HS"),
                 "AST": ("Tab", "Doxofylline", "400", "mg", "BD"), "THY": ("Tab", "Atorvastatin", "10", "mg", "HS")}[conds[0]]

    def regimen(step):
        return [med(f, n, doses[step], u, fr, chronic=True) for f, n, doses, u, fr in main]

    t1 = date(2022, 1, 1) + timedelta(days=rng.randint(0, 630))
    t2, t3 = t1 + timedelta(days=rng.randint(150, 360)), t1 + timedelta(days=rng.randint(380, 700))
    t4 = t3 + timedelta(days=rng.randint(150, 360))
    lab_keys = list(dict.fromkeys(k for c in conds for k in PROFILE_LABS[c]))

    h_first = STOP_CASES.get(pid) or allergy_hospital or rng.choice(["H1", "H2", "H3", "H4", "H5", "H6"])
    s1 = spec(t1, h_first, "prescription", known=list(conds), meds=regimen(0), complaint="tiredness x 2 weeks")
    if extra:
        s1["meds"].append(med(*extra, chronic=True, stopped_later=True)); s1["tags"].append("has_stopped_later")
        current.append((extra[1], f"{extra[2]} {extra[3]}"))
    if allergy_one:
        s1["allergy"] = allergy_one; s1["tags"].append("allergy_only_here")
    lab_paper(t2, rng.sample(lab_keys, min(len(lab_keys), rng.choice([2, 3]))))
    step = 1 if pid in DOSE_CHANGE else 0
    s3 = spec(t3, rng.choice([h for h in ["H1", "H2", "H3", "H4", "H5", "H6"] if h != h_first]), "prescription", known=list(conds),
              meds=regimen(step), complaint="review")
    if step:
        s1["tags"].append("dose_change_old"); s3["tags"].append("dose_change_new")
    for f, n, doses, u, fr in main:
        current.append((n, f"{doses[step]} {u}"))
    if pid in DISCHARGE_PATIENTS:
        admission(t4)
    elif rng.random() < 0.45:
        if rng.random() < 0.5:
            lab_paper(t4, rng.sample(lab_keys, min(len(lab_keys), 2)))
        else:
            acute(t4, known=conds)
    return specs, current


# ----------------------------------------------------------------------------------------------------
# Bad scans
# ----------------------------------------------------------------------------------------------------
def damage_word(word, rng):
    i = rng.randint(1, len(word) - 2)
    if rng.random() < 0.5:
        return word[:i] + word[i + 1:], "name_dropped_letter"
    return word[:i] + word[i + 1] + word[i] + word[i + 2:], "name_swapped_letters"


def damage_number(text, rng):
    options = []
    if len(text) > 1 and "." not in text:
        options.append((text[:-1], "number_dropped_digit"))
    if "." in text:
        options.append((text.replace(".", ""), "number_dropped_point"))
    if "0" in text:
        options.append((text.replace("0", "O", 1), "number_zero_read_as_letter_O"))
    if len(text) > 1 and text[0] != text[1] and "." not in text:
        options.append((text[1] + text[0] + text[2:], "number_swapped_digits"))
    return rng.choice(options) if options else (text + "0", "number_extra_digit")


def noisy_copy(spec, rng):
    """A copy of the paper with one or two damaged medicine or lab tokens."""
    s = {**spec, "meds": [dict(m) for m in spec["meds"]], "labs": [dict(l) for l in spec["labs"]], "tags": list(spec["tags"])}
    style = "brand" if spec["hospital"] in ("H5", "H6") else "generic"
    items = [("med", m) for m in s["meds"]] + [("lab", l) for l in s["labs"]]
    for kind, item in rng.sample(items, min(len(items), 2)):
        if kind == "lab":
            item["w_value"], item["noise"] = damage_number(item["value"], rng)
        elif rng.random() < 0.5:
            item["w_num"], item["noise"] = damage_number(item["num"], rng)
        else:
            base = BRAND.get(item["name"], item["name"]).upper() if style == "brand" else item["name"]
            word, item["noise"] = damage_word(base, rng)
            item["w_name"] = word
    return s


# ----------------------------------------------------------------------------------------------------
def build(out: Path = DATA_DIR) -> dict:
    rng = random.Random(SEED)
    stories, truth_current = {}, {}
    for pid, name, sex, born, conds in PATIENTS:
        stories[pid], truth_current[pid] = story(pid, name, sex, born, conds, random.Random(f"{SEED}-{pid}"))
        assert all(s["date"] <= LAST_DAY for s in stories[pid])
    info = {p[0]: p for p in PATIENTS}
    family = {a: b for a, b in FAMILIES} | {b: a for a, b in FAMILIES}

    # other spellings of the owner's own name, on one paper with a readable name line
    for pid, other in NAME_VARIANTS.items():
        s = next(s for s in stories[pid] if s["hospital"] in NAME_READABLE)
        s["name_written"], s["name_variant"] = other, True

    base = {pid: list(specs) for pid, specs in stories.items()}
    extras = {pid: [] for pid in stories}

    # (a) papers of another person
    order = [p[0] for p in PATIENTS]
    for uploader, kind in WRONG_UPLOADS:
        if kind == "shared_name_word":
            owners, where = [family[uploader]], NAME_READABLE
        else:
            owners = [p for p in rng.sample(order, len(order)) if p != uploader and p != family.get(uploader)
                      and not set(info[p][1].lower().split()) & set(info[uploader][1].lower().split())]
            where = NAME_READABLE if kind == "different_name" else NAME_NOT_READABLE
        source = next(s for o in owners for s in base[o] if s["hospital"] in where and not s.get("name_variant"))
        extras[uploader].append({**source, "uploader": uploader, "wrong_patient_kind": kind, "tags": [*source["tags"], "wrong_patient"]})

    # (e) duplicates and (f) noisy copies; the first five patients get some so that --quick covers them
    flat = [(pid, i) for pid in order for i in range(len(base[pid]))]
    dup = [("P02", 0), ("P04", 0)] + rng.sample([x for x in flat if x[0] > "P05"], N_DUPLICATES - 2)
    for pid, i in dup:
        extras[pid].append({**base[pid][i], "duplicate_of_index": i})
    # four noisy copies from each difficulty level; two are fixed inside the first five patients
    noisy = [("P01", 0), ("P03", 2)]
    for level in ("easy", "medium", "hard"):
        pool = [(pid, i) for pid, i in flat if pid > "P05" and (base[pid][i]["meds"] or base[pid][i]["labs"])
                and HOSPITALS[base[pid][i]["hospital"]]["difficulty"] == level]
        have = sum(HOSPITALS[base[pid][i]["hospital"]]["difficulty"] == level for pid, i in noisy)
        noisy += rng.sample(pool, N_NOISY // 3 - have)
    for pid, i in noisy:
        extras[pid].append({**noisy_copy(base[pid][i], rng), "noisy_copy_of_index": i})

    if out.exists():
        shutil.rmtree(out)
    (out / "papers").mkdir(parents=True)
    (out / "truth").mkdir()
    patients_out, counts = [], dict(papers=0, base=0, wrong_patient=0, duplicate=0, noisy=0)
    for pid, name, sex, born, conds in PATIENTS:
        ids = [f"{pid}-{i + 1:02}" for i in range(len(base[pid]) + len(extras[pid]))]
        # upload order: by date; a copy comes after its original
        entries = sorted(enumerate(base[pid] + extras[pid]), key=lambda e: (e[1]["date"], e[0]))
        paper_ids = []
        for position, s in entries:
            paper_id = ids[position]
            text, facts = render(s)
            h = HOSPITALS[s["hospital"]]
            wrong = s.get("wrong_patient_kind")
            truth = {
                "paper_id": paper_id, "uploaded_by": pid, "true_patient": s["true_patient"],
                "true_patient_name": info[s["true_patient"]][1], "belongs_to_uploader": s["true_patient"] == pid,
                "wrong_patient_kind": wrong, "name_as_written": s["name_written"], "name_variant": bool(s.get("name_variant")),
                "date": s["date"].isoformat(), "hospital": s["hospital"], "hospital_name": h["name"], "kind": s["kind"],
                "difficulty": h["difficulty"], "noisy": "noisy_copy_of_index" in s,
                "noisy_copy_of": ids[s["noisy_copy_of_index"]] if "noisy_copy_of_index" in s else None,
                "duplicate_of": ids[s["duplicate_of_index"]] if "duplicate_of_index" in s else None,
                "tags": s["tags"], "facts": facts,
            }
            truth["role"] = "wrong_patient" if wrong else "duplicate" if truth["duplicate_of"] else "noisy" if truth["noisy"] else "base"
            counts["papers"] += 1
            counts[truth["role"]] += 1
            (out / "papers" / f"{paper_id}.txt").write_text(text)
            (out / "truth" / f"{paper_id}.json").write_text(json.dumps(truth, indent=1, ensure_ascii=False) + "\n")
            paper_ids.append(paper_id)
        stop = None
        if pid in STOP_CASES:
            i = next(i for i, s in enumerate(base[pid]) if "has_stopped_later" in s["tags"])
            m = next(m for m in base[pid][i]["meds"] if m.get("stopped_later"))
            stop = {"paper_id": ids[i], "name": m["name"], "dose": f"{m['num']} {m['unit']}"}
        allergy = ALLERGY_EVERYWHERE.get(pid) or ALLERGY_ONE_HOSPITAL.get(pid, ("",))[0]
        patients_out.append({
            "id": pid, "name": name, "sex": sex, "dob": f"{born}-06-15", "conditions": [CONDITION[c][0] for c in conds],
            "allergy": allergy, "allergy_only_one_hospital": pid in ALLERGY_ONE_HOSPITAL, "dose_change": pid in DOSE_CHANGE and bool(conds),
            "current_medicines": [{"name": n, "dose": d} for n, d in truth_current[pid]], "stop_case": stop, "papers": paper_ids})
    manifest = {"note": "Imaginary data made by eval/make_records.py. No real person, hospital or doctor is described.",
                "seed": SEED, "patients": len(PATIENTS), "counts": counts,
                "hospitals": {k: {"name": v["name"], "difficulty": v["difficulty"], "imaginary": True} for k, v in HOSPITALS.items()}}
    (out / "patients.json").write_text(json.dumps(patients_out, indent=1, ensure_ascii=False) + "\n")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DATA_DIR)
    args = parser.parse_args()
    m = build(args.out)
    print(f"Wrote {m['counts']['papers']} imaginary papers for {m['patients']} imaginary patients to {args.out}")
    print(json.dumps(m["counts"]))
