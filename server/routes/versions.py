"""Pjesme i verzije: /api/songs, /api/versions (+ doc, revizije, vraćanje), /api/my/versions."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.db import Collaborator, Revision, Song, User, Version, Vote, now
from server.deps import current_user, get_db, optional_user, owned_version, role, visible_version
from server.doc import DocError, song_key, strip_lyrics, validate_doc
from server.routes.common import beat_map, bpm, checked_youtube, flag, integer, only, person, text, voted, votes

router = APIRouter(prefix="/api")
_CREATE = {"naziv", "izvodjac", "doc", "javno", "tekst_javno", "tonalitet", "bpm", "youtube", "beat_map"}
_PATCH = {"javno", "tekst_javno", "tonalitet", "bpm", "youtube", "beat_map"}


def _doc(raw) -> dict:
    try:
        return validate_doc(raw)
    except DocError as e:
        raise HTTPException(400, str(e))


def _key(body: dict) -> str | None:
    v = body.get("tonalitet")
    if v is not None and (not isinstance(v, str) or not 0 < len(v) <= 12):
        raise HTTPException(400, "tonalitet mora biti kratka oznaka (npr. Am)")
    return v


def current_doc(db: Session, v: Version) -> dict:
    return db.scalar(select(Revision.doc).where(Revision.version_id == v.id, Revision.broj == v.revizija))


def add_revision(db: Session, v: Version, d: dict, author: User, poruka: str = "") -> int:
    v.revizija += 1
    v.updated = now()
    db.add(Revision(version_id=v.id, broj=v.revizija, doc=d, author_id=author.id, poruka=poruka))
    return v.revizija


def version_json(db: Session, v: Version, user: User | None, r: str | None, with_doc: bool = True) -> dict:
    song = db.get(Song, v.song_id)
    out = {"id": v.id, "song": {"id": song.id, "naziv": song.naziv, "izvodjac": song.izvodjac},
           "vlasnik": person(db.get(User, v.owner_id)), "javno": v.javno, "tekst_javno": v.tekst_javno,
           "tonalitet": v.tonalitet, "bpm": v.bpm, "youtube": v.youtube, "youtube_id": v.youtube_id,
           "youtube_naslov": v.youtube_naslov, "revizija": v.revizija,
           "glasova": votes(db, "verzija", v.id), "moj_glas": voted(db, user, "verzija", v.id), "uloga": r,
           "azurirano": v.updated.isoformat()}
    if with_doc:
        d = current_doc(db, v)
        out["doc"] = d if v.tekst_javno or r in ("vlasnik", "kolaborator") else strip_lyrics(d)
        out["beat_map"] = v.beat_map
    return out


@router.post("/versions", status_code=201)
def create_version(body: dict, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    only(body, _CREATE)
    naziv, izvodjac = text(body, "naziv", 200), text(body, "izvodjac", 200)
    d = _doc(body.get("doc"))
    key, b, bm = _key(body), bpm(body), beat_map(body)
    yt, yt_id, yt_title = checked_youtube(request, body)  # mreža: poslije provjere ostalih polja, prije upisa
    k = song_key(izvodjac, naziv)
    song = db.scalar(select(Song).where(Song.kljuc == k))
    if song is None:
        song = Song(kljuc=k, naziv=naziv, izvodjac=izvodjac)
        db.add(song)
        db.flush()
    v = Version(song_id=song.id, owner_id=user.id, javno=flag(body, "javno", False),
                tekst_javno=flag(body, "tekst_javno", True), tonalitet=key, bpm=b,
                youtube=yt, youtube_id=yt_id, youtube_naslov=yt_title, beat_map=bm, revizija=1)
    db.add(v)
    db.flush()
    db.add(Revision(version_id=v.id, broj=1, doc=d, author_id=user.id, poruka="Objava"))
    db.commit()
    return {"id": v.id, "song_id": song.id, "revizija": 1}


@router.get("/versions/{vid}")
def get_version(vid: int, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    v, r = visible_version(db, vid, user)
    return version_json(db, v, user, r)


@router.patch("/versions/{vid}")
def patch_version(vid: int, body: dict, request: Request, user: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    v = owned_version(db, vid, user)
    only(body, _PATCH)
    if "javno" in body:
        v.javno = flag(body, "javno", v.javno)
    if "tekst_javno" in body:
        v.tekst_javno = flag(body, "tekst_javno", v.tekst_javno)
    if "tonalitet" in body:
        v.tonalitet = _key(body)
    if "bpm" in body:
        v.bpm = bpm(body)
    if "youtube" in body:
        if body["youtube"] is None:
            raise HTTPException(400, "YouTube link snimka je obavezan")
        v.youtube, v.youtube_id, v.youtube_naslov = checked_youtube(request, body)
    if "beat_map" in body:
        v.beat_map = beat_map(body)
    v.updated = now()
    db.commit()
    return version_json(db, v, user, "vlasnik", with_doc=False)


@router.delete("/versions/{vid}")
def delete_version(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = owned_version(db, vid, user)
    db.execute(Vote.__table__.delete().where(Vote.vrsta == "verzija", Vote.target_id == v.id))
    db.delete(v)
    db.commit()
    return {"ok": True}


@router.put("/versions/{vid}/doc")
def put_doc(vid: int, body: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = owned_version(db, vid, user)
    only(body, {"doc", "osnova", "poruka"})
    d = _doc(body.get("doc"))
    if integer(body, "osnova") != v.revizija:
        raise HTTPException(409, "Dokument je u međuvremenu promijenjen; učitaj zadnju reviziju")
    n = add_revision(db, v, d, user, text(body, "poruka", 300, required=False))
    db.commit()
    return {"revizija": n}


def _editor_role(db: Session, vid: int, user: User) -> Version:
    v, r = visible_version(db, vid, user)
    if r not in ("vlasnik", "kolaborator"):
        raise HTTPException(403, "Istoriju izmjena vide vlasnik i kolaboratori")
    return v


@router.get("/versions/{vid}/revisions")
def revisions(vid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = _editor_role(db, vid, user)
    rows = db.scalars(select(Revision).where(Revision.version_id == v.id).order_by(Revision.broj.desc())).all()
    return {"revizije": [{"broj": r.broj, "poruka": r.poruka, "autor": person(db.get(User, r.author_id)),
                          "vrijeme": r.created.isoformat()} for r in rows]}


def _revision(db: Session, v: Version, broj: int) -> Revision:
    rev = db.scalar(select(Revision).where(Revision.version_id == v.id, Revision.broj == broj))
    if rev is None:
        raise HTTPException(404, "Nema te revizije")
    return rev


@router.get("/versions/{vid}/revisions/{broj}")
def revision(vid: int, broj: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = _editor_role(db, vid, user)
    return {"broj": broj, "doc": _revision(db, v, broj).doc}


@router.post("/versions/{vid}/revert")
def revert(vid: int, body: dict, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v = owned_version(db, vid, user)
    only(body, {"broj"})
    broj = integer(body, "broj")
    n = add_revision(db, v, _revision(db, v, broj).doc, user, f"Vraćena revizija {broj}")
    db.commit()
    return {"revizija": n}


def _version_votes():
    return (select(Version.id.label("vid"), Version.song_id, func.count(Vote.user_id).label("n"))
            .outerjoin(Vote, (Vote.vrsta == "verzija") & (Vote.target_id == Version.id))
            .where(Version.javno.is_(True)).group_by(Version.id).subquery())


@router.get("/songs")
def songs(q: str = "", stranica: int = 0, db: Session = Depends(get_db)):
    vv = _version_votes()
    rows = db.execute(select(Song, vv.c.vid, vv.c.n).join(vv, vv.c.song_id == Song.id)).all()
    cards: dict[int, dict] = {}
    needle = song_key("", q).strip("|") if q.strip() else ""
    for song, vid, n in rows:
        if needle and needle not in song.kljuc.replace("|", " "):
            continue
        c = cards.setdefault(song.id, {"id": song.id, "naziv": song.naziv, "izvodjac": song.izvodjac, "verzija": 0,
                                       "glasova": -1, "verzija_id": None})
        c["verzija"] += 1
        if n > c["glasova"] or (n == c["glasova"] and vid < c["verzija_id"]):
            c["glasova"], c["verzija_id"] = n, vid
    out = sorted(cards.values(), key=lambda c: (-c["glasova"], c["naziv"].casefold()))
    return {"pjesme": out[stranica * 50:(stranica + 1) * 50]}


@router.get("/songs/{sid}")
def song(sid: int, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    s = db.get(Song, sid)
    if s is None:
        raise HTTPException(404, "Nema te pjesme")
    out = []
    for v in db.scalars(select(Version).where(Version.song_id == sid)).all():
        r = role(db, v, user)
        if v.javno or r is not None:
            out.append(version_json(db, v, user, r, with_doc=False))
    if not out:
        raise HTTPException(404, "Nema te pjesme")
    out.sort(key=lambda x: (-x["glasova"], x["id"]))
    return {"pjesma": {"id": s.id, "naziv": s.naziv, "izvodjac": s.izvodjac}, "verzije": out}


@router.get("/my/versions")
def my_versions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    own = db.scalars(select(Version).where(Version.owner_id == user.id)).all()
    collab_ids = db.scalars(select(Collaborator.version_id).where(Collaborator.user_id == user.id)).all()
    collab = db.scalars(select(Version).where(Version.id.in_(collab_ids))).all() if collab_ids else []
    out = [version_json(db, v, user, role(db, v, user), with_doc=False) for v in [*own, *collab]]
    out.sort(key=lambda x: x["azurirano"], reverse=True)
    return {"verzije": out}
