"""Passwords, login sessions, and the ONE rule that decides who may open a record."""
import hashlib
import hmac
import secrets
import time
from collections import defaultdict
from datetime import timedelta

from fastapi import Cookie, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import AccessLog, Consent, LoginSession, SessionLocal, User, now

SESSION_HOURS = 12


def get_db():
    with SessionLocal() as db:
        yield db


# ---------- passwords ----------
def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def check_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    test = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(test.hex(), digest)


DUMMY_HASH = hash_password("nobody")  # so a wrong email takes as long as a wrong password


# ---------- login sessions ----------
def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(token_hash=_hash(token), user_id=user.id,
                        expires_at=now() + timedelta(hours=SESSION_HOURS)))
    db.commit()
    return token


def end_session(db: Session, token: str) -> None:
    row = db.get(LoginSession, _hash(token))
    if row:
        db.delete(row)
        db.commit()


def read_token(mb_session: str = Cookie(""), authorization: str = Header("")) -> str:
    """The website sends a cookie. The Android app will send 'Authorization: Bearer ...'."""
    return authorization[7:] if authorization.startswith("Bearer ") else mb_session


def current_user(token: str = Depends(read_token), db: Session = Depends(get_db)) -> User:
    row = db.get(LoginSession, _hash(token)) if token else None
    if not row or row.expires_at < now():
        raise HTTPException(401, "Please log in.")
    return db.get(User, row.user_id)


def patient_only(user: User = Depends(current_user)) -> User:
    if user.role != "patient":
        raise HTTPException(403, "Only patients can do this.")
    return user


def hospital_only(user: User = Depends(current_user)) -> User:
    """Doctors and reception staff, once approved."""
    if user.role not in ("doctor", "staff"):
        raise HTTPException(403, "Only hospital accounts can do this.")
    if not user.approved:
        raise HTTPException(403, "Your account is waiting for approval.")
    return user


def doctor_only(user: User = Depends(current_user)) -> User:
    if user.role != "doctor":
        raise HTTPException(403, "Only doctors can do this.")
    if not user.approved:
        raise HTTPException(403, "Your doctor account is waiting for approval.")
    return user


# ---------- limits on guessing ----------
_attempts: dict[str, list[float]] = defaultdict(list)


def limit(key: str, tries: int, seconds: int) -> None:
    """Kept in memory: enough for one server. Use Redis when running several."""
    recent = [t for t in _attempts[key] if t > time.time() - seconds]
    if len(recent) >= tries:
        raise HTTPException(429, "Too many tries. Wait a few minutes and try again.")
    _attempts[key] = recent + [time.time()]


# ---------- record access ----------
def active_consent(db: Session, patient_id: int, doctor_id: int) -> Consent | None:
    return db.scalars(select(Consent).where(
        Consent.patient_id == patient_id, Consent.doctor_id == doctor_id,
        Consent.revoked_at.is_(None), Consent.expires_at > now(),
    ).order_by(Consent.expires_at.desc())).first()


def open_record(db: Session, user: User, patient_id: str | int) -> User:
    """Every endpoint that touches medical data must call this first."""
    if user.role == "patient":
        if str(patient_id) in ("me", str(user.id)):
            return user
        raise HTTPException(404, "Record not found.")
    if user.role == "doctor" and user.approved and str(patient_id).isdigit():
        patient = db.get(User, int(patient_id))
        if patient and patient.role == "patient" and active_consent(db, patient.id, user.id):
            return patient
    # The same answer whether or not the patient exists.
    raise HTTPException(403, "You do not have the patient's permission to open this record.")


def log(db: Session, patient_id: int, actor: User, action: str, every_time: bool = False) -> None:
    """Write to the access log. The same action within 10 minutes is written once."""
    seen = db.scalars(select(AccessLog).where(
        AccessLog.patient_id == patient_id, AccessLog.actor_id == actor.id,
        AccessLog.action == action, AccessLog.at > now() - timedelta(minutes=10))).first()
    if every_time or not seen:
        db.add(AccessLog(patient_id=patient_id, actor_id=actor.id, action=action))
