"""Admin izvoz za trening: javne verzije (s tekstom) i ispravke korisnika koji nisu isključili korištenje za trening.

Sve odavde je samo potencijalna referenca: u ground_truth ulazi tek kad je Elvis pregleda u admin programu.
Redoslijed je redom izmjena (vrijeme, vrsta, id), a kursor je ključ zadnje poslate stavke: izmijenjena verzija ide
na kraj, pa se usred povlačenja ništa ne preskoči, a program kursor čuva za sljedeće povlačenje. Zadnja stranica
(„vise“: false) nosi i „aktivne“: sve verzije i ispravke koje sada smiju u izvoz, s glasovima i TRUSTED, da program
obriše iz keša ono što je korisnik isključio ili sakrio i osvježi poredak.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db import Correction, Song, User, Version
from server.deps import get_db, require_admin
from server.routes.common import votes
from server.routes.versions import current_doc

router = APIRouter(prefix="/api")
MAX_LIMIT, LIMIT = 100, 50


def _utc(t: datetime) -> datetime:
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _since(od: str | None) -> datetime | None:
    if od is None:
        return None
    try:
        return _utc(datetime.fromisoformat(od))
    except ValueError:
        raise HTTPException(400, "od mora biti ISO vrijeme (npr. 2026-12-06T10:00:00+00:00)")


KINDS = ("v", "c")


def _key(t: datetime, kind: str, i: int) -> tuple:
    return (_utc(t), KINDS.index(kind), i)


def _kursor(kursor: str | None) -> tuple | None:
    if kursor is None:
        return None
    try:
        t, kind, i = kursor.rsplit("|", 2)
        return (_utc(datetime.fromisoformat(t)), KINDS.index(kind), int(i))
    except ValueError:
        raise HTTPException(400, "Neispravan kursor")


def _kursor_text(key: tuple) -> str:
    return f"{key[0].isoformat()}|{KINDS[key[1]]}|{key[2]}"


def _who(u: User) -> dict:
    return {"id": u.id, "ime": u.ime, "trusted": u.trusted}


def _version(db: Session, v: Version, owner: User, ispravke: list[int]) -> dict:
    song = db.get(Song, v.song_id)
    return {"id": v.id, "song": {"id": song.id, "naziv": song.naziv, "izvodjac": song.izvodjac, "kljuc": song.kljuc},
            "vlasnik": _who(owner), "javno": v.javno, "tekst_javno": v.tekst_javno, "tonalitet": v.tonalitet,
            "bpm": v.bpm, "youtube": v.youtube, "youtube_id": v.youtube_id, "youtube_naslov": v.youtube_naslov,
            "revizija": v.revizija, "glasova": votes(db, "verzija", v.id), "azurirano": _utc(v.updated).isoformat(),
            "doc": current_doc(db, v), "beat_map": v.beat_map, "ispravke": ispravke}


def _correction(c: Correction, u: User) -> dict:
    return {"id": c.id, "version_id": c.version_id, "user": _who(u), "akordi": c.akordi, "otisak": c.otisak,
            "otisak_verzija": c.otisak_verzija, "model_verzija": c.model_verzija, "youtube": c.youtube,
            "youtube_id": c.youtube_id, "status": c.status, "created": _utc(c.created).isoformat()}


@router.get("/admin/izvoz")
def izvoz(od: str | None = None, kursor: str | None = None, limit: int = LIMIT,
          admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if not 1 <= limit <= MAX_LIMIT:
        raise HTTPException(400, f"limit mora biti 1–{MAX_LIMIT}")
    since, after = _since(od), _kursor(kursor)

    rows = db.execute(select(Version, User).join(User, User.id == Version.owner_id)
                      .where(Version.javno.is_(True), User.salje_ispravke.is_(True))).all()
    crows = db.execute(select(Correction, User).join(User, User.id == Correction.user_id)
                       .where(User.salje_ispravke.is_(True))).all()
    by_version: dict[int, list[int]] = {}
    for c, _ in sorted(crows, key=lambda x: x[0].id):
        if c.version_id is not None:
            by_version.setdefault(c.version_id, []).append(c.id)

    items = [(_key(v.updated, "v", v.id), v, u) for v, u in rows] +             [(_key(c.created, "c", c.id), c, u) for c, u in crows]
    if after is not None:
        items = [x for x in items if x[0] > after]
    elif since is not None:
        items = [x for x in items if x[0][0] > since]
    items.sort(key=lambda x: x[0])
    page, more = items[:limit], len(items) > limit

    out_v = [_version(db, x, u, by_version.get(x.id, [])) for key, x, u in page if key[1] == 0]
    out_c = [_correction(x, u) for key, x, u in page if key[1] == 1]
    last = page[-1][0] if page else after
    out = {"verzije": out_v, "ispravke": out_c, "vise": more,
           "kursor": _kursor_text(last) if last else kursor,
           "do": last[0].isoformat() if last else (since.isoformat() if since else None)}
    if not more:
        out["aktivne"] = {
            "verzije": [{"id": v.id, "revizija": v.revizija, "glasova": votes(db, "verzija", v.id), "trusted": u.trusted}
                        for v, u in sorted(rows, key=lambda x: x[0].id)],
            "ispravke": sorted(c.id for c, _ in crows)}
    return out
