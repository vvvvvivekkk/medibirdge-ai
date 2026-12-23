"""Database tables. One class = one table."""
from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, ForeignKey, Index, String, Text,
                        create_engine, event, text)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from .config import DATABASE_URL

_sqlite = DATABASE_URL.startswith("sqlite")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if _sqlite else {})
SessionLocal = sessionmaker(engine, expire_on_commit=False)

if _sqlite:
    @event.listens_for(engine, "connect")
    def _fk_on(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")


def now() -> datetime:
    """Current time in UTC, without tzinfo, the same on every database."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(10))  # patient | doctor
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    # Patient details
    dob: Mapped[str] = mapped_column(String(10), default="")
    sex: Mapped[str] = mapped_column(String(20), default="")
    blood_group: Mapped[str] = mapped_column(String(5), default="")
    emergency_contact: Mapped[str] = mapped_column(String(120), default="")
    # Doctor details. A doctor can do nothing until an administrator approves them.
    speciality: Mapped[str] = mapped_column(String(120), default="")
    hospital: Mapped[str] = mapped_column(String(160), default="")
    reg_no: Mapped[str] = mapped_column(String(60), default="")
    approved: Mapped[bool] = mapped_column(Boolean, default=False)


class LoginSession(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class Document(Base):
    """An uploaded paper: the original file plus what the reader found."""
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(40), default="other")
    provider: Mapped[str] = mapped_column(String(200), default="")
    doc_date: Mapped[str] = mapped_column(String(10), default="")
    name_on_document: Mapped[str] = mapped_column(String(120), default="")
    file_name: Mapped[str] = mapped_column(String(80))
    mime: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20), default="reading")  # reading | read | needs_typing | failed
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Appointment(Base):
    __tablename__ = "appointments"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    starts_at: Mapped[str] = mapped_column(String(16))  # India time, "2026-12-24T10:30"
    reason: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(12), default="booked")  # booked | completed | cancelled
    patient: Mapped[User] = relationship(foreign_keys=[patient_id])
    doctor: Mapped[User] = relationship(foreign_keys=[doctor_id])
    # The database itself refuses two active bookings for the same doctor and time.
    __table_args__ = (Index("one_booking_per_slot", "doctor_id", "starts_at", unique=True,
                            sqlite_where=text("status != 'cancelled'"),
                            postgresql_where=text("status != 'cancelled'")),)


class Visit(Base):
    __tablename__ = "visits"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    appointment_id: Mapped[int | None] = mapped_column(ForeignKey("appointments.id"))
    date: Mapped[str] = mapped_column(String(10))
    complaint: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    doctor: Mapped[User] = relationship(foreign_keys=[doctor_id])


class Fact(Base):
    """One medical fact with its source. Facts are never edited in place or deleted:
    a correction creates a new fact and marks the old one as superseded."""
    __tablename__ = "facts"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String(12))  # allergy | condition | medicine | lab | procedure
    name: Mapped[str] = mapped_column(String(200))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)  # dose, frequency, duration_days, value, unit, reaction
    date: Mapped[str] = mapped_column(String(10), default="")
    trust: Mapped[str] = mapped_column(String(12), default="unverified")  # unverified | verified | disputed | rejected | superseded
    unclear: Mapped[bool] = mapped_column(Boolean, default=False)
    quote: Mapped[str] = mapped_column(Text, default="")
    stopped_on: Mapped[str] = mapped_column(String(10), default="")
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"))
    visit_id: Mapped[int | None] = mapped_column(ForeignKey("visits.id"))
    replaces_id: Mapped[int | None] = mapped_column(ForeignKey("facts.id"))
    checked_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    document: Mapped[Document | None] = relationship()
    visit: Mapped[Visit | None] = relationship()


class Consent(Base):
    """Permission from one patient to one doctor for a limited time."""
    __tablename__ = "consents"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    appointment_id: Mapped[int | None] = mapped_column(ForeignKey("appointments.id"))
    granted_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    doctor: Mapped[User] = relationship(foreign_keys=[doctor_id])


class ShareCode(Base):
    __tablename__ = "share_codes"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    code: Mapped[str] = mapped_column(String(6), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used: Mapped[bool] = mapped_column(Boolean, default=False)


class AccessLog(Base):
    __tablename__ = "access_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(300))
    at: Mapped[datetime] = mapped_column(DateTime, default=now)
    actor: Mapped[User] = relationship(foreign_keys=[actor_id])
