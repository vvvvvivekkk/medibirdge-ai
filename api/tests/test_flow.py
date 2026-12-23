import os
import tempfile

os.environ["MEDIBRIDGE_DATA"] = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""

from datetime import timedelta  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import security  # noqa: E402
from app.ai import read_simple  # noqa: E402
from app.clinical import allergy_match, today  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, Consent, SessionLocal, User, engine, now  # noqa: E402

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
    day = (today() + timedelta(days=1)).isoformat()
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


def test_share_code_works_once_and_guessing_is_limited(ramesh, doctor):
    code = ramesh.post("/api/share-codes").json()["code"]
    assert doctor.post("/api/share-codes/redeem", json={"code": code}).json()["patient_id"] == ramesh.id
    assert doctor.get(f"/api/patients/{ramesh.id}/brief").status_code == 200
    answers = [doctor.post("/api/share-codes/redeem", json={"code": code}).status_code for _ in range(5)]
    assert answers == [404, 404, 404, 404, 429]


def test_unapproved_doctor_can_do_nothing(ramesh):
    fake = person("doctor", "Dr. Nobody", "n@example.com", approve=False)
    code = ramesh.post("/api/share-codes").json()["code"]
    assert fake.post("/api/share-codes/redeem", json={"code": code}).status_code == 403
    assert fake.get("/api/appointments").status_code == 403
    assert ramesh.get("/api/doctors").json() == []
    assert book(ramesh, fake, share=True).status_code == 404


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
