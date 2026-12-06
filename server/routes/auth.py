"""/api/auth/* i /api/me."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.auth import issue_tokens, revoke, rotate
from server.db import User
from server.deps import current_user, get_db, is_admin

router = APIRouter(prefix="/api")


def user_json(request: Request, u: User) -> dict:
    return {"id": u.id, "email": u.email, "ime": u.ime, "trusted": u.trusted, "admin": is_admin(request, u),
            "salje_ispravke": u.salje_ispravke}


def _str(body: dict, key: str) -> str:
    v = body.get(key)
    if not isinstance(v, str) or not v:
        raise HTTPException(400, f"Nedostaje {key}")
    return v


@router.post("/auth/google")
def google_login(body: dict, request: Request, db: Session = Depends(get_db)):
    s = request.app.state.settings
    try:
        claims = request.app.state.verify_google(_str(body, "id_token"), s.google_client_id)
    except Exception:
        raise HTTPException(401, "Google prijava nije uspjela")
    if not claims.get("email_verified", False) or not claims.get("sub") or not claims.get("email"):
        raise HTTPException(401, "Google nalog nema potvrđen email")
    user = db.scalar(select(User).where(User.google_sub == claims["sub"]))
    if user is None:
        user = User(google_sub=claims["sub"], email=claims["email"].lower(), ime=claims.get("name", ""))
        db.add(user)
    else:
        user.email, user.ime = claims["email"].lower(), claims.get("name", user.ime)
    db.commit()
    return {**issue_tokens(db, s, user), "korisnik": user_json(request, user)}


@router.post("/auth/refresh")
def refresh(body: dict, request: Request, db: Session = Depends(get_db)):
    user, tokens = rotate(db, request.app.state.settings, _str(body, "refresh"))
    return {**tokens, "korisnik": user_json(request, user)}


@router.post("/auth/program")
def program_token(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Zaseban par tokena za program na računaru (web ga preda programu na 127.0.0.1); web zadržava svoj."""
    return {**issue_tokens(db, request.app.state.settings, user), "korisnik": user_json(request, user)}


@router.post("/auth/logout")
def logout(body: dict, db: Session = Depends(get_db)):
    revoke(db, _str(body, "refresh"))
    return {"ok": True}


@router.get("/me")
def me(request: Request, user: User = Depends(current_user)):
    return user_json(request, user)


@router.patch("/me")
def update_me(body: dict, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if set(body) - {"salje_ispravke", "ime"}:
        raise HTTPException(400, "Mogu se mijenjati samo ime i salje_ispravke")
    if "salje_ispravke" in body:
        if not isinstance(body["salje_ispravke"], bool):
            raise HTTPException(400, "salje_ispravke mora biti true ili false")
        user.salje_ispravke = body["salje_ispravke"]
    if "ime" in body:
        if not isinstance(body["ime"], str) or len(body["ime"]) > 200:
            raise HTTPException(400, "ime mora biti tekst do 200 znakova")
        user.ime = body["ime"]
    db.merge(user)
    db.commit()
    return user_json(request, db.get(User, user.id))
