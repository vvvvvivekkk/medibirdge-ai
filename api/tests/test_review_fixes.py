# One test for each problem the security review found, so that none of them can come back.
from concurrent.futures import ThreadPoolExecutor

from test_flow import RX, book, clean, doctor, person, ramesh, upload  # noqa: F401

from app.models import AccessLog, AccessRequest, SessionLocal


def brief(c, pid="me"):
    return c.get(f"/api/patients/{pid}/brief")


def health_id(c):
    return c.get("/api/me").json()["health_id"]


def ask(d, patient):
    return d.post("/api/hospital/requests", json={"patient": patient, "doctor_id": d.id})


def stop_metformin(ramesh, doctor):
    upload(ramesh)
    book(ramesh, doctor, share=True)
    ids = brief(doctor, ramesh.id).json()["medicines"][0]["ids"]
    assert doctor.post(f"/api/patients/{ramesh.id}/visits", json={"complaint": "Review", "stop_ids": ids}).status_code == 200
    assert brief(doctor, ramesh.id).json()["medicines"] == []
    return ids


def test_a_misread_number_of_days_does_not_break_the_record(ramesh, doctor):
    upload(ramesh, RX.replace("twice a day", "twice a day for 99999999 days"))
    book(ramesh, doctor, share=True)
    assert brief(ramesh).status_code == 200
    assert [m["name"] for m in brief(ramesh).json()["medicines"]] == ["Metformin"]
    assert ramesh.get("/api/care/medicines").status_code == 200
    assert doctor.get("/api/appointments").status_code == 200


def test_correcting_a_stopped_medicine_keeps_it_stopped(ramesh, doctor):
    ids = stop_metformin(ramesh, doctor)
    r = doctor.post(f"/api/patients/{ramesh.id}/facts/check", json={"ids": ids, "action": "correct", "name": "Metformin SR"})
    assert r.status_code == 200
    assert brief(doctor, ramesh.id).json()["medicines"] == []
    assert ramesh.get("/api/care/medicines").json() == []


def test_a_correction_keeps_the_dose_and_takes_one_fact_only(ramesh, doctor):
    upload(ramesh)
    book(ramesh, doctor, share=True)
    b = brief(doctor, ramesh.id).json()
    url = f"/api/patients/{ramesh.id}/facts/check"
    both = b["allergies"][0]["ids"] + b["conditions"][0]["ids"]
    assert doctor.post(url, json={"ids": both, "action": "correct", "name": "Sulfa"}).status_code == 422
    assert doctor.post(url, json={"ids": b["medicines"][0]["ids"], "action": "correct", "name": "Metformin SR"}).status_code == 200
    med = brief(doctor, ramesh.id).json()["medicines"][0]
    assert med["name"] == "Metformin SR" and med["detail"]["dose"] == "500 mg" and med["detail"]["frequency"]
    assert len(brief(doctor, ramesh.id).json()["conditions"]) == 1


def test_an_old_paper_without_a_date_cannot_bring_a_stopped_medicine_back(ramesh, doctor):
    stop_metformin(ramesh, doctor)
    upload(ramesh, RX.replace("Date: 05/11/2026\n", ""), name="old.txt")
    assert brief(doctor, ramesh.id).json()["medicines"] == []


def test_the_answer_does_not_show_who_has_an_account(ramesh, doctor):
    answers = []
    for typed in (health_id(ramesh), "999999999999"):
        first = ask(doctor, typed).json()["id"]
        ask(doctor, typed)
        r = doctor.post(f"/api/hospital/requests/{first}/otp", json={"otp": "000000"})
        answers.append((r.status_code, r.json()["detail"]))
    assert answers[0] == answers[1] and answers[0][0] == 410


def test_wrong_otps_are_counted_per_patient_and_every_request_is_logged(ramesh, doctor):
    codes = []
    for _ in range(4):
        rid = ask(doctor, health_id(ramesh)).json()["id"]
        with SessionLocal() as db:
            real = db.get(AccessRequest, rid).otp
        wrong = "111111" if real != "111111" else "222222"
        codes += [doctor.post(f"/api/hospital/requests/{rid}/otp", json={"otp": wrong}).status_code for _ in range(4)]
    assert 429 in codes and codes.count(400) <= 10
    with SessionLocal() as db:
        actions = [a.action for a in db.query(AccessLog).filter(AccessLog.patient_id == ramesh.id)]
    assert actions.count("Asked to open the record") == 4 and "Typed a wrong OTP" in actions


def test_guesses_sent_together_cannot_share_a_try(ramesh, doctor):
    rid = ask(doctor, health_id(ramesh)).json()["id"]
    with SessionLocal() as db:
        real = db.get(AccessRequest, rid).otp
    wrong = "111111" if real != "111111" else "222222"
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: doctor.post(f"/api/hospital/requests/{rid}/otp", json={"otp": wrong}), range(8)))
    with SessionLocal() as db:
        assert db.get(AccessRequest, rid).wrong_tries >= 5
    # After five wrong tries even the right OTP is refused.
    assert doctor.post(f"/api/hospital/requests/{rid}/otp", json={"otp": real}).status_code in (410, 429)


def test_a_doctor_opening_the_file_is_logged(ramesh, doctor):
    doc = upload(ramesh)
    book(ramesh, doctor, share=True)
    assert doctor.get(f"/api/documents/{doc['id']}/file").status_code == 200
    assert any("Opened the document" in row["action"] for row in ramesh.get("/api/access-log").json())


def test_saving_one_profile_field_keeps_the_others(ramesh):
    ramesh.patch("/api/me", json={"phone": "9876543210", "dob": "1970-01-01"})
    me = ramesh.patch("/api/me", json={"food": "eggs"}).json()
    assert me["phone"] == "9876543210" and me["dob"] == "1970-01-01" and me["food"] == "eggs"


def test_a_time_written_short_still_makes_a_calendar_file(ramesh, doctor):
    upload(ramesh)
    book(ramesh, doctor, share=True)
    ids = brief(doctor, ramesh.id).json()["medicines"][0]["ids"]
    doctor.post(f"/api/patients/{ramesh.id}/facts/check", json={"ids": ids, "action": "confirm"})
    fact = ramesh.get("/api/care/medicines").json()[0]["fact_id"]
    assert ramesh.put("/api/care/reminders", json={"fact_id": fact, "times": ["8:00"]}).status_code == 200
    assert ramesh.get("/api/care/reminders.ics").status_code == 200


def test_a_paper_for_a_relative_with_the_same_surname_is_held(ramesh):
    doc = upload(ramesh, RX.replace("Ramesh Kumar", "Suresh Kumar"))
    assert doc["status"] == "wrong_name" and doc["facts"] == []
    assert upload(ramesh, RX.replace("Ramesh Kumar", "Mr. Ramesh K"), name="b.txt")["status"] == "read"


def test_names_with_initials_and_extra_words_on_the_line(ramesh):
    own = RX.replace("Patient: Ramesh Kumar", "Name: Mr. R. Kumar     Age/Sex: 58/M")
    assert upload(ramesh, own)["status"] == "read"
    assert upload(ramesh, RX.replace("Ramesh Kumar", "Mrs. L. Kumar"), name="c.txt")["status"] == "wrong_name"


def test_age_and_weight_are_not_test_results(ramesh):
    doc = upload(ramesh, RX + "Age: 55 Y\nWeight: 74 kg\nHbA1c: 7.4 %\nTab. Amoxicillin 250 mg thrice a day x 5 days\n")
    labs = [f["name"] for f in doc["facts"] if f["type"] == "lab"]
    assert labs == ["HbA1c"]
    assert [f["detail"].get("duration_days") for f in doc["facts"] if f["name"] == "Amoxicillin"] == [5]
