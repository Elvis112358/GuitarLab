"""„Iz zajednice“ (samo admin): javne verzije i ispravke sa servera → lokalni keš → izbor → uvoz u training/.

Keš (work/zajednica/, ne commita se): po serveru serveri/<hash>/verzije/<id>.json i ispravke/<id>.json, te
stanje.json {server: {kursor, odbaceno}}. Kursor je ključ zadnje stavke izvoza (redom izmjena), pa se ništa ne preskoči;
zadnja stranica nosi listu aktivnih, po kojoj se iz keša briše ono što korisnik isključio ili sakrio, i osvježe glasovi.
Sve odavde je samo potencijalna referenca: u ground_truth ulazi tek kad Elvis pjesmu pregleda i potvrdi.
Uvezena pjesma dobija akordi.txt i izvor.json (bez imena i emaila korisnika); mp3 Elvis doda sam, po YouTube linku.
"""
import hashlib
import json
from pathlib import Path
from urllib.parse import urlencode

from desktop.izvor import IZVOR, read_izvor, write_izvor
from desktop.library import SongRef, audio_file, list_songs, safe_folder_name, unique_folder
from desktop.objava import published
from desktop.potvrdjene import MJERNE, normalize_title
from desktop.settings import Settings
from tools.docchart import DocChartError, doc_to_chart

IMPORT_SOURCE = "training"
MAX_PAGES = 1000


def state_dir(rt) -> Path:
    return rt.data / "work" / "zajednica"


def cache_dir(d: Path, server: str) -> Path:
    return d / "serveri" / hashlib.sha256(server.encode("utf-8")).hexdigest()[:16]


def _read(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write(path: Path, data) -> None:
    from desktop.preuzimanje import replace_file

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    replace_file(tmp, path)


def _state(d: Path) -> dict:
    st = _read(d / "stanje.json")
    return st if isinstance(st, dict) else {}


def _server_state(d: Path, server: str) -> dict:
    s = _state(d).get(server)
    return s if isinstance(s, dict) else {}


def _save_server_state(d: Path, server: str, **fields) -> None:
    st = _state(d)
    st[server] = {**(st.get(server) if isinstance(st.get(server), dict) else {}), **fields}
    _write(d / "stanje.json", st)


def pull(oblak, d: Path) -> dict:
    """Sve stranice izvoza od zadnjeg kursora za ovaj server; kursor se pamti kad stigne zadnja stranica."""
    st = _server_state(d, oblak.server)
    c = cache_dir(d, oblak.server)
    kursor, od = st.get("kursor"), st.get("do")  # „do“: stanje iz verzije programa prije kursora
    received, active = 0, None
    for _ in range(MAX_PAGES):
        q = {"kursor": kursor} if kursor else {"od": od} if od else {}
        r = oblak.request("GET", "/api/admin/izvoz" + (f"?{urlencode(q)}" if q else ""))
        for v in r.get("verzije", []):
            _write(c / "verzije" / f"{int(v['id'])}.json", {**v, "server": oblak.server})
            received += 1
        for x in r.get("ispravke", []):
            _write(c / "ispravke" / f"{int(x['id'])}.json", x)
        kursor = r.get("kursor") or kursor
        if not r.get("vise"):
            active = r.get("aktivne")
            break
    if isinstance(active, dict):
        _reconcile(c, active)
    _save_server_state(d, oblak.server, kursor=kursor)
    return {"nove": received, "ukupno": len(_versions(c))}


def _reconcile(c: Path, active: dict) -> None:
    """Iz keša van sve što više nije u izvozu (opt-out, privatna, obrisana); glasovi i TRUSTED kakvi su sada."""
    now = {int(a["id"]): a for a in active.get("verzije") or []}
    for path in (c / "verzije").glob("*.json") if (c / "verzije").is_dir() else []:
        v = _read(path)
        a = now.get(v.get("id")) if isinstance(v, dict) else None
        if a is None:
            path.unlink(missing_ok=True)
            continue
        fresh = {**v, "glasova": int(a.get("glasova") or 0),
                 "vlasnik": {**v["vlasnik"], "trusted": bool(a.get("trusted"))}}
        if fresh != v:
            _write(path, fresh)
    keep = {int(i) for i in active.get("ispravke") or []}
    for path in (c / "ispravke").glob("*.json") if (c / "ispravke").is_dir() else []:
        x = _read(path)
        if not (isinstance(x, dict) and x.get("id") in keep):
            path.unlink(missing_ok=True)


def _versions(c: Path) -> list[dict]:
    out = []
    for p in (c / "verzije").glob("*.json") if (c / "verzije").is_dir() else []:
        v = _read(p)
        if isinstance(v, dict) and isinstance(v.get("id"), int):
            out.append(v)
    return out


def _version(c: Path, vid: int) -> dict:
    v = _read(c / "verzije" / f"{int(vid)}.json")
    if not isinstance(v, dict):
        raise KeyError(vid)
    return v


def _is_measure(v: dict) -> bool:
    return normalize_title(v["song"]["naziv"]) in MJERNE


def _local_links(settings: Settings, oblak) -> dict[int, tuple[str, int, bool]]:
    """version_id → (song_id, lokalna revizija, ima audio): uvezene (izvor.json, i bez mp3) i svoje (objava.json)."""
    links: dict[int, tuple[str, int, bool]] = {}
    for src in settings.sources:
        if not src.training.is_dir():
            continue
        for folder in sorted(p.name for p in src.training.iterdir() if (p / IZVOR).is_file()):
            iz = read_izvor(SongRef(f"{src.key}:{folder}", src, folder))
            if iz.get("server") == oblak.server and isinstance(iz.get("version_id"), int):
                links.setdefault(iz["version_id"], (f"{src.key}:{folder}", int(iz.get("revizija") or 0),
                                                    audio_file(src.training / folder) is not None))
    for ref in list_songs(settings):
        st = published(ref, oblak)
        if st:
            links.setdefault(st["version_id"], (ref.id, int(st.get("revizija") or 0), True))
    return links


def items(settings: Settings, oblak, d: Path) -> list[dict]:
    dismissed = set(_server_state(d, oblak.server).get("odbaceno") or [])
    links = _local_links(settings, oblak)
    c = cache_dir(d, oblak.server)
    corrections: dict[int, int] = {}
    for p in (c / "ispravke").glob("*.json") if (c / "ispravke").is_dir() else []:
        c = _read(p)
        if isinstance(c, dict) and isinstance(c.get("version_id"), int):
            corrections[c["version_id"]] = corrections.get(c["version_id"], 0) + 1
    vs = [v for v in _versions(c) if not _is_measure(v)]
    vs.sort(key=lambda v: v["id"])  # redoslijed: …
    vs.sort(key=lambda v: v.get("azurirano") or "", reverse=True)  # … novije prvo …
    vs.sort(key=lambda v: (not v["vlasnik"].get("trusted"), -int(v.get("glasova") or 0)))  # … unutar TRUSTED i glasova
    out = []
    for v in vs:
        link = links.get(v["id"])
        if v["id"] in dismissed:
            stanje = "odbaceno"
        elif link is None:
            stanje = "novo"
        else:
            stanje = "izmijenjeno" if int(v.get("revizija") or 0) > link[1] else "uvezeno"
        out.append({"version_id": v["id"], "naziv": v["song"]["naziv"], "izvodjac": v["song"]["izvodjac"],
                    "vlasnik": {"ime": v["vlasnik"].get("ime", ""), "trusted": bool(v["vlasnik"].get("trusted"))},
                    "glasova": int(v.get("glasova") or 0), "youtube": v.get("youtube"),
                    "youtube_naslov": v.get("youtube_naslov"), "revizija": v.get("revizija"),
                    "ispravki": corrections.get(v["id"], 0), "stanje": stanje,
                    "song_id_lokalno": link[0] if link else None, "audio": bool(link and link[2])})
    return out


def import_version(settings: Settings, d: Path, server: str, version_id: int) -> SongRef:
    """Nova pjesma u izvoru training; ista verzija već uvezena → isti folder bez izmjena (razlike idu kao prijedlozi)."""
    v = _version(cache_dir(d, server), version_id)
    if _is_measure(v):
        raise ValueError("Ovo je mjerna pjesma: ne uvozi se kao referenca")
    src = next((s for s in settings.sources if s.key == IMPORT_SOURCE), None)
    if src is None:
        raise ValueError(f"Nema izvora „{IMPORT_SOURCE}“ u podešavanjima")
    for p in sorted(src.training.iterdir()) if src.training.is_dir() else []:
        iz = read_izvor(SongRef(f"{src.key}:{p.name}", src, p.name)) if (p / IZVOR).is_file() else {}
        if iz.get("version_id") == v["id"] and iz.get("server") == v.get("server"):
            return SongRef(f"{src.key}:{p.name}", src, p.name)
    try:
        chart = doc_to_chart(v["doc"])
    except DocChartError as e:
        raise ValueError(f"Akordi ove verzije se ne mogu upisati u akordi.txt: {e}") from None
    name = safe_folder_name(f"{v['song']['izvodjac']} - {v['song']['naziv']}")
    src.training.mkdir(parents=True, exist_ok=True)
    folder = unique_folder(src.training, name)
    ref = SongRef(f"{src.key}:{folder}", src, folder)
    ref.dir.mkdir()
    (ref.dir / "akordi.txt").write_text(chart, encoding="utf-8")
    write_izvor(ref, server=v.get("server"), version_id=v["id"], revizija=v.get("revizija"),
                youtube=v.get("youtube"), youtube_id=v.get("youtube_id"), youtube_naslov=v.get("youtube_naslov"),
                vlasnik_id=v["vlasnik"].get("id"))
    return ref


def dismiss(d: Path, server: str, version_id: int) -> None:
    ids = list(_server_state(d, server).get("odbaceno") or [])
    if version_id not in ids:
        ids.append(version_id)
    _save_server_state(d, server, odbaceno=ids)


def linked_version(ref: SongRef, oblak, d: Path) -> dict:
    """Povučena verzija sa servera za koju je lokalna pjesma vezana (uvezena ili svoja); KeyError ako je nema u kešu."""
    iz = read_izvor(ref)
    vid = iz.get("version_id") if iz.get("server") == oblak.server else None
    if not isinstance(vid, int):
        st = published(ref, oblak)
        vid = st["version_id"] if st else None
    if not isinstance(vid, int):
        raise KeyError("Pjesma nije vezana za verziju na serveru")
    return _version(cache_dir(d, oblak.server), vid)
