import os
import tempfile

os.environ["MEDIBRIDGE_DATA"] = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""

from datetime import timedelta  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import care, security  # noqa: E402
from app.ai import read_simple  # noqa: E402
from app.clinical import allergy_match, today  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, Consent, SessionLocal, User, engine, now, prepare_database  # noqa: E402

RX = """Lotus Hospital
Patient: Ramesh Kumar
Date: 05/11/2026
Diagnosis: Type 2 diabetes
Allergy: Penicillin
Tab. Metformin 500 mg twice a day
"""


@pytest.fixture(autouse=True)
def clean():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    security._attempts.clear()


def person(role, name, email, approve=True):
    c = TestClient(app)
    extra = {"speciality": "GP", "hospital": "Hope", "reg_no": "1"} if role == "doctor" else {}
    r = c.post("/api/auth/register", json={"role": role, "name": name, "email": email, "password": "long-enough", **extra})
    assert r.status_code == 200, r.text
    c.id = r.json()["user"]["id"]
    if role == "doctor" and approve:
        with SessionLocal() as db:
            db.get(User, c.id).approved = True
            db.commit()
    return c


@pytest.fixture
def ramesh():
    return person("patient", "Ramesh Kumar", "r@example.com")


@pytest.fixture
def doctor():
    return person("doctor", "Dr. Rao", "d@example.com")


def upload(c, text=RX, pid="me", name="rx.txt"):
    r = c.post(f"/api/patients/{pid}/documents", files={"file": (name, text if isinstance(text, bytes) else text.encode())})
    assert r.status_code == 200, r.text
    return c.get(f"/api/documents/{r.json()['id']}").json()


def book(p, d, share, time="10:00"):
    day = today() + timedelta(days=1)
    if day.weekday() == 6:  # doctors are closed on Sunday unless they change their timings
        day += timedelta(days=1)
    return p.post("/api/appointments", json={"doctor_id": d.id, "starts_at": f"{day}T{time}", "reason": "Fever", "share": share})


def test_upload_becomes_a_brief(ramesh):
    doc = upload(ramesh)
    assert doc["status"] == "read" and doc["date"] == "2026-11-05"
    b = ramesh.get("/api/patients/me/brief").json()
    assert [a["name"] for a in b["allergies"]] == ["Penicillin"]
    assert b["medicines"][0]["name"] == "Metformin" and b["medicines"][0]["detail"]["dose"] == "500 mg"
    assert b["medicines"][0]["trust"] == "unverified" and b["medicines"][0]["source"]["id"] == doc["id"]


def test_doctor_sees_history_before_the_appointment(ramesh, doctor):
    upload(ramesh)
    assert doctor.get(f"/api/patients/{ramesh.id}/brief").status_code == 403
    assert book(ramesh, doctor, share=True).status_code == 200
    a = doctor.get("/api/appointments").json()[0]
    assert a["preview"]["allergies"] == ["Penicillin"] and a["preview"]["medicines"] == ["Metformin 500 mg"]
    assert doctor.get(f"/api/patients/{ramesh.id}/brief").status_code == 200
    assert "Opened the summary" in [x["action"] for x in ramesh.get("/api/access-log").json()]


def test_no_sharing_means_no_access_anywhere(ramesh, doctor):
    doc = upload(ramesh)
    book(ramesh, doctor, share=False)
    a = doctor.get("/api/appointments").json()[0]
    assert "preview" not in a and a["shared"] is False
    pid = ramesh.id
    for path in (f"patients/{pid}/brief", f"patients/{pid}/timeline", f"documents/{doc['id']}", f"documents/{doc['id']}/file"):
        assert doctor.get(f"/api/{path}").status_code == 403, path
    for path, body in ((f"patients/{pid}/ask", {"question": "allergy?"}), (f"patients/{pid}/visits", {"complaint": "xx"}),
                       (f"patients/{pid}/facts", {"type": "allergy", "name": "Dust"}),
                       (f"patients/{pid}/facts/check", {"ids": [1], "action": "confirm"})):
        assert doctor.post(f"/api/{path}", json=body).status_code == 403, path


def test_revoke_expiry_and_cancel_end_access(ramesh, doctor):
    url = f"/api/patients/{ramesh.id}/brief"
    aid = book(ramesh, doctor, share=True).json()["id"]
    ramesh.post(f"/api/consents/{ramesh.get('/api/consents').json()[0]['id']}/revoke")
    assert doctor.get(url).status_code == 403
    ramesh.post(f"/api/appointments/{aid}/share")
    assert doctor.get(url).status_code == 200
    with SessionLocal() as db:
        for c in db.query(Consent):
            c.expires_at = now() - timedelta(minutes=1)
        db.commit()
    assert doctor.get(url).status_code == 403
    ramesh.post(f"/api/appointments/{aid}/share")
    assert doctor.get(url).status_code == 200
    ramesh.post(f"/api/appointments/{aid}/cancel")
    assert doctor.get(url).status_code == 403


def test_one_patient_cannot_open_another(ramesh):
    doc = upload(ramesh)
    other = person("patient", "Lakshmi Devi", "l@example.com")
    assert other.get(f"/api/patients/{ramesh.id}/brief").status_code == 404
    assert other.get(f"/api/documents/{doc['id']}/file").status_code == 404


def staff(hospital="Hope", email="s@example.com", approve=True):
    c = TestClient(app)
    r = c.post("/api/auth/register", json={"role": "staff", "name": "Front desk", "email": email, "password": "long-enough", "hospital": hospital})
    c.id = r.json()["user"]["id"]
    if approve:
        with SessionLocal() as db:
            db.get(User, c.id).approved = True
            db.commit()
    return c


def ask_otp(desk, doctor, who):
    return desk.post("/api/hospital/requests", json={"patient": who, "doctor_id": doctor.id})


def test_reception_opens_the_record_with_the_patients_otp(ramesh, doctor):
    upload(ramesh)
    desk, number = staff(), ramesh.get("/api/me").json()["health_id"]
    rid = ask_otp(desk, doctor, f"{number[:4]} {number[4:8]} {number[8:]}").json()["id"]
    url = f"/api/patients/{ramesh.id}/brief"
    assert doctor.get(url).status_code == 403
    seen = ramesh.get("/api/requests").json()[0]
    assert seen["hospital"] == "Hope" and seen["doctor"] == "Dr. Rao"
    r = desk.post(f"/api/hospital/requests/{rid}/otp", json={"otp": seen["otp"]})
    assert r.json()["patient"] == "Ramesh Kumar" and "patient_id" not in r.json()
    assert doctor.get("/api/appointments").json()[0]["preview"]["allergies"] == ["Penicillin"]
    assert doctor.get(url).status_code == 200
    # Reception gets the name for the queue, and nothing medical.
    assert desk.get(url).status_code == 403
    assert set(desk.get("/api/appointments").json()[0]) == {"id", "starts_at", "status", "patient", "doctor"}
    # The OTP works once.
    assert desk.post(f"/api/hospital/requests/{rid}/otp", json={"otp": seen["otp"]}).status_code == 410
    assert ramesh.get("/api/requests").json() == []


def test_otp_guessing_is_blocked(ramesh, doctor):
    rid = ask_otp(doctor, doctor, ramesh.get("/api/me").json()["health_id"]).json()["id"]
    otp = ramesh.get("/api/requests").json()[0]["otp"]
    wrong = "000000" if otp != "000000" else "111111"
    url = f"/api/hospital/requests/{rid}/otp"
    assert [doctor.post(url, json={"otp": wrong}).status_code for _ in range(5)] == [400] * 5
    assert doctor.post(url, json={"otp": otp}).status_code == 410


def test_hospital_cannot_learn_who_has_an_account(ramesh, doctor):
    real = ask_otp(doctor, doctor, ramesh.get("/api/me").json()["health_id"])
    fake = ask_otp(doctor, doctor, "999999999999")
    assert real.status_code == fake.status_code == 200 and set(real.json()) == set(fake.json())


def test_patient_can_say_no_and_others_cannot_use_the_request(ramesh, doctor):
    other = person("doctor", "Dr. Ali", "a@example.com")
    rid = ask_otp(doctor, doctor, ramesh.get("/api/me").json()["health_id"]).json()["id"]
    otp = ramesh.get("/api/requests").json()[0]["otp"]
    assert other.post(f"/api/hospital/requests/{rid}/otp", json={"otp": otp}).status_code == 404
    ramesh.post(f"/api/requests/{rid}/decline")
    assert doctor.post(f"/api/hospital/requests/{rid}/otp", json={"otp": otp}).status_code == 403


def test_unapproved_or_other_hospital_accounts_cannot_ask(ramesh, doctor):
    number = ramesh.get("/api/me").json()["health_id"]
    fake = person("doctor", "Dr. Nobody", "n@example.com", approve=False)
    assert ask_otp(fake, fake, number).status_code == 403
    assert ask_otp(staff(email="x@example.com", approve=False), doctor, number).status_code == 403
    assert ask_otp(staff("Another Hospital", "y@example.com"), doctor, number).status_code == 404
    assert [d["name"] for d in ramesh.get("/api/doctors").json()] == ["Dr. Rao"]
    assert book(ramesh, fake, share=True).status_code == 404


def test_reminders_only_for_checked_medicines(ramesh, doctor):
    upload(ramesh)
    m = ramesh.get("/api/care/medicines").json()[0]
    assert m["suggested"] == ["08:00", "20:00"] and not m["checked"]
    body = {"fact_id": m["fact_id"], "times": m["suggested"]}
    assert ramesh.put("/api/care/reminders", json=body).status_code == 409
    book(ramesh, doctor, share=True)
    doctor.post(f"/api/patients/{ramesh.id}/facts/check", json={"ids": [m["fact_id"]], "action": "confirm"})
    assert ramesh.put("/api/care/reminders", json=body).status_code == 200
    rid = ramesh.get("/api/care/medicines").json()[0]["reminder"]["id"]
    ramesh.post(f"/api/care/reminders/{rid}/dose", json={"time": "08:00", "status": "taken"})
    assert ramesh.get("/api/care/medicines").json()[0]["reminder"]["doses"][0] == {"time": "08:00", "status": "taken"}
    ics = ramesh.get("/api/care/reminders.ics").text
    assert "T023000Z" in ics and "T143000Z" in ics and "Metformin" not in ics  # 8 am and 8 pm in India
    # When the doctor stops the medicine, its reminder stops too.
    doctor.post(f"/api/patients/{ramesh.id}/visits", json={"complaint": "Review", "stop_ids": [m["fact_id"]]})
    assert ramesh.get("/api/care/medicines").json() == []
    assert ramesh.get("/api/care/reminders.ics").status_code == 404


def test_medicine_times():
    assert care.suggest_times("1-0-1 after food") == ["08:00", "20:00"]
    assert care.suggest_times("once a day at night") == ["21:00"]
    for unsure in ("once a week", "SOS", "twice a day if needed", "", "as told"):
        assert care.suggest_times(unsure) == [], unsure


def test_food_plan_respects_allergies_and_risky_conditions(ramesh, doctor):
    assert ramesh.post("/api/care/food").json()["meals"] == []  # age not known
    ramesh.patch("/api/me", json={"dob": "1968-04-12", "food": "vegetarian"})
    ramesh.post("/api/patients/me/facts", json={"type": "allergy", "name": "Wheat"})
    ramesh.post("/api/patients/me/facts", json={"type": "allergy", "name": "Milk"})
    plan = ramesh.post("/api/care/food").json()
    foods = " ".join(m["food"] for m in plan["meals"]).lower()
    assert len(plan["meals"]) == 5 and "upma" not in foods and "buttermilk" not in foods and "two rotis" not in foods
    ramesh.post("/api/patients/me/facts", json={"type": "condition", "name": "Chronic kidney disease"})
    plan = ramesh.post("/api/care/food").json()
    assert plan["meals"] == [] and "dietitian" in plan["message"]


def test_prepare_for_a_visit(ramesh):
    upload(ramesh)
    upload(ramesh, RX.replace("500 mg", "1000 mg"))
    r = ramesh.post("/api/patients/me/ask", json={"task": "prepare"}).json()
    assert "different doses" in r["answer"] and r["facts"]


def test_old_database_is_upgraded():
    from sqlalchemy import inspect, text
    with engine.begin() as c:
        c.execute(text("ALTER TABLE visits DROP COLUMN diet"))
    prepare_database()
    assert "diet" in {c["name"] for c in inspect(engine).get_columns("visits")}


def test_visit_warns_about_allergy_then_updates_the_record(ramesh, doctor):
    upload(ramesh)
    aid = book(ramesh, doctor, share=True).json()["id"]
    url = f"/api/patients/{ramesh.id}"
    old = doctor.get(f"{url}/brief").json()["medicines"][0]["ids"]
    visit = {"appointment_id": aid, "complaint": "Fever", "diagnoses": ["Throat infection"], "stop_ids": old,
             "medicines": [{"name": "Amoxicillin", "dose": "500 mg", "duration_days": 5},
                           {"name": "Metformin", "dose": "1000 mg", "frequency": "twice a day"}]}
    r = doctor.post(f"{url}/visits", json=visit)
    assert r.status_code == 409 and "Penicillin" in r.json()["detail"]["warnings"][0]
    assert doctor.get("/api/appointments").json()[0]["status"] == "booked"  # nothing was saved
    visit["medicines"][0]["name"] = "Azithromycin"
    assert doctor.post(f"{url}/visits", json=visit).status_code == 200
    b = ramesh.get("/api/patients/me/brief").json()
    assert {(m["name"], m["detail"]["dose"], m["trust"]) for m in b["medicines"]} == {
        ("Azithromycin", "500 mg", "verified"), ("Metformin", "1000 mg", "verified")}
    assert b["past_medicines"][0]["detail"]["dose"] == "500 mg"
    assert "Throat infection" in [c["name"] for c in b["conditions"]]
    # Uploading the old paper again must not bring the stopped dose back.
    upload(ramesh)
    assert len(ramesh.get("/api/patients/me/brief").json()["medicines"]) == 2


def test_stopping_one_dose_keeps_the_other(ramesh, doctor):
    upload(ramesh)
    upload(ramesh, RX.replace("500 mg", "1000 mg"))
    book(ramesh, doctor, share=True)
    url = f"/api/patients/{ramesh.id}"
    b = doctor.get(f"{url}/brief").json()
    assert any("different doses" in f["text"] for f in b["flags"])
    ids = next(m["ids"] for m in b["medicines"] if m["detail"]["dose"] == "500 mg")
    assert doctor.post(f"{url}/visits", json={"complaint": "Review", "stop_ids": ids}).status_code == 200
    b = doctor.get(f"{url}/brief").json()
    assert [m["detail"]["dose"] for m in b["medicines"]] == ["1000 mg"] and not b["flags"]


def test_checking_facts(ramesh, doctor):
    upload(ramesh)
    book(ramesh, doctor, share=True)
    url = f"/api/patients/{ramesh.id}/facts/check"
    ids = doctor.get(f"/api/patients/{ramesh.id}/brief").json()["allergies"][0]["ids"]
    assert ramesh.post(url, json={"ids": ids, "action": "confirm"}).status_code == 403
    assert ramesh.post(url, json={"ids": ids, "action": "dispute"}).status_code == 200
    b = doctor.get(f"/api/patients/{ramesh.id}/brief").json()
    assert b["allergies"][0]["trust"] == "disputed"  # a patient cannot hide an allergy
    assert doctor.post(url, json={"ids": ids, "action": "correct", "name": "Amoxicillin"}).status_code == 200
    a = doctor.get(f"/api/patients/{ramesh.id}/brief").json()["allergies"]
    assert [(x["name"], x["trust"]) for x in a] == [("Amoxicillin", "verified")]


def test_doctor_confirmation_clears_the_old_medicine_flag(ramesh, doctor):
    upload(ramesh, RX.replace("05/11/2026", "05/11/2024"))
    book(ramesh, doctor, share=True)
    b = doctor.get(f"/api/patients/{ramesh.id}/brief").json()
    assert "last recorded on 5 Nov 2024" in b["flags"][0]["text"]
    doctor.post(f"/api/patients/{ramesh.id}/facts/check", json={"ids": b["medicines"][0]["ids"], "action": "confirm"})
    assert doctor.get(f"/api/patients/{ramesh.id}/brief").json()["flags"] == []


def test_paper_with_another_name_is_held_back(ramesh):
    doc = upload(ramesh, RX.replace("Ramesh Kumar", "Suresh Babu"))
    assert doc["status"] == "wrong_name" and doc["facts"] == []
    ramesh.post(f"/api/documents/{doc['id']}/read-again?mine=true")
    assert len(ramesh.get(f"/api/documents/{doc['id']}").json()["facts"]) == 3


def test_files(ramesh):
    assert upload(ramesh, b"\x89PNG\r\n\x1a\n123")["status"] == "needs_typing"
    bad = ramesh.post("/api/patients/me/documents", files={"file": ("x.pdf", b"\x00\x01\x02")})
    assert bad.status_code == 415
    page = upload(ramesh, b"<script>alert(1)</script>", name="x.html")
    assert ramesh.get(f"/api/documents/{page['id']}/file").headers["content-type"].startswith("text/plain")


def test_a_slot_is_booked_once(ramesh, doctor):
    other = person("patient", "Lakshmi Devi", "l@example.com")
    assert book(ramesh, doctor, share=False).status_code == 200
    assert book(other, doctor, share=False).status_code == 409


def test_ask_shows_sources_or_says_no(ramesh):
    upload(ramesh)
    r = ramesh.post("/api/patients/me/ask", json={"question": "Which allergies do I have?"}).json()
    assert r["found"] and r["facts"][0]["name"] == "Penicillin"
    assert not ramesh.post("/api/patients/me/ask", json={"question": "Who is my dentist?"}).json()["found"]


def test_login(ramesh):
    c = TestClient(app)
    assert c.get("/api/me").status_code == 401
    assert c.post("/api/auth/login", json={"email": "r@example.com", "password": "wrong"}).status_code == 401
    token = c.post("/api/auth/login", json={"email": "r@example.com", "password": "long-enough", "client": "mobile"}).json()["token"]
    c2 = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    assert c2.get("/api/me").json()["name"] == "Ramesh Kumar"
    c2.post("/api/auth/logout")
    assert c2.get("/api/me").status_code == 401


def test_reader_and_allergy_rules():
    r = read_simple("Clinic\nAllergies: No known allergies\nHbA1c: 7.4 %\n1. Cap. Amoxicillin 250 mg thrice a day for 5 days")
    assert [(f.type, f.name) for f in r.facts] == [("lab", "HbA1c"), ("medicine", "Amoxicillin")]
    assert r.facts[1].duration_days == 5 and r.facts[1].frequency == "thrice a day"
    assert allergy_match("Penicillin", "Tab. Augmentin 625 mg") and not allergy_match("Penicillin", "Metformin")
