# test_flow sets the environment (temporary data folder, AI off) before the app is imported, so it comes first.
# Importing its fixtures here gives this file the same empty database before every test.
from test_flow import RX, book, clean, doctor, person, ramesh, upload  # noqa: F401

from datetime import timedelta

from fastapi.testclient import TestClient

from app import coverage
from app.clinical import today
from app.main import app
from app.models import AccessRequest, SessionLocal, User

POLICY = """Sample Health Insurance (imaginary)

1. Room rent
Room rent is covered up to a single private room.

2. Cataract
Cataract surgery is covered after a waiting period of 24 months.

3. Exclusions
The policy does not pay for cosmetic treatment or spectacles.
"""
DEFAULT = {"days": [0, 1, 2, 3, 4, 5], "start": "10:00", "end": "17:00", "slot_minutes": 30,
           "break_start": "13:00", "break_end": "14:00"}


def next_day(weekday):
    """The next date, after today, that falls on this weekday (0 = Monday)."""
    day = today() + timedelta(days=1)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day.isoformat()


def set_dob(c, dob):
    with SessionLocal() as db:
        db.get(User, c.id).dob = dob
        db.commit()


def years_ago(n):
    return today().replace(year=today().year - n, day=1).isoformat()


def add_policy(c, text=POLICY, name="policy.txt"):
    return c.post("/api/insurance/policies", files={"file": (name, text if isinstance(text, bytes) else text.encode())})


# ---------- doctor timings ----------
def test_schedule_changes_slots_and_booking(ramesh, doctor):
    assert doctor.get("/api/doctor/schedule").json() == DEFAULT
    monday, sunday = next_day(0), next_day(6)
    url = f"/api/doctors/{doctor.id}/slots"
    old = ramesh.get(url, params={"day": monday}).json()
    assert old[0] == "10:00" and old[-1] == "16:30" and "13:00" not in old and len(old) == 12
    assert ramesh.get(url, params={"day": sunday}).json() == []
    booked = ramesh.post("/api/appointments", json={"doctor_id": doctor.id, "starts_at": f"{monday}T16:30", "reason": "", "share": False})
    assert booked.status_code == 200

    new = {"days": [6, 0], "start": "09:00", "end": "11:00", "slot_minutes": 45, "break_start": "", "break_end": ""}
    r = doctor.put("/api/doctor/schedule", json=new)
    assert r.status_code == 200 and r.json() == new | {"days": [0, 6]}
    assert doctor.get("/api/doctor/schedule").json() == new | {"days": [0, 6]}
    assert ramesh.get(url, params={"day": monday}).json() == ["09:00", "09:45"]  # 10:30 would end after closing
    assert ramesh.get(url, params={"day": sunday}).json() == ["09:00", "09:45"]
    assert ramesh.get(url, params={"day": next_day(2)}).json() == []

    def try_book(when):
        return ramesh.post("/api/appointments", json={"doctor_id": doctor.id, "starts_at": when, "reason": "", "share": False}).status_code
    assert try_book(f"{monday}T10:00") == 409      # was a slot before the change
    assert try_book(f"{next_day(2)}T09:00") == 409  # not a working day now
    assert try_book(f"{sunday}T09:45") == 200
    # The booking made before the change is still there.
    assert f"{monday}T16:30" in [a["starts_at"] for a in ramesh.get("/api/appointments").json()]


def test_invalid_schedule_is_rejected(ramesh, doctor):
    for change in ({"start": "17:00", "end": "10:00"}, {"start": "10:00", "end": "10:00"}, {"slot_minutes": 25},
                   {"break_start": "14:00", "break_end": "13:00"}, {"break_start": "13:00", "break_end": ""},
                   {"break_start": "08:00", "break_end": "09:00"}, {"days": []}, {"days": [7]}, {"days": [1, 1]},
                   {"start": "25:00"}, {"start": "ten"}, {"start": "10:00", "end": "10:20", "break_start": "", "break_end": ""}):
        r = doctor.put("/api/doctor/schedule", json=DEFAULT | change)
        assert r.status_code == 422 and isinstance(r.json()["detail"], str), change
    assert doctor.get("/api/doctor/schedule").json() == DEFAULT
    # Timings belong to approved doctors only.
    waiting = person("doctor", "Dr. Nobody", "n@example.com", approve=False)
    for c in (ramesh, waiting):
        assert c.get("/api/doctor/schedule").status_code == 403
        assert c.put("/api/doctor/schedule", json=DEFAULT).status_code == 403


def test_walk_in_with_otp_ignores_the_schedule(ramesh, doctor):
    closed = {"days": [(today().weekday() + 1) % 7], "start": "03:00", "end": "03:30", "slot_minutes": 30, "break_start": "", "break_end": ""}
    assert doctor.put("/api/doctor/schedule", json=closed).status_code == 200
    rid = doctor.post("/api/hospital/requests", json={"patient": ramesh.get("/api/me").json()["health_id"], "doctor_id": doctor.id}).json()["id"]
    otp = ramesh.get("/api/requests").json()[0]["otp"]
    assert doctor.post(f"/api/hospital/requests/{rid}/otp", json={"otp": otp}).status_code == 200
    assert doctor.get(f"/api/patients/{ramesh.id}/brief").status_code == 200


# ---------- medicine history ----------
def test_history_counts(ramesh, doctor):
    assert ramesh.get("/api/care/history").json() == [
        {"day": (today() - timedelta(days=n)).isoformat(), "due": 0, "taken": 0, "skipped": 0} for n in range(6, -1, -1)]
    upload(ramesh)
    book(ramesh, doctor, share=True)
    m = ramesh.get("/api/care/medicines").json()[0]
    doctor.post(f"/api/patients/{ramesh.id}/facts/check", json={"ids": [m["fact_id"]], "action": "confirm"})
    ramesh.put("/api/care/reminders", json={"fact_id": m["fact_id"], "times": ["08:00", "14:00", "20:00"]})
    rid = ramesh.get("/api/care/medicines").json()[0]["reminder"]["id"]
    ramesh.post(f"/api/care/reminders/{rid}/dose", json={"time": "08:00", "status": "taken"})
    ramesh.post(f"/api/care/reminders/{rid}/dose", json={"time": "14:00", "status": "skipped"})
    days = ramesh.get("/api/care/history", params={"days": 3}).json()
    assert [d["day"] for d in days] == [(today() - timedelta(days=n)).isoformat() for n in (2, 1, 0)]
    assert days[-1] == {"day": today().isoformat(), "due": 3, "taken": 1, "skipped": 1}
    assert days[0]["due"] == 3 and days[0]["taken"] == 0
    assert len(ramesh.get("/api/care/history", params={"days": 30}).json()) == 30
    for bad in (0, 31):
        assert ramesh.get("/api/care/history", params={"days": bad}).status_code == 422
    # Another patient sees only their own, empty, history.
    other = person("patient", "Lakshmi Devi", "l@example.com")
    assert all(d["due"] == d["taken"] == 0 for d in other.get("/api/care/history").json())


# ---------- my data ----------
def test_export_has_everything_but_no_secrets(ramesh, doctor):
    upload(ramesh)
    book(ramesh, doctor, share=True)
    ids = doctor.get(f"/api/patients/{ramesh.id}/brief").json()["allergies"][0]["ids"]
    doctor.post(f"/api/patients/{ramesh.id}/facts/check", json={"ids": ids, "action": "reject"})
    ids = doctor.get(f"/api/patients/{ramesh.id}/brief").json()["conditions"][0]["ids"]
    doctor.post(f"/api/patients/{ramesh.id}/facts/check", json={"ids": ids, "action": "correct", "name": "Diabetes type 2"})
    # An OTP is waiting while the file is made. It must not be in it.
    doctor.post("/api/hospital/requests", json={"patient": ramesh.get("/api/me").json()["health_id"], "doctor_id": doctor.id})
    token = ramesh.post("/api/auth/login", json={"email": "r@example.com", "password": "long-enough", "client": "mobile"}).json()["token"]
    with SessionLocal() as db:
        secrets = [db.get(User, ramesh.id).password_hash, db.query(AccessRequest).one().otp, token, ramesh.cookies["mb_session"]]

    r = ramesh.get("/api/me/export")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/json")
    assert r.headers["content-disposition"] == 'attachment; filename="medibridge-my-data.json"'
    for secret in secrets:
        assert secret not in r.text
    assert "password" not in r.text and "token" not in r.text and "otp" not in r.text.lower()
    data = r.json()
    assert {"profile", "facts", "documents", "visits", "appointments", "permissions", "reminders", "access_log"} <= set(data)
    assert data["profile"]["name"] == "Ramesh Kumar" and data["profile"]["health_id"]
    trust = {(f["name"], f["trust"]) for f in data["facts"]}
    assert {("Penicillin", "rejected"), ("Type 2 diabetes", "superseded"), ("Diabetes type 2", "verified")} <= trust
    assert all(f["source"]["kind"] == "document" for f in data["facts"]), [(f["name"], f["source"]) for f in data["facts"]]
    assert data["documents"][0]["title"] == "rx" and "file_name" not in data["documents"][0]
    assert data["appointments"][0]["doctor"] == "Dr. Rao" and data["permissions"][0]["doctor"] == "Dr. Rao"
    assert "Opened the summary" in [x["action"] for x in data["access_log"]]


# ---------- coverage help ----------
def test_schemes_follow_the_age_in_the_profile(ramesh):
    def card(dob, body=None):
        set_dob(ramesh, dob)
        r = ramesh.post("/api/schemes/check", json=body if body is not None else {"state": "Telangana", "govt_employee": False})
        assert r.status_code == 200 and r.json()["checked_on"] == today().isoformat()
        assert r.json()["note"] == "We cannot confirm eligibility. Only the official check can."
        for item in r.json()["items"]:
            assert set(item) == {"id", "name", "fits", "why", "how_to_check", "url"} and item["fits"] in ("likely", "check", "no")
        return {i["id"]: i for i in r.json()["items"]}

    old = card(years_ago(72))
    assert old["vay-vandana"]["fits"] == "likely" and old["vay-vandana"]["url"] == "https://beneficiary.nha.gov.in"
    assert old["pmjay"]["fits"] == "check" and "govt-employee" not in old
    young = card(years_ago(40))
    assert young["vay-vandana"]["fits"] == "no" and "40" in young["vay-vandana"]["why"]
    missing = card("", body={})
    assert missing["vay-vandana"]["fits"] == "check" and "date of birth" in missing["vay-vandana"]["why"]
    assert card("", body={"govt_employee": True})["govt-employee"]["fits"] == "check"
    assert ramesh.post("/api/schemes/check").status_code == 200  # the body is optional


def test_insurance_search_answers_with_real_quotes(ramesh):
    assert ramesh.get("/api/insurance/policies").json() == []
    r = add_policy(ramesh)
    assert r.status_code == 200 and r.json()["status"] == "ready"
    pid = r.json()["id"]
    listed = ramesh.get("/api/insurance/policies").json()
    assert [(p["id"], p["title"], p["status"]) for p in listed] == [(pid, "policy", "ready")] and listed[0]["uploaded_at"].endswith("Z")

    a = ramesh.post("/api/insurance/ask", json={"policy_id": pid, "question": "Is cataract surgery covered?"}).json()
    assert a["found"] and a["by"] == "search" and "not an interpretation" in a["answer"]
    assert "Cataract surgery is covered after a waiting period of 24 months." in a["quotes"][0]
    assert 1 <= len(a["quotes"]) <= 3
    for quote in a["quotes"]:
        assert quote in POLICY and len(quote) <= 400
    assert a["answer"].endswith("The insurer decides the claim.")

    # "covered" is in every clause. It must not turn a question about something else into a match.
    assert not ramesh.post("/api/insurance/ask", json={"policy_id": pid, "question": "Is dialysis covered?"}).json()["found"]
    none = ramesh.post("/api/insurance/ask", json={"policy_id": pid, "question": "Dental implants abroad?"}).json()
    assert none == {"found": False, "answer": none["answer"], "quotes": [], "by": "search"}
    assert none["answer"].endswith("The insurer decides the claim.")
    assert ramesh.post("/api/insurance/ask", json={"policy_id": pid, "question": " "}).status_code == 422
    # A policy never becomes part of the medical record.
    assert ramesh.get("/api/patients/me/brief").json()["total"] == 0 and ramesh.get("/api/patients/me/timeline").json() == []

    assert ramesh.delete(f"/api/insurance/policies/{pid}").json() == {"ok": True}
    assert ramesh.get("/api/insurance/policies").json() == []
    assert ramesh.post("/api/insurance/ask", json={"policy_id": pid, "question": "cataract"}).status_code == 404


def test_insurance_files(ramesh):
    assert add_policy(ramesh, b"\x89PNG\r\n\x1a\n123", "p.png").status_code == 415  # photos are not accepted here
    assert add_policy(ramesh, b"\x00\x01\x02", "p.pdf").status_code == 415
    assert add_policy(ramesh, b"", "p.txt").status_code == 422
    r = ramesh.post("/api/insurance/policies", files={"file": ("p.pdf", b"%PDF-1.4 not really a pdf")}, data={"title": "My cover"})
    assert r.json()["status"] == "unreadable"
    assert ramesh.get("/api/insurance/policies").json()[0]["title"] == "My cover"
    a = ramesh.post("/api/insurance/ask", json={"policy_id": r.json()["id"], "question": "Is cataract covered?"}).json()
    assert not a["found"] and a["quotes"] == []


def test_long_passages_are_cut_and_still_exact():
    text = "Clause one. " + "The cataract limit applies to each eye in a policy year. " * 20
    quotes = coverage.search_policy(text, "cataract limit")
    assert quotes and all(len(q) <= 400 and q in text for q in quotes)


def test_another_patient_cannot_touch_a_policy(ramesh):
    pid = add_policy(ramesh).json()["id"]
    other = person("patient", "Lakshmi Devi", "l@example.com")
    assert other.get("/api/insurance/policies").json() == []
    assert other.post("/api/insurance/ask", json={"policy_id": pid, "question": "Is cataract covered?"}).status_code == 404
    assert other.delete(f"/api/insurance/policies/{pid}").status_code == 404
    assert "insurance_policies" in other.get("/api/me/export").json() and other.get("/api/me/export").json()["insurance_policies"] == []
    assert len(ramesh.get("/api/insurance/policies").json()) == 1


def test_hospital_accounts_cannot_use_patient_only_endpoints(ramesh, doctor):
    pid = add_policy(ramesh).json()["id"]
    book(ramesh, doctor, share=True)  # even with permission to open the record
    assert doctor.get("/api/care/history").status_code == 403
    assert doctor.get("/api/me/export").status_code == 403
    assert doctor.post("/api/schemes/check", json={}).status_code == 403
    assert doctor.get("/api/insurance/policies").status_code == 403
    assert add_policy(doctor).status_code == 403
    assert doctor.post("/api/insurance/ask", json={"policy_id": pid, "question": "Is cataract covered?"}).status_code == 403
    assert doctor.delete(f"/api/insurance/policies/{pid}").status_code == 403
    nobody = TestClient(app)
    for path in ("care/history", "me/export", "insurance/policies", "doctor/schedule"):
        assert nobody.get(f"/api/{path}").status_code == 401, path


# ---------- the Android app ----------
def test_cors_lets_the_app_in_and_nobody_else():
    c = TestClient(app)
    ask = {"Access-Control-Request-Method": "PUT", "Access-Control-Request-Headers": "authorization,content-type"}
    for origin in ("https://localhost", "capacitor://localhost", "http://localhost"):
        ok = c.options("/api/doctor/schedule", headers={"Origin": origin} | ask)
        assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == origin
        assert "PUT" in ok.headers["access-control-allow-methods"] and "DELETE" in ok.headers["access-control-allow-methods"]
        assert "access-control-allow-credentials" not in ok.headers  # cookies are for the website only
    bad = c.options("/api/doctor/schedule", headers={"Origin": "https://evil.example"} | ask)
    assert bad.status_code == 400 and "access-control-allow-origin" not in bad.headers
    # A normal request: the browser lets the page read the answer only when the origin is allowed.
    assert c.get("/api/me", headers={"Origin": "https://localhost"}).headers["access-control-allow-origin"] == "https://localhost"
    assert "access-control-allow-origin" not in c.get("/api/me", headers={"Origin": "https://evil.example"}).headers


def test_bearer_token_works_for_files_and_new_endpoints(ramesh, doctor):
    doc = upload(ramesh)
    r = TestClient(app).post("/api/auth/login", json={"email": "r@example.com", "password": "long-enough", "client": "mobile"})
    assert set(r.json()) == {"user", "token"} and "set-cookie" not in r.headers
    phone = TestClient(app, headers={"Authorization": f"Bearer {r.json()['token']}"})
    f = phone.get(f"/api/documents/{doc['id']}/file")
    assert f.status_code == 200 and "Metformin" in f.text
    assert phone.get("/api/me/export").status_code == 200 and len(phone.get("/api/care/history").json()) == 7
    assert add_policy(phone).status_code == 200
    # The calendar file: 404 until a reminder is set, never 401.
    assert phone.get("/api/care/reminders.ics").status_code == 404
    book(ramesh, doctor, share=True)
    m = phone.get("/api/care/medicines").json()[0]
    doctor.post(f"/api/patients/{ramesh.id}/facts/check", json={"ids": [m["fact_id"]], "action": "confirm"})
    phone.put("/api/care/reminders", json={"fact_id": m["fact_id"], "times": ["08:00"]})
    assert "BEGIN:VCALENDAR" in phone.get("/api/care/reminders.ics").text
    assert TestClient(app, headers={"Authorization": "Bearer wrong"}).get(f"/api/documents/{doc['id']}/file").status_code == 401
    reg = TestClient(app).post("/api/auth/register", json={"role": "patient", "name": "New Person", "email": "n@example.com",
                                                          "password": "long-enough", "client": "mobile"})
    assert set(reg.json()) == {"user", "token"}


def test_ai_answers_are_kept_only_with_quotes_from_the_policy(monkeypatch):
    """The real AI is not called here. A stand-in gives answers, and the check on its quotes is what is tested."""
    class Stub:
        def __init__(self, **reply):
            self.stop_reason, self.parsed_output = "end_turn", coverage.PolicyAnswer(**reply)
            self.messages = self

        def parse(self, **sent):
            assert "<policy>" in sent["messages"][0]["content"] and sent["output_format"] is coverage.PolicyAnswer
            return self

    def answer(**reply):
        monkeypatch.setattr(coverage.ai, "_client", lambda: Stub(**reply))
        return coverage.ask_policy(POLICY, "Is cataract surgery covered?")

    monkeypatch.setattr(coverage.ai, "ENABLED", True)
    good = answer(found=True, answer="Yes, after 24 months.", quotes=["covered after a  waiting\nperiod of 24 months", "Claims are always paid."])
    assert good == {"found": True, "answer": "Yes, after 24 months. The insurer decides the claim.",
                    "quotes": ["covered after a  waiting\nperiod of 24 months"], "by": "ai"}
    for reply in (dict(found=True, answer="Yes, fully.", quotes=["Cataract is fully covered from day one."]),
                  dict(found=True, answer="Yes.", quotes=[]), dict(found=True, answer="Yes.", quotes=["a"]),
                  dict(found=False, answer="Not in the policy.", quotes=["Room rent is covered up to a single private room."])):
        bad = answer(**reply)
        assert not bad["found"] and bad["quotes"] == [] and "Yes" not in bad["answer"] and bad["by"] == "ai"
