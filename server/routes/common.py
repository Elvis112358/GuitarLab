"""Pomoćno za rute: provjera polja tijela zahtjeva i obavještenja."""
import math
import re

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.db import Notification, User, Vote

_YOUTUBE = re.compile(r"^https://(www\.|m\.|music\.)?(youtube\.com/|youtu\.be/)[\w\-?=&/.%]{1,200}$")


def only(body: dict, allowed: set[str]) -> None:
    if not isinstance(body, dict):
        raise HTTPException(400, "Očekujem JSON objekat")
    extra = set(body) - allowed
    if extra:
        raise HTTPException(400, f"Nepoznata polja: {sorted(extra)}")


def text(body: dict, key: str, max_len: int, required: bool = True, default: str = "") -> str:
    v = body.get(key, None)
    if v is None and not required:
        return default
    if not isinstance(v, str) or not v.strip() or len(v) > max_len:
        raise HTTPException(400, f"{key} mora biti tekst (1–{max_len} znakova)")
    return v.strip()


def flag(body: dict, key: str, default: bool) -> bool:
    v = body.get(key, default)
    if not isinstance(v, bool):
        raise HTTPException(400, f"{key} mora biti true ili false")
    return v


def integer(body: dict, key: str, required: bool = True) -> int | None:
    v = body.get(key)
    if v is None and not required:
        return None
    if not isinstance(v, int) or isinstance(v, bool) or v < 0:
        raise HTTPException(400, f"{key} mora biti nenegativan cijeli broj")
    return v


def finite(v, name: str) -> float:
    """Broj koji nije NaN ni beskonačan (JSON parser ih prima, a Postgres ih ne može spremiti)."""
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        raise HTTPException(400, f"{name} mora biti broj")
    return float(v)


def checked_youtube(request, body: dict, required: bool = True) -> tuple[str, str, str] | None:
    """YouTube link snimka (link, ID videa, naslov): format, pa postojanje preko app.state.verify_youtube."""
    from server.youtube import YoutubeMissing, YoutubeUnavailable, video_id

    v = body.get("youtube")
    if v is None:
        if required:
            raise HTTPException(400, "YouTube link snimka je obavezan")
        return None
    vid = video_id(v) if isinstance(v, str) and _YOUTUBE.match(v) else None
    if vid is None:
        raise HTTPException(400, "youtube mora biti link na YouTube video (youtube.com ili youtu.be)")
    try:
        title = request.app.state.verify_youtube(v)
    except YoutubeMissing:
        raise HTTPException(400, "Video ne postoji ili nije javan") from None
    except YoutubeUnavailable:
        raise HTTPException(503, "Provjera YouTube linka nije uspjela, pokušaj ponovo") from None
    return v, vid, title


def bpm(body: dict) -> float | None:
    v = body.get("bpm")
    if v is None:
        return None
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not 20 <= v <= 400:
        raise HTTPException(400, "bpm mora biti broj između 20 i 400")
    return float(v)


def beat_map(body: dict) -> dict | None:
    """{"taktovi": [sekunde početka taktova, rastuće], "chroma": [[12 brojeva] po taktu]?}: za Tvoj snimak (faza 7)."""
    v = body.get("beat_map")
    if v is None:
        return None
    if not isinstance(v, dict) or set(v) - {"taktovi", "chroma"}:
        raise HTTPException(400, "beat_map ima samo taktovi i chroma")
    t = v.get("taktovi")
    ok = isinstance(t, list) and 0 < len(t) <= 5000 and all(
        isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in t) and all(a < b for a, b in zip(t, t[1:]))
    if not ok:
        raise HTTPException(400, "beat_map.taktovi moraju biti rastuće sekunde")
    ch = v.get("chroma")
    if ch is not None and (not isinstance(ch, list) or len(ch) != len(t) or not all(
            isinstance(r, list) and len(r) == 12 and all(
                isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in r) for r in ch)):
        raise HTTPException(400, "beat_map.chroma mora imati 12 brojeva po taktu")
    return {"taktovi": t, **({"chroma": ch} if ch is not None else {})}


def notify(db: Session, user_id: int, vrsta: str, **podaci) -> None:
    db.add(Notification(user_id=user_id, vrsta=vrsta, podaci=podaci))


def votes(db: Session, vrsta: str, target_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Vote).where(Vote.vrsta == vrsta, Vote.target_id == target_id))


def voted(db: Session, user: User | None, vrsta: str, target_id: int) -> bool:
    return user is not None and db.get(Vote, (user.id, vrsta, target_id)) is not None


def person(u: User | None) -> dict | None:
    return {"id": u.id, "ime": u.ime} if u else None
