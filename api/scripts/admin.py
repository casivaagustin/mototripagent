"""Crea un administrador o, si la cuenta existe, la hace administrador y le cambia la contraseña (ADR-0023).

    python -m scripts.admin <email> <alias>    # pide la contraseña (o la lee de stdin)
"""

import datetime as dt
import getpass
import sys

from sqlalchemy import select

from app.auth import hasher
from app.db import RiderProfile, SessionLocal, User


def make_admin(email: str, alias: str, password: str) -> None:
    if len(password) < 10:
        raise SystemExit("la contraseña necesita 10 caracteres o más")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if not user:
            user = User(email=email.lower(), alias=alias, profile=RiderProfile())
            db.add(user)
        user.password_hash = hasher.hash(password)
        user.is_admin = True
        user.approved_at = user.approved_at or dt.datetime.now(dt.UTC)
        db.commit()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    make_admin(sys.argv[1], sys.argv[2], getpass.getpass("Contraseña: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\n"))
    print(f"administrador: {sys.argv[1]}")
