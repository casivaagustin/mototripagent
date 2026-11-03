"""Auth interna (ADR-0008, F-01): argon2 + JWT en cookie httpOnly."""

import datetime as dt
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
MAX_FAILS, FAIL_WINDOW_S = 5, 15 * 60

hasher = PasswordHash.recommended()
# ponytail: límite de intentos en memoria (un solo proceso); pasar a Postgres/Redis si hay réplicas
_fails: dict[str, list[float]] = defaultdict(list)


def make_token(user_id: int) -> str:
    exp = dt.datetime.now(dt.UTC) + dt.timedelta(days=SESSION_DAYS)
    return jwt.encode({"sub": str(user_id), "exp": exp}, config.SECRET_KEY, algorithm="HS256")


def set_session(response, user_id: int):
    response.set_cookie(
        COOKIE, make_token(user_id), max_age=SESSION_DAYS * 86400,
        httponly=True, samesite="lax", secure=config.ENV == "prod",
    )


def current_user(session: str | None = Cookie(default=None), db: Session = Depends(get_db)) -> User:
    if not session:
        raise HTTPException(401, "no autenticado")
    try:
        user_id = int(jwt.decode(session, config.SECRET_KEY, algorithms=["HS256"])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "sesión inválida")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(401, "sesión inválida")
    return user


def check_rate_limit(key: str):
    now = time.time()
    _fails[key] = [t for t in _fails[key] if now - t < FAIL_WINDOW_S]
    if len(_fails[key]) >= MAX_FAILS:
        raise HTTPException(429, "demasiados intentos, probá en unos minutos")


def record_fail(key: str):
    _fails[key].append(time.time())
