"""Smallest examples of the problems named in RESULTS.md. Each one prints what the app does right now.

Run from api/:   python -m eval.repro_problems
Nothing here is fixed or changed. The script only shows the behaviour, so the owners of api/app can decide.
"""
from datetime import timedelta

from .common import app_env


def main():
    app_env()
    from fastapi.testclient import TestClient
    from app.ai import read_simple
    from app.clinical import today
    from app.main import app
    from app.models import SessionLocal, User

    count = [0]

    def person(role, name):
        count[0] += 1
        c = TestClient(app)
        extra = {"speciality": "GP", "hospital": "Hope", "reg_no": "1"} if role == "doctor" else {}
        r = c.post("/api/auth/register", json={"role": role, "name": name, "email": f"u{count[0]}@example.com", "password": "long-enough", **extra})
        c.id = r.json()["user"]["id"]
        if role == "doctor":
            with SessionLocal() as db:
                db.get(User, c.id).approved = True
                db.commit()
        return c

    def upload(c, text):
        r = c.post("/api/patients/me/documents", files={"file": ("rx.txt", text.encode())})
        return c.get(f"/api/documents/{r.json()['id']}").json()

    out = {}
    print("1. A doctor stops a medicine, then the same old paper is uploaded again. Expected: 0 current medicines.")
    for date_line in ("Date: 05/11/2026\n", "Date: 05-Nov-2026\n", ""):
        rx = f"Lotus Hospital\nPatient: Ramesh Kumar\n{date_line}Tab. Metformin 500 mg twice a day\n"
        p, d = person("patient", "Ramesh Kumar"), person("doctor", "Dr. Rao")
        upload(p, rx)
        day = (today() + timedelta(days=1)).isoformat()
        p.post("/api/appointments", json={"doctor_id": d.id, "starts_at": f"{day}T10:00", "reason": "x", "share": True})
        ids = d.get(f"/api/patients/{p.id}/brief").json()["medicines"][0]["ids"]
        d.post(f"/api/patients/{p.id}/visits", json={"complaint": "Review", "stop_ids": ids})
        upload(p, rx)
        n = len(p.get("/api/patients/me/brief").json()["medicines"])
        out[f"stopped/{date_line.strip() or 'no date line'}"] = n
        print(f"   {date_line.strip() or '(no date line)':<20} current medicines at the end: {n}" + ("   <-- the stopped medicine is back" if n else ""))

    print("2. Papers in the account of \"Ramesh Kumar\". Status \"read\" = facts added, \"wrong_name\" = held back.")
    cases = [("own paper, full name", "Patient: Ramesh Kumar"),
             ("own paper, initial + surname, with age on the same line", "Name: Mr. R. Kumar     Age/Sex: 58/M"),
             ("own paper, initial + surname alone", "Name: Mr. R. Kumar"),
             ("own paper, other spelling", "Patient: Ramesh Kumaar"),
             ("OTHER person, different name", "Patient: Suresh Babu"),
             ("OTHER person, same surname, full name", "Patient: Lakshmi Kumar"),
             ("OTHER person, same surname, initial + surname alone", "Name: Mrs. L. Kumar"),
             ("OTHER person, name line the reader does not know", "Pt: Suresh Babu, 61/M")]
    for label, line in cases:
        p = person("patient", "Ramesh Kumar")
        doc = upload(p, f"Lotus Hospital\n{line}\nDate: 05/11/2026\nTab. Metformin 500 mg twice a day\n")
        out[f"name/{label}"] = doc["status"]
        print(f"   {label:<58} {line:<40} -> {doc['status']}, {len(doc['facts'])} fact(s) added")

    print("3. Lines that are not lab results but are read as lab results by the rule-based reader:")
    facts = read_simple("Clinic\nAge: 55 Y\nWeight: 74 kg\nHbA1c: 7.4 %\n").facts
    out["labs"] = [f.name for f in facts]
    print("   read_simple('Clinic\\nAge: 55 Y\\nWeight: 74 kg\\nHbA1c: 7.4 %') ->", [(f.type, f.name, f.value, f.unit) for f in facts])
    return out


if __name__ == "__main__":
    main()
