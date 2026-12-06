"""Zajedničko za rute: sesija baze, prijavljeni korisnik, pravila vidljivosti."""
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.auth import user_from_access
from server.db import Collaborator, User, Version


def get_db(request: Request):
    db = request.app.state.sessions()
    try:
        yield db
    finally:
        db.close()


def _bearer(request: Request) -> str | None:
    h = request.headers.get("authorization", "")
    return h[7:].strip() if h.lower().startswith("bearer ") else None


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _bearer(request)
    if not token:
        raise HTTPException(401, "Potrebna je prijava")
    return user_from_access(db, request.app.state.settings, token)


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = _bearer(request)
    return user_from_access(db, request.app.state.settings, token) if token else None


def is_admin(request: Request, user: User) -> bool:
    return user.email.lower() in request.app.state.settings.admins


def require_admin(request: Request, user: User = Depends(current_user)) -> User:
    if not is_admin(request, user):
        raise HTTPException(404, "Nema te stranice")
    return user


def role(db: Session, v: Version, user: User | None) -> str | None:
    """vlasnik | kolaborator | pozvan | None."""
    if user is None:
        return None
    if v.owner_id == user.id:
        return "vlasnik"
    c = db.get(Collaborator, (v.id, user.id))
    if c is None:
        return None
    return "kolaborator" if c.prihvaceno else "pozvan"


def visible_version(db: Session, version_id: int, user: User | None) -> tuple[Version, str | None]:
    """Verzija koju korisnik smije vidjeti; tuđa privatna je 404 (ne otkriva se da postoji)."""
    v = db.get(Version, version_id)
    if v is None:
        raise HTTPException(404, "Nema te verzije")
    r = role(db, v, user)
    if not v.javno and r is None:
        raise HTTPException(404, "Nema te verzije")
    return v, r


def owned_version(db: Session, version_id: int, user: User) -> Version:
    v, r = visible_version(db, version_id, user)
    if r != "vlasnik":
        raise HTTPException(403, "Ovo može samo vlasnik verzije")
    return v


def user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))
