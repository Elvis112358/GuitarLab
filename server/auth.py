"""Prijava: Google ID token → naš access JWT (kratak) + refresh token (30 dana, rotira se; u bazi samo sha256).

Iskorišten refresh token koji se ponovo pojavi znači da ga je neko ukrao: poništavaju se svi tokeni korisnika.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from server.config import ServerSettings
from server.db import RefreshToken, User, now

ALG = "HS256"


def google_verifier(token: str, client_id: str) -> dict:
    """Prava provjera (mreža: Googleovi javni ključevi). U testovima se zamjenjuje lažnom."""
    from google.auth.transport import requests as grequests
    from google.oauth2 import id_token

    claims = id_token.verify_oauth2_token(token, grequests.Request(), client_id)
    if claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise ValueError("pogrešan izdavač")
    return claims


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_tokens(db: Session, s: ServerSettings, user: User) -> dict:
    t = now()
    access = jwt.encode({"sub": str(user.id), "iat": int(t.timestamp()),
                         "exp": int((t + timedelta(minutes=s.access_minutes)).timestamp())}, s.secret, algorithm=ALG)
    refresh = secrets.token_urlsafe(32)
    db.add(RefreshToken(user_id=user.id, token_hash=_hash(refresh), expires=t + timedelta(days=s.refresh_days)))
    db.commit()
    return {"access": access, "refresh": refresh}


def user_from_access(db: Session, s: ServerSettings, token: str) -> User:
    try:
        claims = jwt.decode(token, s.secret, algorithms=[ALG], options={"require": ["exp", "sub"]})
        user = db.get(User, int(claims["sub"]))
    except (jwt.PyJWTError, ValueError):
        user = None
    if user is None:
        raise HTTPException(401, "Prijava je istekla; prijavi se ponovo")
    return user


REUSE_GRACE_S = 30


def _aware(t: datetime) -> datetime:
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)  # SQLite vraća vrijeme bez zone


def rotate(db: Session, s: ServerSettings, refresh: str) -> tuple[User, dict]:
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == _hash(refresh)))
    if row is None:
        raise HTTPException(401, "Prijava je istekla; prijavi se ponovo")
    if row.used:
        # Zamijenjen token ponovo, poslije kratkog perioda: neko ga je ukrao → poništi sve tokene korisnika.
        # Odmah poslije rotacije (izgubljen odgovor, dupli klik) ili poslije odjave samo se odbije.
        replaced = _aware(row.zamijenjen) if row.zamijenjen else None
        if replaced is not None and now() - replaced > timedelta(seconds=REUSE_GRACE_S):
            db.execute(update(RefreshToken).where(RefreshToken.user_id == row.user_id).values(used=True))
            db.commit()
            raise HTTPException(401, "Prijava je poništena; prijavi se ponovo")
        raise HTTPException(401, "Prijava je istekla; prijavi se ponovo")
    if _aware(row.expires) < now():
        raise HTTPException(401, "Prijava je istekla; prijavi se ponovo")
    row.used, row.zamijenjen = True, now()
    user = db.get(User, row.user_id)
    return user, issue_tokens(db, s, user)


def revoke(db: Session, refresh: str) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.token_hash == _hash(refresh)).values(used=True))
    db.commit()
