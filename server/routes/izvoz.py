"""Admin izvoz za trening: javne verzije (s tekstom) i ispravke korisnika koji nisu isključili korištenje za trening.

Sve odavde je samo potencijalna referenca: u ground_truth ulazi tek kad je Elvis pregleda u admin programu.
Straničenje: kursor je pomak u jednoj listi (prvo verzije, pa ispravke), nad istim redoslijedom; „do“ je najnovije
vrijeme u cijelom skupu za dati „od“, pa ga program pamti za sljedeće povlačenje.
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


def _offset(kursor: str | None) -> int:
    if kursor is None:
        return 0
    if not kursor.isdigit():
        raise HTTPException(400, "Neispravan kursor")
    return int(kursor)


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
    since, start = _since(od), _offset(kursor)
    fresh = (lambda t: since is None or _utc(t) > since)

    rows = db.execute(select(Version, User).join(User, User.id == Version.owner_id)
                      .where(Version.javno.is_(True), User.salje_ispravke.is_(True))).all()
    versions = [(v, u, votes(db, "verzija", v.id)) for v, u in rows if fresh(v.updated)]
    versions.sort(key=lambda x: (not x[1].trusted, -x[2], -_utc(x[0].updated).timestamp(), x[0].id))

    crows = db.execute(select(Correction, User).join(User, User.id == Correction.user_id)
                       .where(User.salje_ispravke.is_(True))).all()
    corrections = [(c, u) for c, u in crows if fresh(c.created)]
    corrections.sort(key=lambda x: (not x[1].trusted, -_utc(x[0].created).timestamp(), x[0].id))

    by_version: dict[int, list[int]] = {}
    for c, _ in corrections:
        if c.version_id is not None:
            by_version.setdefault(c.version_id, []).append(c.id)

    times = [_utc(v.updated) for v, _, _ in versions] + [_utc(c.created) for c, _ in corrections]
    items = [("v", x) for x in versions] + [("c", x) for x in corrections]
    page = items[start:start + limit]
    out_v = [_version(db, x[0], x[1], by_version.get(x[0].id, [])) for k, x in page if k == "v"]
    out_c = [_correction(x[0], x[1]) for k, x in page if k == "c"]
    nxt = start + limit
    return {"verzije": out_v, "ispravke": out_c,
            "do": max(times).isoformat() if times else (since.isoformat() if since else None),
            "kursor": str(nxt) if nxt < len(items) else None}
