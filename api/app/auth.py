"""Auth interna (ADR-0008, F-01): argon2 + JWT en cookie httpOnly."""

import datetime as dt
import hashlib
import time
from collections import defaultdict

import jwt
from fastapi import Cookie, Depends, HTTPException
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app import config
from app.db import User, get_db

COOKIE = "session"
SESSION_DAYS = 7
APPROVAL_DAYS = 30
RESET_MINUTES = 60
MAX_FAILS, FAIL_WINDOW_S = 5, 15 * 60

hasher = PasswordHash.recommended()
# ponytail: límite de intentos en memoria (un solo proceso); pasar a Postgres/Redis si hay réplicas
_fails: dict[str, list[float]] = defaultdict(list)


def _fingerprint(user: User) -> str:
    """Huella de la contraseña vigente: al cambiarla dejan de valer las sesiones y los links de recuperación (ADR-0024)."""
    return hashlib.sha256(user.password_hash.encode()).hexdigest()[:16]


def make_token(user: User) -> str:
    exp = dt.datetime.now(dt.UTC) + dt.timedelta(days=SESSION_DAYS)
    return jwt.encode({"sub": str(user.id), "pw": _fingerprint(user), "exp": exp}, config.SECRET_KEY, algorithm="HS256")


def make_reset_token(user: User) -> str:
    exp = dt.datetime.now(dt.UTC) + dt.timedelta(minutes=RESET_MINUTES)
    return jwt.encode({"sub": str(user.id), "pw": _fingerprint(user), "aud": "reset", "exp": exp}, config.SECRET_KEY, algorithm="HS256")


def read_reset_token(token: str, db: Session) -> User | None:
    try:
        data = jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"], audience="reset")
        user = db.get(User, int(data["sub"]), with_for_update=True)  # dos usos a la vez: gana uno solo
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
    return user if user and data.get("pw") == _fingerprint(user) else None


def make_approval_token(user_id: int) -> str:
    """El `aud` lo separa del token de sesión: ninguno de los dos sirve en lugar del otro."""
    exp = dt.datetime.now(dt.UTC) + dt.timedelta(days=APPROVAL_DAYS)
    return jwt.encode({"sub": str(user_id), "aud": "approve", "exp": exp}, config.SECRET_KEY, algorithm="HS256")


def read_approval_token(token: str) -> int | None:
    try:
        return int(jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"], audience="approve")["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def set_session(response, user: User):
    response.set_cookie(
        COOKIE, make_token(user), max_age=SESSION_DAYS * 86400,
        httponly=True, samesite="lax", secure=config.ENV == "prod",
    )


def current_user(session: str | None = Cookie(default=None), db: Session = Depends(get_db)) -> User:
    if not session:
        raise HTTPException(401, "no autenticado")
    try:
        data = jwt.decode(session, config.SECRET_KEY, algorithms=["HS256"])
        user_id = int(data["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "sesión inválida")
    user = db.get(User, user_id)
    if not user or not user.approved_at or data.get("pw") != _fingerprint(user):
        raise HTTPException(401, "sesión inválida")
    return user


def check_rate_limit(key: str):
    now = time.time()
    _fails[key] = [t for t in _fails[key] if now - t < FAIL_WINDOW_S]
    if len(_fails[key]) >= MAX_FAILS:
        raise HTTPException(429, "demasiados intentos, probá en unos minutos")


def record_fail(key: str):
    _fails[key].append(time.time())


def clear_fails(email: str):
    """Quien recupera la contraseña no queda esperando por sus intentos fallidos."""
    for key in [k for k in _fails if k.endswith(f":{email}")]:
        del _fails[key]
