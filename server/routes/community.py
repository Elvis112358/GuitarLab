"""Zajednica: glasovi, komentari na dio pjesme, kolekcije, obavještenja."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from server.db import (Collection, CollectionItem, CollectionMember, Comment, Notification, User, Version, Vote)
from server.deps import current_user, get_db, optional_user, user_by_email, visible_version
from server.routes.common import integer, notify, only, person, text, voted, votes

router = APIRouter(prefix="/api")
VIS = ("privatna", "javna", "zajednicka")


# --- glasovi ---
def _vote_target(db: Session, body: dict, user: User) -> tuple[str, int, int]:
    only(body, {"vrsta", "id"})
    vrsta, tid = body.get("vrsta"), integer(body, "id")
    if vrsta == "verzija":
        v, _ = visible_version(db, tid, user)
        owner = v.owner_id
    elif vrsta == "komentar":
        c = db.get(Comment, tid)
        if c is None:
            raise HTTPException(404, "Nema tog komentara")
        visible_version(db, c.version_id, user)
        owner = c.author_id
    else:
        raise HTTPException(400, "vrsta mora biti verzija ili komentar")
    return vrsta, tid, owner


@router.put("/votes")
def vote(body: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    vrsta, tid, owner = _vote_target(db, body, user)
    if owner == user.id:
        raise HTTPException(400, "Ne može se glasati za svoje")
    if db.get(Vote, (user.id, vrsta, tid)) is None:
        db.add(Vote(user_id=user.id, vrsta=vrsta, target_id=tid))
        notify(db, owner, "glas", za=vrsta, id=tid)
        db.commit()
    return {"glasova": votes(db, vrsta, tid), "moj_glas": True}


@router.delete("/votes/{vrsta}/{tid}")
def unvote(vrsta: str, tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    vrsta, tid, _ = _vote_target(db, {"vrsta": vrsta, "id": tid}, user)
    row = db.get(Vote, (user.id, vrsta, tid))
    if row is not None:
        db.delete(row)
        db.commit()
    return {"glasova": votes(db, vrsta, tid), "moj_glas": False}


# --- komentari ---
def comment_json(db: Session, c: Comment, user: User | None) -> dict:
    return {"id": c.id, "autor": person(db.get(User, c.author_id)), "dio": c.dio, "takt": c.takt, "tekst": c.tekst,
            "glasova": votes(db, "komentar", c.id), "moj_glas": voted(db, user, "komentar", c.id),
            "vrijeme": c.created.isoformat()}


@router.post("/versions/{vid}/comments", status_code=201)
def add_comment(vid: int, body: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v, _ = visible_version(db, vid, user)
    only(body, {"dio", "takt", "tekst"})
    c = Comment(version_id=v.id, author_id=user.id, dio=integer(body, "dio", required=False),
                takt=integer(body, "takt", required=False), tekst=text(body, "tekst", 2000))
    db.add(c)
    if v.owner_id != user.id:
        notify(db, v.owner_id, "komentar", verzija=v.id, od=user.ime)
    db.commit()
    return comment_json(db, c, user)


@router.get("/versions/{vid}/comments")
def comments(vid: int, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    v, _ = visible_version(db, vid, user)
    rows = db.scalars(select(Comment).where(Comment.version_id == v.id).order_by(Comment.id)).all()
    return {"komentari": [comment_json(db, c, user) for c in rows]}


@router.delete("/comments/{cid}")
def delete_comment(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(Comment, cid)
    v = db.get(Version, c.version_id) if c else None
    if c is None or (c.author_id != user.id and v.owner_id != user.id):  # autor ili vlasnik verzije
        raise HTTPException(404, "Nema tog komentara")
    db.execute(Vote.__table__.delete().where(Vote.vrsta == "komentar", Vote.target_id == c.id))
    db.delete(c)
    db.commit()
    return {"ok": True}


# --- kolekcije ---
def _can_see(db: Session, col: Collection, user: User | None) -> bool:
    if col.vidljivost == "javna" or (user and col.owner_id == user.id):
        return True
    return bool(user and col.vidljivost == "zajednicka" and db.get(CollectionMember, (col.id, user.id)))


def _collection(db: Session, cid: int, user: User | None, edit: bool = False) -> Collection:
    col = db.get(Collection, cid)
    if col is None or not _can_see(db, col, user):
        raise HTTPException(404, "Nema te kolekcije")
    if edit and not (user and (col.owner_id == user.id or col.vidljivost == "zajednicka")):
        raise HTTPException(403, "Ovu kolekciju mijenja samo vlasnik")
    return col


def collection_json(db: Session, col: Collection, user: User | None) -> dict:
    items = []
    for vid in db.scalars(select(CollectionItem.version_id).where(CollectionItem.collection_id == col.id)).all():
        v = db.get(Version, vid)
        if v and (v.javno or (user and v.owner_id == user.id)):
            from server.routes.versions import version_json
            from server.deps import role
            items.append(version_json(db, v, user, role(db, v, user), with_doc=False))
    return {"id": col.id, "naziv": col.naziv, "vidljivost": col.vidljivost, "vlasnik": person(db.get(User, col.owner_id)),
            "verzije": items}


@router.post("/collections", status_code=201)
def create_collection(body: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    only(body, {"naziv", "vidljivost"})
    vis = body.get("vidljivost", "privatna")
    if vis not in VIS:
        raise HTTPException(400, f"vidljivost mora biti jedno od {VIS}")
    col = Collection(owner_id=user.id, naziv=text(body, "naziv", 120), vidljivost=vis)
    db.add(col)
    db.commit()
    return collection_json(db, col, user)


@router.get("/collections")
def my_collections(user: User = Depends(current_user), db: Session = Depends(get_db)):
    member = db.scalars(select(CollectionMember.collection_id).where(CollectionMember.user_id == user.id)).all()
    rows = db.scalars(select(Collection).where((Collection.owner_id == user.id) | Collection.id.in_(member))).all()
    return {"kolekcije": [collection_json(db, c, user) for c in rows]}


@router.get("/collections/{cid}")
def get_collection(cid: int, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    return collection_json(db, _collection(db, cid, user), user)


@router.post("/collections/{cid}/items")
def add_item(cid: int, body: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    col = _collection(db, cid, user, edit=True)
    only(body, {"verzija"})
    v, _ = visible_version(db, integer(body, "verzija"), user)
    if db.get(CollectionItem, (col.id, v.id)) is None:
        db.add(CollectionItem(collection_id=col.id, version_id=v.id))
        db.commit()
    return collection_json(db, col, user)


@router.delete("/collections/{cid}/items/{vid}")
def remove_item(cid: int, vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    col = _collection(db, cid, user, edit=True)
    row = db.get(CollectionItem, (col.id, vid))
    if row is not None:
        db.delete(row)
        db.commit()
    return collection_json(db, col, user)


@router.post("/collections/{cid}/members")
def add_member(cid: int, body: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    col = _collection(db, cid, user)
    if col.owner_id != user.id or col.vidljivost != "zajednicka":
        raise HTTPException(403, "Članove dodaje vlasnik zajedničke kolekcije")
    only(body, {"email"})
    other = user_by_email(db, text(body, "email", 320))
    if other is None:
        raise HTTPException(404, "Nema korisnika s tim emailom")
    if other.id != user.id and db.get(CollectionMember, (col.id, other.id)) is None:
        db.add(CollectionMember(collection_id=col.id, user_id=other.id))
        notify(db, other.id, "kolekcija", kolekcija=col.id, od=user.ime)
        db.commit()
    return {"ok": True}


@router.delete("/collections/{cid}")
def delete_collection(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    col = _collection(db, cid, user)
    if col.owner_id != user.id:
        raise HTTPException(403, "Kolekciju briše vlasnik")
    db.delete(col)
    db.commit()
    return {"ok": True}


# --- obavještenja ---
@router.get("/notifications")
def notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id)
                      .order_by(Notification.id.desc()).limit(100)).all()
    return {"obavjestenja": [{"id": n.id, "vrsta": n.vrsta, "podaci": n.podaci, "procitano": n.procitano,
                              "vrijeme": n.created.isoformat()} for n in rows],
            "neprocitano": sum(1 for n in rows if not n.procitano)}


@router.post("/notifications/procitano")
def mark_read(body: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    only(body, {"ids"})
    q = update(Notification).where(Notification.user_id == user.id)
    ids = body.get("ids")
    if ids is not None:
        if not isinstance(ids, list) or not all(isinstance(i, int) for i in ids):
            raise HTTPException(400, "ids mora biti lista brojeva")
        q = q.where(Notification.id.in_(ids))
    db.execute(q.values(procitano=True))
    db.commit()
    return {"ok": True}
