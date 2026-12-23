"""Small admin commands.

    python -m app.manage doctors                      list doctors and whether they are approved
    python -m app.manage approve doctor@example.com   approve a doctor after checking their registration
"""
import sys

from sqlalchemy import select

from .models import Base, SessionLocal, User, engine

Base.metadata.create_all(engine)
with SessionLocal() as db:
    args = sys.argv[1:]
    if args[:1] == ["doctors"]:
        for d in db.scalars(select(User).where(User.role == "doctor")):
            print(f"{'approved' if d.approved else 'WAITING ':9} {d.email}  {d.name}, {d.hospital}, reg. {d.reg_no}")
    elif args[:1] == ["approve"] and len(args) == 2:
        doctor = db.scalars(select(User).where(User.email == args[1].lower(), User.role == "doctor")).first()
        if not doctor:
            sys.exit("No doctor with that email.")
        doctor.approved = True
        db.commit()
        print(f"{doctor.name} is approved.")
    else:
        sys.exit(__doc__)
