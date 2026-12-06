"""izvor.json u folderu pjesme: YouTube link snimka i veza s verzijom na serveru (bez imena i emaila korisnika).

Commituje se kao akordi.txt. Server provjerava da video postoji; program provjerava samo oblik linka.
"""
import json
import re
import urllib.parse

from desktop.library import SongRef

IZVOR = "izvor.json"
KEYS = {"youtube", "server", "version_id", "revizija", "youtube_id", "youtube_naslov", "vlasnik_id"}

# Isto pravilo kao server/youtube.py (server/ nije dio instalacije programa); test drži oba u skladu.
_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}


def video_id(url: str) -> str | None:
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    if u.scheme != "https":
        return None
    host = (u.hostname or "").lower()
    parts = [p for p in u.path.split("/") if p]
    vid = None
    if host == "youtu.be":
        vid = parts[0] if len(parts) == 1 else None
    elif host in _HOSTS:
        if parts == ["watch"]:
            vid = (urllib.parse.parse_qs(u.query).get("v") or [None])[0]
        elif len(parts) == 2 and parts[0] in ("shorts", "embed", "live", "v"):
            vid = parts[1]
    return vid if vid and _ID.match(vid) else None


def read_izvor(ref: SongRef) -> dict:
    try:
        raw = json.loads((ref.dir / IZVOR).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in raw.items() if k in KEYS} if isinstance(raw, dict) else {}


def write_izvor(ref: SongRef, **fields) -> dict:
    extra = set(fields) - KEYS
    if extra:
        raise ValueError(f"izvor.json: nepoznata polja {sorted(extra)}")
    from desktop.preuzimanje import replace_file

    data = {**read_izvor(ref), **fields}
    tmp = ref.dir / (IZVOR + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    replace_file(tmp, ref.dir / IZVOR)
    return data
