"""Fill an EMPTY database with imaginary people so you can try the app.

    python -m app.seed
"""
import secrets
import sys
from datetime import timedelta

from sqlalchemy import select

from .clinical import today
from .config import FILES_DIR
from .main import SLOTS, read_in_background, share_for
from .models import Appointment, Document, Fact, Policy, Schedule, SessionLocal, User
from .security import hash_password

PASSWORD = "demo-1234"


def ago(days: int) -> str:
    return (today() - timedelta(days=days)).isoformat()


PAPERS = [
    ("Discharge summary 2023", f"""Sunrise Clinic (imaginary)
Discharge summary
Patient: Ramesh Kumar
Date: {ago(1100)}
Diagnosis: Chest infection
Allergy: Penicillin
Tab. Azithromycin 500 mg once a day for 5 days
"""),
    ("Diabetes prescription", f"""Lotus Hospital (imaginary)
Patient: Ramesh Kumar
Date: {ago(400)}
Diagnosis: Type 2 diabetes, High blood pressure
Tab. Metformin 500 mg twice a day after food
Tab. Telmisartan 40 mg once a day in the morning
"""),
    ("Blood test", f"""City Diagnostics (imaginary)
Patient: Ramesh Kumar
Date: {ago(390)}
HbA1c: 8.1 %
Creatinine: 1.0 mg/dL
"""),
    ("Follow-up prescription", f"""Green Valley Hospital (imaginary)
Patient: Ramesh Kumar
Date: {ago(60)}
Tab. Metformin 1000 mg twice a day after food
HbA1c: 7.4 %
"""),
]

# Every name, number and clause here is invented, so the insurance screen has something to show.
POLICY = ("Family health policy", """Suraksha Sample Health Insurance (imaginary)
Policy schedule and main clauses. This is an invented example, not a real policy.

Insured person: Ramesh Kumar
Policy number: DEMO-0001

1. Room rent
Room rent is covered up to a normal single private room. If a costlier room is chosen, the other hospital charges are reduced in the same proportion.

2. Waiting period
No claim is payable for an illness in the first 30 days of the policy, except for an accident. Illnesses the insured person already had before the policy started are covered after 36 months of continuous cover.

3. Cataract
Cataract surgery is covered after a waiting period of 24 months. The amount payable for cataract surgery is limited for each eye in one policy year, as shown in the policy schedule.

4. Exclusions
The policy does not pay for cosmetic treatment, spectacles and contact lenses, vitamins and tonics that are not part of treatment, or hospital stays only for tests.

5. Claim documents
To make a claim, send the filled claim form, the discharge summary, the original hospital bills and receipts, the doctor's prescriptions and the test reports within 30 days of leaving the hospital.
""")


def run() -> None:
    with SessionLocal() as db:
        if db.scalars(select(User)).first():
            sys.exit("The database already has people in it. Nothing was changed.")
        pw = hash_password(PASSWORD)
        ramesh = User(role="patient", name="Ramesh Kumar", email="ramesh@example.com", password_hash=pw,
                      health_id="482173952046", phone="9000000001", food="vegetarian", dob="1968-04-12", sex="Male", blood_group="B+", emergency_contact="Sita Kumar (wife)")
        lakshmi = User(role="patient", name="Lakshmi Devi", email="lakshmi@example.com", password_hash=pw,
                       health_id="731904628815", phone="9000000002", dob="1990-09-30", sex="Female")
        anita = User(role="doctor", name="Dr. Anita Rao", email="anita@example.com", password_hash=pw,
                     speciality="General physician", hospital="Hope Hospital", reg_no="DEMO-001", approved=True)
        imran = User(role="doctor", name="Dr. Imran Ali", email="imran@example.com", password_hash=pw,
                     speciality="Heart specialist", hospital="Hope Hospital", reg_no="DEMO-002", approved=True)
        desk = User(role="staff", name="Hope Hospital Reception", email="desk@example.com", password_hash=pw,
                    hospital="Hope Hospital", approved=True)
        db.add_all([ramesh, lakshmi, anita, imran, desk])
        db.flush()
        ids = []
        for title, text in PAPERS:
            name = secrets.token_hex(16)
            (FILES_DIR / name).write_text(text)
            d = Document(patient_id=ramesh.id, uploaded_by=ramesh.id, title=title, file_name=name, mime="text/plain")
            db.add(d)
            db.flush()
            ids.append(d.id)
        db.add(Fact(patient_id=lakshmi.id, type="condition", name="Asthma", date=ago(900)))
        db.add(Policy(patient_id=ramesh.id, title=POLICY[0], text=POLICY[1].strip()))
        # Dr. Anita Rao has saved her own timings. Dr. Imran Ali has not, so he shows the default.
        db.add(Schedule(doctor_id=anita.id, days=[0, 1, 2, 3, 4, 5], start="09:30", end="16:30", slot_minutes=30,
                        break_start="13:00", break_end="14:00"))
        day = today() + timedelta(days=1)
        if day.weekday() == 6:  # she does not work on Sunday
            day += timedelta(days=1)
        tomorrow = day.isoformat()
        for person, slot, reason, share in [(ramesh, SLOTS[1], "Fever and sore throat for three days", True),
                                            (lakshmi, SLOTS[3], "Routine check", False)]:
            a = Appointment(patient_id=person.id, doctor_id=anita.id, starts_at=f"{tomorrow}T{slot}", reason=reason)
            db.add(a)
            db.flush()
            if share:
                share_for(db, a, person)
        db.commit()
    for i in ids:
        read_in_background(i)
    print(f"Ready. Password for everyone: {PASSWORD}\n  patient  ramesh@example.com\n  patient  lakshmi@example.com"
          "\n  doctor   anita@example.com\n  doctor   imran@example.com\n  reception  desk@example.com"
          "\nRamesh: health ID 4821 7395 2046, phone 90000 00001")


if __name__ == "__main__":
    run()
