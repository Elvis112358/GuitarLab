"""YouTube link snimka: ID videa iz bilo kog uobičajenog oblika linka i provjera postojanja preko oEmbed (bez ključa).

„Provjeren“ znači da video postoji i javan je, ne da je to isti snimak (to se bez zvuka ne može znati).
oEmbed vraća 401 i kad je izdavač isključio ugrađivanje (česte službene pjesme), i za privatne videe; ta dva se bez
ključa ne razlikuju, pa se 401 prihvata, a naslov je tada ID videa.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
OEMBED = "https://www.youtube.com/oembed"
TIMEOUT = 5


class YoutubeMissing(Exception):
    """Video ne postoji ili nije javan."""


class YoutubeUnavailable(Exception):
    """YouTube nije odgovorio kako treba (mreža, greška servisa)."""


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


def youtube_verifier(url: str) -> str:
    """Naslov videa (ili ID kad je ugrađivanje isključeno); YoutubeMissing (400/403/404) ili YoutubeUnavailable."""
    vid = video_id(url)
    if vid is None:
        raise YoutubeMissing(url)
    q = urllib.parse.urlencode({"url": f"https://www.youtube.com/watch?v={vid}", "format": "json"})
    req = urllib.request.Request(f"{OEMBED}?{q}", headers={"User-Agent": "GuitarLab"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = json.loads(r.read(200_000).decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 401:  # ugrađivanje isključeno (ili privatan video): link se prihvata bez naslova
            return vid
        if e.code in (400, 403, 404):
            raise YoutubeMissing(url) from None
        raise YoutubeUnavailable(str(e.code)) from None
    except (OSError, ValueError) as e:
        raise YoutubeUnavailable(str(e)) from None
    title = data.get("title") if isinstance(data, dict) else None
    return title[:300] if isinstance(title, str) and title.strip() else vid
