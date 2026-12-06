"""Saradnja: kolaboratori (poziv po emailu naloga) i prijedlozi akorada po taktu; o prijedlogu odlučuje vlasnik."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db import Collaborator, Proposal, Song, User, Version
from server.deps import current_user, get_db, owned_version, user_by_email, visible_version
from server.doc import DocError, StaleError, apply_change, bar, bar_context
from server.routes.common import integer, notify, only, person, text
from server.routes.versions import add_revision, current_doc

router = APIRouter(prefix="/api")


@router.post("/versions/{vid}/collaborators")
def invite(vid: int, body: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = owned_version(db, vid, user)
    only(body, {"email"})
    other = user_by_email(db, text(body, "email", 320))
    if other is None:
        raise HTTPException(404, "Nema korisnika s tim emailom (mora se bar jednom prijaviti)")
    if other.id == user.id:
        raise HTTPException(400, "Vlasnik ne može biti svoj kolaborator")
    if db.get(Collaborator, (v.id, other.id)) is None:
        db.add(Collaborator(version_id=v.id, user_id=other.id))
        notify(db, other.id, "poziv", verzija=v.id, od=user.ime)
    db.commit()
    return {"ok": True}


@router.get("/versions/{vid}/collaborators")
def collaborators(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v, r = visible_version(db, vid, user)
    if r not in ("vlasnik", "kolaborator"):
        raise HTTPException(403, "Kolaboratore vide vlasnik i kolaboratori")
    rows = db.scalars(select(Collaborator).where(Collaborator.version_id == v.id)).all()
    return {"kolaboratori": [{**person(db.get(User, c.user_id)), "prihvaceno": c.prihvaceno} for c in rows]}


@router.post("/versions/{vid}/collaborators/prihvati")
def accept_invite(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(Collaborator, (vid, user.id))
    if c is None:
        raise HTTPException(404, "Nema poziva za ovu verziju")
    c.prihvaceno = True
    notify(db, db.get(Version, vid).owner_id, "kolaborator_prihvatio", verzija=vid, ko=user.ime)
    db.commit()
    return {"ok": True}


@router.delete("/versions/{vid}/collaborators/{uid}")
def remove_collaborator(vid: int, uid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = db.get(Version, vid)
    c = db.get(Collaborator, (vid, uid))
    if v is None or c is None or (v.owner_id != user.id and uid != user.id):  # vlasnik uklanja, kolaborator odlazi
        raise HTTPException(404, "Nema tog kolaboratora")
    db.delete(c)
    db.commit()
    return {"ok": True}


def proposal_json(db: Session, p: Proposal) -> dict:
    return {"id": p.id, "verzija": p.version_id, "autor": person(db.get(User, p.author_id)), "dio": p.dio,
            "takt": p.takt, "stari": p.stari, "novi": p.novi, "obrazlozenje": p.obrazlozenje, "status": p.status,
            "razlog": p.razlog, "vrijeme": p.created.isoformat()}


@router.post("/versions/{vid}/proposals", status_code=201)
def propose(vid: int, body: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v, r = visible_version(db, vid, user)
    if r != "kolaborator":
        raise HTTPException(403, "Prijedloge šalju kolaboratori (vlasnik mijenja direktno)")
    only(body, {"dio", "takt", "novi", "obrazlozenje"})
    dio, takt = integer(body, "dio"), integer(body, "takt")
    novi = body.get("novi")
    d = current_doc(db, v)
    try:
        stari = bar(d, dio, takt)["akordi"]
        apply_change(d, dio, takt, stari, novi)  # provjera oznaka
    except DocError as e:
        raise HTTPException(400, str(e))
    if novi == stari:
        raise HTTPException(400, "Prijedlog je isti kao trenutni akordi")
    p = Proposal(version_id=v.id, author_id=user.id, dio=dio, takt=takt, stari=stari, novi=novi,
                 kontekst=bar_context(d, dio, takt),
                 obrazlozenje=text(body, "obrazlozenje", 2000, required=False))
    db.add(p)
    notify(db, v.owner_id, "prijedlog", verzija=v.id, od=user.ime)
    db.commit()
    return proposal_json(db, p)


@router.get("/versions/{vid}/proposals")
def proposals(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v, r = visible_version(db, vid, user)
    q = select(Proposal).where(Proposal.version_id == v.id)
    if r == "kolaborator":
        q = q.where(Proposal.author_id == user.id)  # kolaborator vidi svoje prijedloge i njihov status
    elif r != "vlasnik":
        raise HTTPException(403, "Prijedloge vide vlasnik i kolaboratori")
    return {"prijedlozi": [proposal_json(db, p) for p in db.scalars(q.order_by(Proposal.id)).all()]}


def _owner_proposal(db: Session, pid: int, user: User) -> tuple[Proposal, Version]:
    p = db.get(Proposal, pid)
    if p is None:
        raise HTTPException(404, "Nema tog prijedloga")
    v = owned_version(db, p.version_id, user)
    if p.status != "na_cekanju":
        raise HTTPException(409, "O prijedlogu je već odlučeno")
    return p, v


@router.post("/proposals/{pid}/usvoji")
def accept(pid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p, v = _owner_proposal(db, pid, user)
    try:
        d = apply_change(current_doc(db, v), p.dio, p.takt, p.stari, p.novi, p.kontekst)
    except StaleError:
        raise HTTPException(409, "Takt je u međuvremenu promijenjen; prijedlog je zastario")
    except DocError as e:
        raise HTTPException(409, f"Prijedlog se više ne može primijeniti: {e}")
    n = add_revision(db, v, d, user, f"Usvojen prijedlog: {' '.join(p.stari)} → {' '.join(p.novi)}")
    p.status = "usvojen"
    notify(db, p.author_id, "prijedlog_usvojen", verzija=v.id, prijedlog=p.id)
    for other in db.scalars(select(Proposal).where(Proposal.version_id == v.id, Proposal.dio == p.dio,
                                                   Proposal.takt == p.takt, Proposal.status == "na_cekanju",
                                                   Proposal.id != p.id)).all():
        other.status, other.razlog = "odbijen", "Za ovaj takt je usvojen drugi prijedlog"
        notify(db, other.author_id, "prijedlog_odbijen", verzija=v.id, prijedlog=other.id)
    db.commit()
    return {"revizija": n, "prijedlog": proposal_json(db, p)}


@router.post("/proposals/{pid}/odbij")
def reject(pid: int, body: dict | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p, v = _owner_proposal(db, pid, user)
    body = body or {}
    only(body, {"razlog"})
    p.status, p.razlog = "odbijen", text(body, "razlog", 200, required=False)
    notify(db, p.author_id, "prijedlog_odbijen", verzija=v.id, prijedlog=p.id)
    db.commit()
    return proposal_json(db, p)


@router.get("/my/proposals")
def my_proposals(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Prijedlozi na čekanju na mojim verzijama (odlučujem ja) i moji prijedlozi sa statusom."""
    def item(p: Proposal) -> dict:
        v = db.get(Version, p.version_id)
        s = db.get(Song, v.song_id)
        return {**proposal_json(db, p), "pjesma": {"naziv": s.naziv, "izvodjac": s.izvodjac}}

    waiting = db.scalars(select(Proposal).join(Version, Version.id == Proposal.version_id)
                         .where(Version.owner_id == user.id, Proposal.status == "na_cekanju")
                         .order_by(Proposal.id)).all()
    mine = db.scalars(select(Proposal).where(Proposal.author_id == user.id)
                      .order_by(Proposal.id.desc()).limit(100)).all()
    return {"na_cekanju": [item(p) for p in waiting], "moji": [item(p) for p in mine]}
