"""The API. The website and the Android app both talk to these addresses."""
import logging
import re
import secrets
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, update
from starlette.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import ai, care, coverage
from .clinical import IST, LIVE, allergy_match, build_brief, clean_name, fact_out, today
from .config import APP_ORIGINS, COOKIE_SECURE, FILES_DIR, MAX_UPLOAD, WEB_DIST
from .models import (AccessLog, Appointment, Consent, Document, Fact, DoseLog, Policy, Reminder, Schedule,
                     SessionLocal, AccessRequest, User, Visit, now, prepare_database)
from .security import (DUMMY_HASH, SESSION_HOURS, active_consent, check_password, current_user, doctor_only,
                       end_session, get_db, hash_password, hospital_only, limit, log, open_record, patient_only,
                       read_token, start_session)

logger = logging.getLogger("medibridge")
prepare_database()
app = FastAPI(title="MediBridge AI")


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


# The Android app runs on another address and sends a token, never the cookie, so credentials stay off.
app.add_middleware(CORSMiddleware, allow_origins=APP_ORIGINS, allow_credentials=False,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Authorization", "Content-Type"], expose_headers=["Content-Disposition"])


def utc(d: datetime) -> str:
    return d.isoformat(timespec="seconds") + "Z"


def valid_date(value: str) -> str:
    """Dates are stored one way only (2026-03-01), because they are sorted and compared as text."""
    return date.fromisoformat(value).isoformat() if value else value


# =====================================================================
# Accounts
# =====================================================================
def clean_phone(value: str) -> str:
    digits = "".join(c for c in value if c.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if digits and len(digits) != 10:
        raise ValueError("Write a 10-digit phone number.")
    return digits


class RegisterIn(BaseModel):
    role: Literal["patient", "doctor", "staff"]
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)
    password: str = Field(min_length=8, max_length=200)
    phone: str = ""
    dob: str = ""
    sex: str = Field("", max_length=20)
    speciality: str = Field("", max_length=120)
    hospital: str = Field("", max_length=160)
    reg_no: str = Field("", max_length=60)
    client: Literal["web", "mobile"] = "web"
    _dob = field_validator("dob")(valid_date)
    _phone = field_validator("phone")(clean_phone)


class LoginIn(BaseModel):
    email: str
    password: str
    client: Literal["web", "mobile"] = "web"


class ProfileIn(BaseModel):
    phone: str = ""
    food: Literal["", "vegetarian", "eggs", "non-vegetarian"] = ""
    dob: str = ""
    sex: str = Field("", max_length=20)
    blood_group: str = Field("", max_length=5)
    emergency_contact: str = Field("", max_length=120)
    _dob = field_validator("dob")(valid_date)
    _phone = field_validator("phone")(clean_phone)


def phone_is_free(db: Session, phone: str, user_id: int = 0) -> None:
    if phone and db.scalars(select(User).where(User.phone == phone, User.role == "patient", User.id != user_id)).first():
        raise HTTPException(409, "This phone number is already used by another account.")


def new_health_id(db: Session) -> str:
    while True:
        number = str(secrets.randbelow(9 * 10**11) + 10**11)
        if not db.scalars(select(User).where(User.health_id == number)).first():
            return number


def user_out(u: User) -> dict:
    out = {"id": u.id, "role": u.role, "name": u.name, "email": u.email, "ai": ai.ENABLED}
    if u.role != "patient":
        return out | {"speciality": u.speciality, "hospital": u.hospital, "approved": u.approved}
    return out | {"health_id": u.health_id, "phone": u.phone, "food": u.food, "dob": u.dob, "sex": u.sex, "blood_group": u.blood_group, "emergency_contact": u.emergency_contact}


def logged_in(db: Session, user: User, client: str, response: Response) -> dict:
    token = start_session(db, user)
    if client == "mobile":
        return {"user": user_out(user), "token": token}
    response.set_cookie("mb_session", token, httponly=True, samesite="lax", secure=COOKIE_SECURE,
                        max_age=SESSION_HOURS * 3600)
    return {"user": user_out(user)}


@app.post("/api/auth/register")
def register(body: RegisterIn, response: Response, db: Session = Depends(get_db)):
    if body.role == "doctor" and not (body.reg_no.strip() and body.hospital.strip() and body.speciality.strip()):
        raise HTTPException(422, "Doctors must give a speciality, hospital and registration number.")
    if body.role == "staff" and not body.hospital.strip():
        raise HTTPException(422, "Write the name of your hospital.")
    if body.role == "patient":
        phone_is_free(db, body.phone)
    user = User(password_hash=hash_password(body.password), email=body.email.lower(), approved=False,
                health_id=new_health_id(db) if body.role == "patient" else "",
                **body.model_dump(exclude={"password", "email", "client"}))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "An account with this email already exists. Log in instead.")
    return logged_in(db, user, body.client, response)


@app.post("/api/auth/login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower().strip()
    limit(f"login:{email}", 8, 600)
    user = db.scalars(select(User).where(User.email == email)).first()
    if not check_password(body.password, user.password_hash if user else DUMMY_HASH) or not user:
        raise HTTPException(401, "Wrong email or password.")
    return logged_in(db, user, body.client, response)


@app.post("/api/auth/logout")
def logout(response: Response, token: str = Depends(read_token), db: Session = Depends(get_db)):
    if token:
        end_session(db, token)
    response.delete_cookie("mb_session")
    return {"ok": True}


@app.get("/api/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role == "patient" and not user.health_id:  # account made before health IDs existed
        user = db.get(User, user.id)
        user.health_id = new_health_id(db)
        db.commit()
    return user_out(user)


@app.patch("/api/me")
def update_me(body: ProfileIn, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    user = db.get(User, user.id)
    sent = body.model_dump(exclude_unset=True)  # a field that was not sent is left alone
    if "phone" in sent:
        phone_is_free(db, body.phone, user.id)
    for key, value in sent.items():
        setattr(user, key, value)
    db.commit()
    return user_out(user)


# =====================================================================
# The medical record
# =====================================================================
def live_facts(db: Session, patient_id: int) -> list[Fact]:
    return list(db.scalars(select(Fact).where(Fact.patient_id == patient_id, Fact.trust.in_(LIVE))))


@app.get("/api/patients/{pid}/brief")
def brief(pid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    patient = open_record(db, user, pid)
    out = build_brief(patient, live_facts(db, patient.id))
    if user.role == "doctor":
        out["access_until"] = utc(active_consent(db, patient.id, user.id).expires_at)
        log(db, patient.id, user, "Opened the summary")
        db.commit()
    return out


@app.get("/api/patients/{pid}/timeline")
def timeline(pid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    patient = open_record(db, user, pid)
    facts = db.scalars(select(Fact).where(Fact.patient_id == patient.id, Fact.trust.in_(LIVE))).all()
    items = []
    for d in db.scalars(select(Document).where(Document.patient_id == patient.id)):
        items.append({"kind": "document", "id": d.id, "date": d.doc_date or utc(d.created_at)[:10], "title": d.title,
                      "subtitle": d.provider, "doc_kind": d.kind, "status": d.status,
                      "facts": [fact_out(f) for f in facts if f.document_id == d.id]})
    for v in db.scalars(select(Visit).where(Visit.patient_id == patient.id)):
        items.append({"kind": "visit", "id": v.id, "date": v.date, "title": f"Visit with {v.doctor.name}",
                      "subtitle": v.doctor.hospital, "complaint": v.complaint, "notes": v.notes, "diet": v.diet,
                      "facts": [fact_out(f) for f in facts if f.visit_id == v.id]})
    told = [fact_out(f) for f in facts if not f.document_id and not f.visit_id]
    for f in told:
        items.append({"kind": "told", "id": f["id"], "date": f["date"], "title": "Told by the patient",
                      "subtitle": "", "facts": [f]})
    if user.role == "doctor":
        log(db, patient.id, user, "Opened the full history")
        db.commit()
    return sorted(items, key=lambda i: (i["date"], i["kind"] == "visit", i["id"]), reverse=True)


# ---------- documents ----------
def sniff(data: bytes) -> str:
    """Look at the content, not the file name, to decide what a file is."""
    if data.startswith(b"%PDF"):
        return "application/pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    try:
        if b"\0" not in data:
            data.decode("utf-8")
            return "text/plain"
    except UnicodeDecodeError:
        pass
    raise HTTPException(415, "Please upload a PDF, JPG, PNG, WebP or text file.")


def same_person(a: str, b: str) -> bool:
    skip = {"mr", "mrs", "ms", "dr", "sri", "smt", "shri"}
    words = lambda n: [w for w in re.sub(r"[^a-z ]", " ", clean_name(n)).split() if w not in skip]
    one, two = sorted((words(a), words(b)), key=len)
    # Every word of the shorter name must be in the longer one. A single letter stands for a word that
    # starts with it: "R. Kumar" is Ramesh Kumar, but "Suresh Kumar" and "L. Kumar" are somebody else.
    fits = lambda w: w in two or (len(w) == 1 and any(x.startswith(w) for x in two)) or any(len(x) == 1 and w.startswith(x) for x in two)
    return any(len(w) > 1 for w in one) and all(fits(w) for w in one)


def read_in_background(doc_id: int) -> None:
    with SessionLocal() as db:
        doc = db.get(Document, doc_id)
        try:
            result = ai.read_document((FILES_DIR / doc.file_name).read_bytes(), doc.mime)
            if result is None:
                doc.status = "needs_typing"
                doc.note = "Saved, but photos and scans need the AI reader, which is not switched on. Type the details in by hand."
                db.commit()
                return
            doc.kind, doc.provider = result.kind, result.provider[:200]
            try:
                doc.doc_date = valid_date(result.doc_date)
            except ValueError:
                doc.doc_date = ""
            doc.name_on_document = result.patient_name[:120]
            if result.title:
                doc.title = result.title[:200]
            owner = db.get(User, doc.patient_id)
            if doc.name_on_document and not same_person(doc.name_on_document, owner.name):
                doc.note = (f"The name on this paper is {doc.name_on_document}. Check that it belongs to {owner.name}. "
                            "Nothing was added to the record.")
                doc.status = "wrong_name"
                db.commit()
                return
            save_facts(db, doc, result.facts)
            doc.status = "read"
            if not result.facts:
                doc.note = "No medical facts were found in this document."
        except Exception as e:
            logger.error("Reading document %s failed: %s", doc_id, type(e).__name__)  # never log the content
            db.rollback()
            doc = db.get(Document, doc_id)
            doc.status, doc.note = "failed", "This document could not be read. Try again, or type the details in by hand."
        db.commit()


def save_facts(db: Session, doc: Document, found: list[ai.FoundFact]) -> None:
    for f in found:
        try:
            when = valid_date(f.date)
        except ValueError:
            when = ""
        detail = {k: getattr(f, k) for k in ("dose", "frequency", "duration_days", "value", "unit") if getattr(f, k)}
        if not 0 < int(detail.get("duration_days") or 0) <= 3650:  # a misread number must not break the record
            detail.pop("duration_days", None)
        db.add(Fact(patient_id=doc.patient_id, type=f.type, name=f.name[:200], detail=detail, quote=f.quote[:500],
                    date=when or doc.doc_date, unclear=f.unclear, document_id=doc.id))


async def read_upload(file: UploadFile) -> tuple[bytes, str]:
    """The size and content checks every uploaded file goes through."""
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "This file is larger than 10 MB.")
    if not data:
        raise HTTPException(422, "This file is empty.")
    return data, sniff(data)


@app.post("/api/patients/{pid}/documents")
async def upload(pid: str, tasks: BackgroundTasks, file: UploadFile = File(...), title: str = Form(""),
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    patient = open_record(db, user, pid)
    data, mime = await read_upload(file)
    name = secrets.token_hex(16)
    (FILES_DIR / name).write_bytes(data)
    doc = Document(patient_id=patient.id, uploaded_by=user.id, mime=mime, file_name=name,
                   title=(title.strip() or (file.filename or "Document").rsplit(".", 1)[0])[:200])
    db.add(doc)
    log(db, patient.id, user, f"Added the document {doc.title}")
    db.commit()
    tasks.add_task(read_in_background, doc.id)
    return {"id": doc.id, "status": doc.status}


def get_document(db: Session, user: User, doc_id: int) -> Document:
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found.")
    open_record(db, user, doc.patient_id)
    return doc


@app.get("/api/documents/{doc_id}")
def document(doc_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = get_document(db, user, doc_id)
    if user.role == "doctor":
        log(db, d.patient_id, user, f"Opened the document {d.title}")
        db.commit()
    facts = db.scalars(select(Fact).where(Fact.document_id == d.id, Fact.trust.in_(LIVE)))
    return {"id": d.id, "patient_id": d.patient_id, "title": d.title, "kind": d.kind, "provider": d.provider,
            "date": d.doc_date, "mime": d.mime, "status": d.status, "note": d.note, "facts": [fact_out(f) for f in facts]}


@app.get("/api/documents/{doc_id}/file")
def document_file(doc_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = get_document(db, user, doc_id)
    if user.role == "doctor":
        log(db, d.patient_id, user, f"Opened the document {d.title}")
        db.commit()
    mime = "text/plain; charset=utf-8" if d.mime == "text/plain" else d.mime
    return FileResponse(FILES_DIR / d.file_name, media_type=mime, headers={"Content-Disposition": "inline"})


@app.post("/api/documents/{doc_id}/read-again")
def read_again(doc_id: int, tasks: BackgroundTasks, mine: bool = False,
               user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """Retry after a failure. mine=true means the patient confirms a paper with another name is theirs."""
    d = get_document(db, user, doc_id)
    if d.status not in ("failed", "needs_typing", "wrong_name"):
        raise HTTPException(409, "This document has already been read.")
    if mine and d.status == "wrong_name":
        d.status = "reading"
        db.commit()
        tasks.add_task(read_confirmed, d.id)
    else:
        d.status, d.note = "reading", ""
        db.commit()
        tasks.add_task(read_in_background, d.id)
    return {"ok": True}


def read_confirmed(doc_id: int) -> None:
    with SessionLocal() as db:
        doc = db.get(Document, doc_id)
        try:
            result = ai.read_document((FILES_DIR / doc.file_name).read_bytes(), doc.mime)
            save_facts(db, doc, result.facts if result else [])
            doc.status = "read"
            doc.note = f"The name on this paper is {doc.name_on_document}. The patient confirmed it is theirs."
        except Exception as e:
            logger.error("Reading document %s failed: %s", doc_id, type(e).__name__)
            db.rollback()
            doc = db.get(Document, doc_id)
            doc.status, doc.note = "failed", "This document could not be read. Try again later."
        db.commit()


# ---------- facts ----------
class FactIn(BaseModel):
    type: Literal["allergy", "condition", "medicine", "lab", "procedure"]
    name: str = Field(min_length=2, max_length=200)
    dose: str = Field("", max_length=60)
    frequency: str = Field("", max_length=100)
    value: str = Field("", max_length=60)
    unit: str = Field("", max_length=30)
    date: str = ""
    document_id: int | None = None
    _date = field_validator("date")(valid_date)


def detail_of(body) -> dict:
    keys = ("dose", "frequency", "duration_days", "value", "unit")
    return {k: getattr(body, k) for k in keys if getattr(body, k, None)}


@app.post("/api/patients/{pid}/facts")
def add_fact(pid: str, body: FactIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    patient = open_record(db, user, pid)
    if body.document_id and get_document(db, user, body.document_id).patient_id != patient.id:
        raise HTTPException(403, "That document belongs to another record.")
    by_doctor = user.role == "doctor"
    fact = Fact(patient_id=patient.id, type=body.type, name=body.name.strip(), detail=detail_of(body),
                date=body.date or today().isoformat(), document_id=body.document_id,
                trust="verified" if by_doctor else "unverified", checked_by=user.id if by_doctor else None)
    db.add(fact)
    log(db, patient.id, user, f"Added {body.type}: {fact.name}")
    db.commit()
    return fact_out(fact)


class CheckIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=50)
    action: Literal["confirm", "reject", "correct", "dispute"]
    name: str = Field("", max_length=200)
    dose: str = Field("", max_length=60)
    frequency: str = Field("", max_length=100)
    value: str = Field("", max_length=60)
    unit: str = Field("", max_length=30)


@app.post("/api/patients/{pid}/facts/check")
def check_facts(pid: str, body: CheckIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Doctors confirm, correct or reject. A patient can only say 'this is wrong', and the doctor still sees it."""
    patient = open_record(db, user, pid)
    if (body.action == "dispute") != (user.role == "patient"):
        raise HTTPException(403, "Only a doctor can verify. A patient can report a mistake.")
    facts = db.scalars(select(Fact).where(Fact.id.in_(body.ids), Fact.patient_id == patient.id,
                                          Fact.trust.in_(LIVE))).all()
    if len(facts) != len(set(body.ids)):
        raise HTTPException(404, "Some of these facts have changed. Reload the page.")
    if body.action == "correct":
        if not body.name.strip():
            raise HTTPException(422, "Write the corrected name.")
        if len(facts) != 1:
            raise HTTPException(422, "Correct one fact at a time.")
        old = facts[0]
        changed = {k: v for k in ("dose", "frequency", "value", "unit") if (v := getattr(body, k))}
        db.add(Fact(patient_id=patient.id, type=old.type, name=body.name.strip(),
                    detail=(old.detail or {}) | changed,  # what the doctor left empty stays as it was
                    date=old.date, trust="verified", quote=old.quote, document_id=old.document_id,
                    stopped_on=old.stopped_on,  # a stopped medicine stays stopped
                    visit_id=old.visit_id, replaces_id=old.id, checked_by=user.id,
                    checked_on=today().isoformat()))
    new_trust = {"confirm": "verified", "reject": "rejected", "correct": "superseded", "dispute": "disputed"}[body.action]
    for f in facts:
        f.trust = new_trust
        f.checked_by = user.id
        if user.role == "doctor":
            f.checked_on = today().isoformat()
    word = {"confirm": "Verified", "reject": "Rejected", "correct": "Corrected", "dispute": "Reported a mistake in"}
    log(db, patient.id, user, f"{word[body.action]} {facts[0].type}: {facts[0].name}")
    db.commit()
    return {"ok": True}


class AskIn(BaseModel):
    question: str = Field("", max_length=500)
    task: Literal["ask", "explain", "prepare"] = "ask"
    language: Literal["English", "Telugu", "Hindi"] = "English"


@app.post("/api/patients/{pid}/ask")
def ask(pid: str, body: AskIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    patient = open_record(db, user, pid)
    if body.task == "ask" and len(body.question.strip()) < 3:
        raise HTTPException(422, "Type a question first.")
    limit(f"ask:{user.id}", 30, 3600)
    facts = live_facts(db, patient.id)
    if user.role == "doctor":
        log(db, patient.id, user, "Asked a question about the record")
        db.commit()
    try:
        brief_now = build_brief(patient, facts)
        result = ai.assist(body.task, body.question, body.language, facts, brief_now)
    except Exception as e:
        logger.error("Question failed: %s", type(e).__name__)
        raise HTTPException(502, "The assistant is not answering right now. Try again in a minute.")
    by_id = {f.id: f for f in facts}
    return {"found": result.found, "answer": result.answer, "facts": [fact_out(by_id[i]) for i in result.fact_ids]}


# =====================================================================
# Appointments
# =====================================================================
class ScheduleIn(BaseModel):
    days: list[int] = [0, 1, 2, 3, 4, 5]  # 0 = Monday ... 6 = Sunday
    start: str = "10:00"
    end: str = "17:00"
    slot_minutes: int = 30
    break_start: str = "13:00"
    break_end: str = "14:00"


def minutes(clock: str) -> int:
    """'10:30' -> 630. Raises ValueError when it is not a time."""
    t = datetime.strptime(clock, "%H:%M")
    return t.hour * 60 + t.minute


def slot_times(s) -> list[str]:
    """Every start time in the working hours. A slot must end by closing time and stay out of the break."""
    out = []
    pause = (minutes(s.break_start), minutes(s.break_end)) if s.break_start else None
    for begin in range(minutes(s.start), minutes(s.end) - s.slot_minutes + 1, s.slot_minutes):
        if not (pause and begin < pause[1] and begin + s.slot_minutes > pause[0]):
            out.append(f"{begin // 60:02}:{begin % 60:02}")
    return out


SLOTS = slot_times(ScheduleIn())  # the default day: 10:00 to 16:30 with lunch at 13:00


def schedule_of(db: Session, doctor_id: int):
    """The doctor's saved timings, or the default when none were saved."""
    return db.get(Schedule, doctor_id) or ScheduleIn()


def schedule_out(s) -> dict:
    return {"days": s.days, "start": s.start, "end": s.end, "slot_minutes": s.slot_minutes,
            "break_start": s.break_start, "break_end": s.break_end}


@app.get("/api/doctor/schedule")
def my_schedule(user: User = Depends(doctor_only), db: Session = Depends(get_db)):
    return schedule_out(schedule_of(db, user.id))


@app.put("/api/doctor/schedule")
def set_schedule(body: ScheduleIn, user: User = Depends(doctor_only), db: Session = Depends(get_db)):
    """Changes which times can be booked from now on. Bookings already made stay as they are."""
    if not body.days or len(set(body.days)) != len(body.days) or not all(0 <= d <= 6 for d in body.days):
        raise HTTPException(422, "Choose at least one day of the week.")
    if body.slot_minutes not in (10, 15, 20, 30, 45, 60):
        raise HTTPException(422, "A visit can be 10, 15, 20, 30, 45 or 60 minutes long.")
    try:
        clocks = [body.start, body.end] + [t for t in (body.break_start, body.break_end) if t]
        if any(len(t) != 5 for t in clocks):
            raise ValueError
        start, end = minutes(body.start), minutes(body.end)
        pause = (minutes(body.break_start), minutes(body.break_end)) if body.break_start or body.break_end else None
    except ValueError:
        raise HTTPException(422, "Write times like 09:30. For no break, leave both break times empty.")
    if start >= end:
        raise HTTPException(422, "The closing time must be after the opening time.")
    if pause and not start <= pause[0] < pause[1] <= end:
        raise HTTPException(422, "The break must start before it ends, and be inside the working hours.")
    body.days = sorted(body.days)
    if not slot_times(body):
        raise HTTPException(422, "These timings leave no time for a visit.")
    row = db.get(Schedule, user.id)
    if not row:
        row = Schedule(doctor_id=user.id)
        db.add(row)
    for key, value in body.model_dump().items():
        setattr(row, key, value)
    db.commit()
    return schedule_out(row)


@app.get("/api/doctors")
def doctors(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(User).where(User.role == "doctor", User.approved.is_(True)).order_by(User.name))
    return [{"id": d.id, "name": d.name, "speciality": d.speciality, "hospital": d.hospital} for d in rows]


@app.get("/api/doctors/{doctor_id}/slots")
def slots(doctor_id: int, day: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        chosen = date.fromisoformat(day)
    except ValueError:
        raise HTTPException(422, "Choose a valid date.")
    if not today() <= chosen <= today() + timedelta(days=60):
        return []
    timings = schedule_of(db, doctor_id)
    if chosen.weekday() not in timings.days:
        return []
    taken = set(db.scalars(select(Appointment.starts_at).where(
        Appointment.doctor_id == doctor_id, Appointment.status != "cancelled", Appointment.starts_at.startswith(day))))
    current = datetime.now(IST).strftime("%Y-%m-%dT%H:%M")
    return [s for s in slot_times(timings) if f"{day}T{s}" not in taken and f"{day}T{s}" > current]


class BookIn(BaseModel):
    doctor_id: int
    starts_at: str = Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d$")
    reason: str = Field("", max_length=300)
    share: bool  # No default: the patient must choose.


def share_for(db: Session, a: Appointment, user: User) -> None:
    """The doctor can read the record from now until 24 hours after the appointment."""
    start_utc = datetime.fromisoformat(a.starts_at) - timedelta(hours=5, minutes=30)
    db.add(Consent(patient_id=a.patient_id, doctor_id=a.doctor_id, appointment_id=a.id,
                   expires_at=start_utc + timedelta(hours=24)))
    log(db, a.patient_id, user, f"Shared the record with {a.doctor.name} for an appointment")


@app.post("/api/appointments")
def book(body: BookIn, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    doctor = db.get(User, body.doctor_id)
    if not doctor or doctor.role != "doctor" or not doctor.approved:
        raise HTTPException(404, "Doctor not found.")
    day, time = body.starts_at.split("T")
    if time not in slots(doctor.id, day, user, db):
        raise HTTPException(409, "This time is no longer free. Choose another.")
    a = Appointment(patient_id=user.id, doctor_id=doctor.id, starts_at=body.starts_at, reason=body.reason.strip())
    db.add(a)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "Someone just took this time. Choose another.")
    if body.share:
        share_for(db, a, user)
    db.commit()
    return {"id": a.id}


@app.get("/api/appointments")
def appointments(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != "patient":
        hospital_only(user)
    query = select(Appointment).order_by(Appointment.starts_at)
    if user.role == "staff":  # Reception sees who is coming, and nothing medical.
        rows = db.scalars(query.where(Appointment.doctor_id.in_([d.id for d in hospital_doctors(db, user)]),
                                      Appointment.starts_at >= today().isoformat()))
        return [{"id": a.id, "starts_at": a.starts_at, "status": a.status, "patient": {"name": a.patient.name},
                 "doctor": {"name": a.doctor.name}} for a in rows]
    mine = Appointment.doctor_id if user.role == "doctor" else Appointment.patient_id
    rows = db.scalars(query.where(mine == user.id)).all()
    out = []
    for a in rows:
        consent = active_consent(db, a.patient_id, a.doctor_id)
        item = {"id": a.id, "starts_at": a.starts_at, "reason": a.reason, "status": a.status, "shared": bool(consent),
                "doctor": {"id": a.doctor_id, "name": a.doctor.name, "speciality": a.doctor.speciality,
                           "hospital": a.doctor.hospital},
                "patient": {"id": a.patient_id, "name": a.patient.name}}
        if user.role == "doctor" and consent and a.status == "booked":
            # What the doctor should know BEFORE the patient walks in.
            try:
                b = build_brief(a.patient, live_facts(db, a.patient_id))
            except Exception as e:  # one bad record must not empty the doctor's whole list
                logger.error("Summary for appointment %s failed: %s", a.id, type(e).__name__)
                out.append(item)
                continue
            item["preview"] = {"age": b["patient"]["age"], "sex": b["patient"]["sex"],
                               "allergies": [x["name"] for x in b["allergies"]],
                               "conditions": [x["name"] + (f" ({x['date'][:4]})" if x["date"] else "") for x in b["conditions"]],
                               "medicines": [" ".join(filter(None, [x["name"], x["detail"].get("dose")])) for x in b["medicines"]],
                               "flags": b["flags"]}
            log(db, a.patient_id, user, "Saw the short summary in the appointment list")
        out.append(item)
    db.commit()
    return out


def own_appointment(db: Session, user: User, aid: int) -> Appointment:
    a = db.get(Appointment, aid)
    if not a or user.id not in (a.patient_id, a.doctor_id):
        raise HTTPException(404, "Appointment not found.")
    if a.status != "booked":
        raise HTTPException(409, f"This appointment is already {a.status}.")
    return a


@app.post("/api/appointments/{aid}/cancel")
def cancel(aid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = own_appointment(db, user, aid)
    a.status = "cancelled"
    for c in db.scalars(select(Consent).where(Consent.appointment_id == a.id, Consent.revoked_at.is_(None))):
        c.revoked_at = now()
    db.commit()
    return {"ok": True}


@app.post("/api/appointments/{aid}/share")
def share_later(aid: int, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    a = own_appointment(db, user, aid)
    share_for(db, a, user)  # always, so that the permission covers this appointment's own day
    db.commit()
    return {"ok": True}


# =====================================================================
# The hospital opens a record with an OTP, like DigiLocker
# =====================================================================
OTP_MINUTES = 5
OTP_TRIES = 5


def hospital_doctors(db: Session, user: User) -> list[User]:
    if user.role == "doctor":
        return [user]
    rows = db.scalars(select(User).where(User.role == "doctor", User.approved.is_(True)).order_by(User.name))
    return [d for d in rows if d.hospital.strip().lower() == user.hospital.strip().lower()]


@app.get("/api/hospital/doctors")
def my_doctors(user: User = Depends(hospital_only), db: Session = Depends(get_db)):
    return [{"id": d.id, "name": d.name, "speciality": d.speciality} for d in hospital_doctors(db, user)]


class RequestIn(BaseModel):
    patient: str = Field(min_length=10, max_length=20)  # health ID or phone number
    doctor_id: int


@app.post("/api/hospital/requests")
def ask_for_record(body: RequestIn, user: User = Depends(hospital_only), db: Session = Depends(get_db)):
    if body.doctor_id not in [d.id for d in hospital_doctors(db, user)]:
        raise HTTPException(404, "This doctor is not at your hospital.")
    limit(f"request:{user.id}", 60, 3600)
    digits = "".join(c for c in body.patient if c.isdigit())
    column = {12: User.health_id, 10: User.phone}.get(len(digits))
    if column is None:
        raise HTTPException(422, "Write the 12-digit health ID or the 10-digit phone number.")
    patient = db.scalars(select(User).where(column == digits, User.role == "patient")).first()
    # One limit per patient, whether the phone number or the health ID was typed.
    limit(f"request-for:{patient.id if patient else digits}", 6, 600)
    # Older requests end by what was typed, not by who matched, so the answer never shows who has an account.
    for old in db.scalars(select(AccessRequest).where(AccessRequest.typed == digits,
                          AccessRequest.asked_by == user.id, AccessRequest.state == "waiting")):
        old.state = "blocked"
    row = AccessRequest(patient_id=patient.id if patient else None, doctor_id=body.doctor_id, asked_by=user.id, typed=digits,
                        otp=f"{secrets.randbelow(10**6):06}", expires_at=now() + timedelta(minutes=OTP_MINUTES))
    db.add(row)
    if patient:
        log(db, patient.id, user, "Asked to open the record", every_time=True)
        # The OTP appears in the patient's app. To also send an SMS, call the SMS company here.
    db.commit()
    return {"id": row.id, "minutes": OTP_MINUTES}  # the same answer whether or not the patient exists


class OtpIn(BaseModel):
    otp: str = Field(pattern=r"^\d{6}$")


@app.post("/api/hospital/requests/{rid}/otp")
def enter_otp(rid: int, body: OtpIn, user: User = Depends(hospital_only), db: Session = Depends(get_db)):
    row = db.scalars(select(AccessRequest).where(AccessRequest.id == rid).with_for_update()).first()
    if not row or row.asked_by != user.id:
        raise HTTPException(404, "Request not found.")
    if row.state == "declined":
        raise HTTPException(403, "The patient said no.")
    if row.state != "waiting" or row.expires_at < now() or row.wrong_tries >= OTP_TRIES:
        raise HTTPException(410, "This OTP has ended. Ask for a new one.")
    if not row.patient_id or not secrets.compare_digest(row.otp, body.otp):
        # Counted inside the database, so guesses sent at the same moment cannot share one try.
        db.execute(update(AccessRequest).where(AccessRequest.id == rid)
                   .values(wrong_tries=AccessRequest.wrong_tries + 1))
        db.commit()
        db.refresh(row)
        if row.wrong_tries >= OTP_TRIES:
            row.state = "blocked"
            db.commit()
        if row.patient_id:
            log(db, row.patient_id, user, "Typed a wrong OTP")
            db.commit()
        # Ten wrong OTPs an hour for one patient, however many requests they are spread over.
        limit(f"otp-wrong:{row.patient_id or row.typed}", 10, 3600)
        raise HTTPException(400, "Wrong OTP. Check the number with the patient.")
    row.state = "approved"
    # A booking for today, if there is one, is used. Otherwise the patient joins the doctor's list now.
    day = today().isoformat()
    a = db.scalars(select(Appointment).where(Appointment.patient_id == row.patient_id, Appointment.doctor_id == row.doctor_id,
                   Appointment.status == "booked", Appointment.starts_at.startswith(day))).first()
    if not a:
        moment = datetime.now(IST)
        taken = set(db.scalars(select(Appointment.starts_at).where(Appointment.doctor_id == row.doctor_id,
                                                                  Appointment.status != "cancelled")))
        while moment.strftime("%Y-%m-%dT%H:%M") in taken:
            moment += timedelta(minutes=1)
        a = Appointment(patient_id=row.patient_id, doctor_id=row.doctor_id, reason="Came to the hospital",
                        starts_at=moment.strftime("%Y-%m-%dT%H:%M"))
        db.add(a)
        db.flush()
    db.add(Consent(patient_id=row.patient_id, doctor_id=row.doctor_id, appointment_id=a.id,
                   expires_at=now() + timedelta(hours=24)))
    log(db, row.patient_id, user, f"Opened the record for {row.doctor.name} with the patient's OTP")
    db.commit()
    patient = db.get(User, row.patient_id)
    out = {"patient": patient.name, "dob": patient.dob, "sex": patient.sex, "doctor": row.doctor.name}
    if user.role == "doctor":
        out |= {"patient_id": patient.id, "appointment_id": a.id}
    return out


@app.get("/api/requests")
def requests_for_me(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(AccessRequest).where(AccessRequest.patient_id == user.id, AccessRequest.state == "waiting",
                                                  AccessRequest.expires_at > now()).order_by(AccessRequest.id.desc()))
    return [{"id": r.id, "otp": r.otp, "doctor": r.doctor.name, "hospital": r.doctor.hospital,
             "expires_at": utc(r.expires_at)} for r in rows]


@app.post("/api/requests/{rid}/decline")
def decline(rid: int, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    row = db.get(AccessRequest, rid)
    if not row or row.patient_id != user.id:
        raise HTTPException(404, "Request not found.")
    if row.state == "waiting":
        row.state = "declined"
        log(db, user.id, user, f"Said no to {row.doctor.hospital}")
        db.commit()
    return {"ok": True}


# =====================================================================
# Sharing and the access log
# =====================================================================
@app.get("/api/consents")
def consents(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(Consent).where(Consent.patient_id == user.id, Consent.revoked_at.is_(None),
                                            Consent.expires_at > now()).order_by(Consent.expires_at))
    return [{"id": c.id, "doctor": c.doctor.name, "hospital": c.doctor.hospital, "expires_at": utc(c.expires_at),
             } for c in rows]


@app.post("/api/consents/{cid}/revoke")
def revoke(cid: int, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    c = db.get(Consent, cid)
    if not c or c.patient_id != user.id:
        raise HTTPException(404, "Not found.")
    # Stopping access stops ALL current access for this doctor, which is what the patient expects.
    for row in db.scalars(select(Consent).where(Consent.patient_id == user.id, Consent.doctor_id == c.doctor_id,
                                                Consent.revoked_at.is_(None))):
        row.revoked_at = now()
    log(db, user.id, user, f"Stopped access for {c.doctor.name}")
    db.commit()
    return {"ok": True}


@app.get("/api/access-log")
def access_log(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(AccessLog).where(AccessLog.patient_id == user.id).order_by(AccessLog.id.desc()).limit(100))
    return [{"id": r.id, "who": "You" if r.actor_id == user.id else r.actor.name, "action": r.action, "at": utc(r.at)}
            for r in rows]


# =====================================================================
# Finishing a visit: this is what keeps the record alive
# =====================================================================
class NewMedicine(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    dose: str = Field("", max_length=60)
    frequency: str = Field("", max_length=100)
    duration_days: int = Field(0, ge=0, le=3650)


class VisitIn(BaseModel):
    appointment_id: int | None = None
    complaint: str = Field(min_length=2, max_length=2000)
    notes: str = Field("", max_length=5000)
    diet: str = Field("", max_length=2000)
    diagnoses: list[str] = Field([], max_length=20)
    allergies: list[str] = Field([], max_length=20)
    medicines: list[NewMedicine] = Field([], max_length=30)
    stop_ids: list[int] = Field([], max_length=100)
    warnings_seen: bool = False


@app.post("/api/patients/{pid}/visits")
def finish_visit(pid: str, body: VisitIn, user: User = Depends(doctor_only), db: Session = Depends(get_db)):
    patient = open_record(db, user, pid)
    facts = live_facts(db, patient.id)
    allergies = [f.name for f in facts if f.type == "allergy"] + body.allergies
    warnings = sorted({f"{m.name}: the record has an allergy to {a}." for m in body.medicines for a in allergies
                       if allergy_match(a, m.name)})
    if warnings and not body.warnings_seen:
        raise HTTPException(409, {"message": "Check these before saving.", "warnings": warnings})

    appointment = None
    if body.appointment_id:
        appointment = own_appointment(db, user, body.appointment_id)
        if appointment.patient_id != patient.id:
            raise HTTPException(404, "Appointment not found.")
        appointment.status = "completed"

    day = today().isoformat()
    visit = Visit(patient_id=patient.id, doctor_id=user.id, appointment_id=body.appointment_id, date=day,
                  complaint=body.complaint.strip(), notes=body.notes.strip(), diet=body.diet.strip())
    db.add(visit)
    db.flush()

    def add(kind: str, name: str, detail: dict | None = None):
        if name.strip():
            db.add(Fact(patient_id=patient.id, type=kind, name=name.strip()[:200], detail=detail or {}, date=day,
                        trust="verified", checked_by=user.id, visit_id=visit.id))

    for d in body.diagnoses:
        add("condition", d)
    for a in body.allergies:
        add("allergy", a)
    for m in body.medicines:
        add("medicine", m.name, detail_of(m))
    stop = set(body.stop_ids)
    for f in facts:
        if f.id in stop and f.type == "medicine":
            f.stopped_on = day
    log(db, patient.id, user, "Finished a visit and updated the record"
        + (" (saved after an allergy warning)" if warnings else ""))
    db.commit()
    return {"id": visit.id}


# =====================================================================
# Daily care: medicine reminders and food
# =====================================================================
def checked_medicines(db: Session, user: User) -> list[dict]:
    """Only medicines that are current AND checked by a doctor may have reminders."""
    return [m for m in build_brief(user, live_facts(db, user.id))["medicines"] if m["trust"] == "verified"]


@app.get("/api/care/medicines")
def care_medicines(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    everything = build_brief(user, live_facts(db, user.id))["medicines"]
    reminders = db.scalars(select(Reminder).where(Reminder.patient_id == user.id)).all()
    day = today().isoformat()
    out = []
    for m in everything:
        item = {"fact_id": m["id"], "name": m["name"], "detail": m["detail"], "checked": m["trust"] == "verified",
                "suggested": care.suggest_times(m["detail"].get("frequency", "")), "reminder": None}
        r = next((r for r in reminders if r.fact_id in m["ids"]), None)
        if r and item["checked"]:
            marks = {l.time: l.status for l in db.scalars(select(DoseLog).where(DoseLog.reminder_id == r.id, DoseLog.day == day))}
            item["reminder"] = {"id": r.id, "doses": [{"time": t, "status": marks.get(t, "")} for t in r.times]}
        out.append(item)
    return out


class ReminderIn(BaseModel):
    fact_id: int
    times: list[str] = Field(max_length=6)

    @field_validator("times")
    @classmethod
    def check(cls, value):
        return sorted({datetime.strptime(t, "%H:%M").strftime("%H:%M") for t in value})  # "8:00" becomes "08:00"


@app.put("/api/care/reminders")
def set_reminder(body: ReminderIn, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """An empty list of times turns the reminder off."""
    m = next((m for m in checked_medicines(db, user) if body.fact_id in m["ids"]), None)
    if not m:
        raise HTTPException(409, "Reminders work only for current medicines that a doctor has checked.")
    r = db.scalars(select(Reminder).where(Reminder.patient_id == user.id, Reminder.fact_id.in_(m["ids"]))).first()
    if r and not body.times:
        for mark in db.scalars(select(DoseLog).where(DoseLog.reminder_id == r.id)):
            db.delete(mark)
        db.flush()
        db.delete(r)
    elif r:
        r.times = body.times
    elif body.times:
        db.add(Reminder(patient_id=user.id, fact_id=body.fact_id, times=body.times))
    db.commit()
    return {"ok": True}


class DoseIn(BaseModel):
    time: str
    status: Literal["taken", "skipped", ""]


@app.post("/api/care/reminders/{rid}/dose")
def mark_dose(rid: int, body: DoseIn, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    r = db.get(Reminder, rid)
    if not r or r.patient_id != user.id or body.time not in r.times:
        raise HTTPException(404, "Reminder not found.")
    day = today().isoformat()
    mark = db.scalars(select(DoseLog).where(DoseLog.reminder_id == rid, DoseLog.day == day, DoseLog.time == body.time)).first()
    if mark and not body.status:
        db.delete(mark)
    elif mark:
        mark.status = body.status
    elif body.status:
        db.add(DoseLog(reminder_id=rid, day=day, time=body.time, status=body.status))
    db.commit()
    return {"ok": True}


@app.get("/api/care/reminders.ics")
def calendar(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    current = {i for m in checked_medicines(db, user) for i in m["ids"]}
    times = {t for r in db.scalars(select(Reminder).where(Reminder.patient_id == user.id)) if r.fact_id in current for t in r.times}
    if not times:
        raise HTTPException(404, "Set a reminder first.")
    return Response(care.calendar_file(sorted(times)), media_type="text/calendar",
                    headers={"Content-Disposition": 'attachment; filename="medicine-times.ics"'})


@app.get("/api/care/food")
def food_advice(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """What doctors wrote about food, newest first."""
    rows = db.scalars(select(Visit).where(Visit.patient_id == user.id, Visit.diet != "").order_by(Visit.id.desc()).limit(3))
    return [{"doctor": v.doctor.name, "date": v.date, "text": v.diet} for v in rows]


@app.post("/api/care/food")
def food_plan(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    limit(f"food:{user.id}", 10, 3600)
    b = build_brief(user, live_facts(db, user.id))
    reason = care.needs_dietitian(b)
    if reason:
        return {"meals": [], "tips": [], "message": reason, "by": "rules"}
    last = db.scalars(select(Visit).where(Visit.patient_id == user.id, Visit.diet != "").order_by(Visit.id.desc())).first()
    try:
        return care.meal_plan(b, user.food or "vegetarian", last.diet if last else "")
    except Exception as e:
        logger.error("Food plan failed: %s", type(e).__name__)
        raise HTTPException(502, "The food plan is not available right now. Try again in a minute.")


@app.get("/api/care/history")
def dose_history(days: int = Query(7, ge=1, le=30), user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """How many doses were due, taken and skipped on each of the last days, oldest first."""
    current = {i for m in checked_medicines(db, user) for i in m["ids"]}
    reminders = [r for r in db.scalars(select(Reminder).where(Reminder.patient_id == user.id)) if r.fact_id in current]
    dates = [(today() - timedelta(days=n)).isoformat() for n in range(days - 1, -1, -1)]
    out = {d: {"day": d, "due": sum(len(r.times) for r in reminders), "taken": 0, "skipped": 0} for d in dates}
    for r in reminders:
        for mark in db.scalars(select(DoseLog).where(DoseLog.reminder_id == r.id, DoseLog.day >= dates[0])):
            if mark.day in out and mark.time in r.times:  # a mark for a time that was removed is not counted
                out[mark.day][mark.status] += 1
    return list(out.values())


# =====================================================================
# My data: one file with everything the patient has here
# =====================================================================
@app.get("/api/me/export")
def export_my_data(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """Each list is built field by field, so a password hash, login token or OTP can never slip in."""
    mine = lambda table: db.scalars(select(table).where(table.patient_id == user.id).order_by(table.id))
    profile = user_out(user)
    profile.pop("ai")
    reminders = []
    for r in mine(Reminder):
        marks = db.scalars(select(DoseLog).where(DoseLog.reminder_id == r.id).order_by(DoseLog.day, DoseLog.time))
        reminders.append({"id": r.id, "fact_id": r.fact_id, "medicine": db.get(Fact, r.fact_id).name, "times": r.times,
                          "doses": [{"day": m.day, "time": m.time, "status": m.status} for m in marks]})
    data = {
        "exported_at": utc(now()),
        "profile": profile | {"created_at": utc(user.created_at)},
        # Every fact, also rejected and replaced ones: this is the patient's full history.
        "facts": [fact_out(f) | {"replaces_id": f.replaces_id, "checked_on": f.checked_on,
                                 "created_at": utc(f.created_at)} for f in mine(Fact)],
        "documents": [{"id": d.id, "title": d.title, "kind": d.kind, "provider": d.provider, "date": d.doc_date,
                       "mime": d.mime, "status": d.status, "note": d.note, "uploaded_at": utc(d.created_at)}
                      for d in mine(Document)],
        "visits": [{"id": v.id, "date": v.date, "doctor": v.doctor.name, "hospital": v.doctor.hospital,
                    "complaint": v.complaint, "notes": v.notes, "diet": v.diet} for v in mine(Visit)],
        "appointments": [{"id": a.id, "starts_at": a.starts_at, "reason": a.reason, "status": a.status,
                          "doctor": a.doctor.name, "hospital": a.doctor.hospital} for a in mine(Appointment)],
        "permissions": [{"id": c.id, "doctor": c.doctor.name, "hospital": c.doctor.hospital,
                         "granted_at": utc(c.granted_at), "expires_at": utc(c.expires_at),
                         "stopped_at": utc(c.revoked_at) if c.revoked_at else ""} for c in mine(Consent)],
        "reminders": reminders,
        "access_log": [{"who": "You" if r.actor_id == user.id else r.actor.name, "action": r.action, "at": utc(r.at)}
                       for r in mine(AccessLog)],
        "insurance_policies": [policy_out(p) for p in mine(Policy)],
    }
    log(db, user.id, user, "Downloaded a copy of the record")
    db.commit()
    return JSONResponse(data, headers={"Content-Disposition": 'attachment; filename="medibridge-my-data.json"'})


# =====================================================================
# Coverage help: government schemes and the patient's own insurance policy
# =====================================================================
class SchemesIn(BaseModel):
    state: str = Field("", max_length=60)
    govt_employee: bool = False


@app.post("/api/schemes/check")
def schemes_check(body: SchemesIn | None = None, user: User = Depends(patient_only)):
    """Plain rules, no AI. It points to the official check and never decides eligibility."""
    body = body or SchemesIn()
    return {"checked_on": today().isoformat(), "items": coverage.check_schemes(user.dob, body.govt_employee),
            "note": coverage.SCHEMES_NOTE}


def policy_out(p: Policy) -> dict:
    return {"id": p.id, "title": p.title, "uploaded_at": utc(p.created_at), "status": p.status}


def own_policy(db: Session, user: User, policy_id: int) -> Policy:
    """The same answer for a policy that does not exist and one that belongs to someone else."""
    p = db.get(Policy, policy_id)
    if not p or p.patient_id != user.id:
        raise HTTPException(404, "Policy not found.")
    return p


@app.get("/api/insurance/policies")
def policies(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(Policy).where(Policy.patient_id == user.id).order_by(Policy.id.desc()))
    return [policy_out(p) for p in rows]


@app.post("/api/insurance/policies")
async def add_policy(file: UploadFile = File(...), title: str = Form(""),
                     user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """Only the words are kept, for searching. A policy never adds anything to the medical record."""
    data, mime = await read_upload(file)
    if mime not in ("application/pdf", "text/plain"):
        raise HTTPException(415, "Please upload the policy as a PDF or text file.")
    text = data.decode("utf-8", "replace") if mime == "text/plain" else await run_in_threadpool(ai.pdf_text, data, 300)
    text = text.replace("\0", "").strip()[:coverage.MAX_POLICY_CHARS]
    p = Policy(patient_id=user.id, text=text, status="ready" if text else "unreadable",
               title=(title.strip() or (file.filename or "Policy").rsplit(".", 1)[0])[:200])
    db.add(p)
    db.commit()
    return {"id": p.id, "status": p.status}


@app.delete("/api/insurance/policies/{policy_id}")
def delete_policy(policy_id: int, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    db.delete(own_policy(db, user, policy_id))
    db.commit()
    return {"ok": True}


class PolicyAskIn(BaseModel):
    policy_id: int
    question: str = Field("", max_length=500)


@app.post("/api/insurance/ask")
def ask_policy(body: PolicyAskIn, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    p = own_policy(db, user, body.policy_id)
    if len(body.question.strip()) < 3:
        raise HTTPException(422, "Type a question first.")
    limit(f"policy-ask:{user.id}", 30, 3600)
    if p.status != "ready":
        return {"found": False, "quotes": [], "by": "ai" if ai.ENABLED else "search",
                "answer": f"The words in this file could not be read. Upload the policy as a text PDF or a text file. {coverage.ENDING}"}
    try:
        return coverage.ask_policy(p.text, body.question.strip())
    except Exception as e:
        logger.error("Policy question failed: %s", type(e).__name__)  # never log the question or the policy
        raise HTTPException(502, "The assistant is not answering right now. Try again in a minute.")


@app.get("/api/{path:path}", include_in_schema=False)
def unknown(path: str):
    raise HTTPException(404, "Not found.")


# =====================================================================
# The built website (web/dist), so one server can run everything
# =====================================================================
if WEB_DIST.exists():
    @app.get("/{path:path}", include_in_schema=False)
    def website(path: str):
        file = (WEB_DIST / path).resolve()
        if path and file.is_relative_to(WEB_DIST.resolve()) and file.is_file():
            return FileResponse(file)
        return FileResponse(WEB_DIST / "index.html", headers={"Cache-Control": "no-cache"})
