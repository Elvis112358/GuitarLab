"""Ispravke korisnika kao podaci za trening (akordi i vremena + otisak zvuka, nikad audio) i Elvisov pregled.

Otisak: {"korak": sekunde po okviru, "chroma": [[12 brojeva] po okviru], "bas": [tonska klasa 0–11 ili null po okviru]};
iz njega se pjesma ne može vratiti. TRUSTED korisnik → odmah referenca; ostalo čeka admina (na_pregledu).
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db import Correction, User
from server.deps import current_user, get_db, require_admin, visible_version
from server.routes.common import checked_youtube, finite, flag, integer, only, text

router = APIRouter(prefix="/api")
STATUSI = ("referenca", "na_pregledu", "odbijena")
MAX_AKORDA, MAX_OKVIRA = 5000, 30000


def _akordi(v) -> list[dict]:
    if not isinstance(v, list) or not 0 < len(v) <= MAX_AKORDA:
        raise HTTPException(400, f"akordi moraju biti lista (1–{MAX_AKORDA})")
    out, kraj = [], 0.0
    for a in v:
        if not isinstance(a, dict) or set(a) != {"od", "do", "akord"}:
            raise HTTPException(400, "akord ima od, do i akord")
        od, do = finite(a["od"], "od"), finite(a["do"], "do")
        label = a["akord"]
        if not isinstance(label, str) or not label.strip() or len(label) > 16:
            raise HTTPException(400, "akord mora biti oznaka (1–16 znakova)")
        if od < kraj or do <= od:
            raise HTTPException(400, "akordi moraju ići redom, bez preklapanja (od < do)")
        out.append({"od": od, "do": do, "akord": label.strip()})
        kraj = do
    return out


def _otisak(v) -> dict:
    if not isinstance(v, dict) or set(v) != {"korak", "chroma", "bas"}:
        raise HTTPException(400, "otisak ima samo korak, chroma i bas")
    korak = finite(v["korak"], "korak")
    if not 0.01 <= korak <= 2:
        raise HTTPException(400, "korak mora biti između 0,01 i 2 sekunde")
    ch, bas = v["chroma"], v["bas"]
    if not isinstance(ch, list) or not 0 < len(ch) <= MAX_OKVIRA:
        raise HTTPException(400, f"chroma mora imati 1–{MAX_OKVIRA} okvira")
    for row in ch:
        if not isinstance(row, list) or len(row) != 12:
            raise HTTPException(400, "chroma mora imati 12 brojeva po okviru")
        for x in row:
            finite(x, "chroma")
    if not isinstance(bas, list) or len(bas) != len(ch) or not all(
            b is None or (isinstance(b, int) and not isinstance(b, bool) and 0 <= b <= 11) for b in bas):
        raise HTTPException(400, "bas mora imati po okviru tonsku klasu 0–11 ili null")
    return {"korak": korak, "chroma": ch, "bas": bas}


def _summary(c: Correction, u: User) -> dict:
    return {"id": c.id, "status": c.status, "version_id": c.version_id, "model_verzija": c.model_verzija,
            "otisak_verzija": c.otisak_verzija, "akorda": len(c.akordi), "youtube": c.youtube,
            "created": c.created.isoformat(),
            "korisnik": {"id": u.id, "email": u.email, "ime": u.ime, "trusted": u.trusted}}


@router.post("/ispravke", status_code=201)
def send_correction(body: dict, request: Request, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    only(body, {"model_verzija", "otisak_verzija", "akordi", "otisak", "youtube", "version_id"})
    if not user.salje_ispravke:
        raise HTTPException(403, "Slanje ispravki za trening je isključeno u postavkama")
    vid = integer(body, "version_id", required=False)
    if vid is not None:
        visible_version(db, vid, user)
    ov = integer(body, "otisak_verzija")
    if ov < 1:
        raise HTTPException(400, "otisak_verzija mora biti najmanje 1")
    model, akordi, otisak = text(body, "model_verzija", 40), _akordi(body.get("akordi")), _otisak(body.get("otisak"))
    yt, yt_id, _ = checked_youtube(request, body)
    c = Correction(user_id=user.id, version_id=vid, model_verzija=model, otisak_verzija=ov, akordi=akordi,
                   otisak=otisak, youtube=yt, youtube_id=yt_id,
                   status="referenca" if user.trusted else "na_pregledu")
    db.add(c)
    db.commit()
    return {"id": c.id, "status": c.status}


# --- admin (Elvis); za ostale 404 ---
@router.get("/admin/ispravke")
def list_corrections(status: str = "na_pregledu", admin: User = Depends(require_admin),
                     db: Session = Depends(get_db)):
    if status not in STATUSI:
        raise HTTPException(400, f"status mora biti jedno od {STATUSI}")
    rows = db.execute(select(Correction, User).join(User, User.id == Correction.user_id)
                      .where(Correction.status == status).order_by(Correction.id)).all()
    return {"ispravke": [_summary(c, u) for c, u in rows]}


def _correction(db: Session, cid: int) -> Correction:
    c = db.get(Correction, cid)
    if c is None:
        raise HTTPException(404, "Nema te ispravke")
    return c


@router.get("/admin/ispravke/{cid}")
def get_correction(cid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    c = _correction(db, cid)
    return {**_summary(c, db.get(User, c.user_id)), "akordi": c.akordi, "otisak": c.otisak}


@router.post("/admin/ispravke/{cid}")
def review_correction(cid: int, body: dict, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    only(body, {"status"})
    if body.get("status") not in ("referenca", "odbijena"):
        raise HTTPException(400, "status mora biti referenca ili odbijena")
    c = _correction(db, cid)
    c.status = body["status"]
    db.commit()
    return _summary(c, db.get(User, c.user_id))


@router.post("/admin/korisnici/{uid}")
def set_trusted(uid: int, body: dict, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    only(body, {"trusted"})
    if "trusted" not in body:
        raise HTTPException(400, "Nedostaje trusted")
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "Nema tog korisnika")
    u.trusted = flag(body, "trusted", False)
    db.commit()
    return {"id": u.id, "email": u.email, "ime": u.ime, "trusted": u.trusted}
