"""Cuentas que esperan aprobación (ADR-0023).

    python -m scripts.pendientes            # las lista
    python -m scripts.pendientes <email>    # reenvía el pedido al administrador
"""

import sys

from sqlalchemy import select

from app.db import SessionLocal, User
from app.main import send_approval_request

with SessionLocal() as db:
    pending = db.scalars(select(User).where(User.approved_at.is_(None), User.password_hash != "!")).all()
for u in pending:
    if len(sys.argv) == 1:
        print(f"{u.created_at:%Y-%m-%d %H:%M}  {u.email}  {u.alias}")
    elif u.email == sys.argv[1].lower():
        send_approval_request(u.id)
