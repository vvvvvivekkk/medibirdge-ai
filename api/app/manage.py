"""Small admin commands.

    python -m app.manage doctors                      list doctors and reception staff
    python -m app.manage approve doctor@example.com   approve after checking who they are
"""
import sys

from sqlalchemy import select

from .models import SessionLocal, User, prepare_database

prepare_database()
with SessionLocal() as db:
    args = sys.argv[1:]
    if args[:1] == ["doctors"]:
        for d in db.scalars(select(User).where(User.role != "patient")):
            print(f"{'approved' if d.approved else 'WAITING ':9} {d.email}  {d.name}, {d.role}, {d.hospital}, reg. {d.reg_no}")
    elif args[:1] == ["approve"] and len(args) == 2:
        doctor = db.scalars(select(User).where(User.email == args[1].lower(), User.role != "patient")).first()
        if not doctor:
            sys.exit("No hospital account with that email.")
        doctor.approved = True
        db.commit()
        print(f"{doctor.name} is approved.")
    else:
        sys.exit(__doc__)
