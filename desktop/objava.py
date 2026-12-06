"""Objava verzije na server: akordi (i tekst iz nacrta) po taktovima, bez audija i bez sekundi osim beat_map.

Taktovi su po 4 dobe (mjera 4/4) iz beat_grid nacrta ili beats analize. U taktu su akordi koji u njemu počinju; ako
prvi ne počinje na početku takta, ispred ide akord koji tada zvuči. X (van teksta) se izostavlja. Dio takta je dio
pjesme u kom takt počinje (praznina između dijelova ide prethodnom dijelu, taktovi prije prvog su „Uvod“).
Tekst reda ide u takt akorda iznad kog stoji (kolone iz akordi.txt).
"""
import json
from pathlib import Path

from desktop.library import SongRef, split_title
from desktop.player import song_draft

PER_BAR = 4
MAX_PER_BAR = 8  # server/doc.py
TOL = 0.05  # sekundi: akord „na početku takta“


class ObjavaError(ValueError):
    pass


def bar_starts(beats: list[float], per_bar: int = PER_BAR) -> list[float]:
    return [float(b) for b in beats[::per_bar]]


def _bar_of(starts: list[float], t: float) -> int:
    i = 0
    for j, s in enumerate(starts):
        if s <= t + TOL:
            i = j
        else:
            break
    return i


def _chords_per_bar(chords: list[dict], starts: list[float]) -> list[list[str]]:
    out = []
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else float("inf")
        inside = [c for c in chords if s - TOL <= c["s"] < e - TOL]
        if not inside or inside[0]["s"] > s + TOL:
            sounding = [c for c in chords if c["s"] <= s + TOL < c["e"]]
            inside = sounding[-1:] + inside
        labels: list[str] = []
        for c in inside:
            if c["c"] != "X" and (not labels or labels[-1] != c["c"]):
                labels.append(c["c"])
        out.append(labels[:MAX_PER_BAR])
    return out


def bar_chord_slots(chords: list[dict], starts: list[float]) -> list[list[tuple[list[int], bool]]]:
    """Za svaku oznaku iz _chords_per_bar: indeksi akorada trake (bez X) koji je čine (spojeni isti susjedi) i da li
    prvi od njih počinje u tom taktu (False: zvuči od prije)."""
    real = [c for c in sorted(chords, key=lambda c: float(c["s"])) if c["c"] != "X"]
    out = []
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else float("inf")
        inside = [(k, c, True) for k, c in enumerate(real) if s - TOL <= float(c["s"]) < e - TOL]
        if not inside or float(inside[0][1]["s"]) > s + TOL:
            sounding = [(k, c) for k, c in enumerate(real) if float(c["s"]) <= s + TOL < float(c["e"])]
            inside = [(k, c, False) for k, c in sounding[-1:]] + inside
        slots: list[tuple[list[int], bool]] = []
        last = None
        for k, c, starts_here in inside:
            if last is not None and last == c["c"]:
                slots[-1][0].append(k)
                continue
            slots.append(([k], starts_here))
            last = c["c"]
        out.append(slots[:MAX_PER_BAR])
    return out


def bar_chord_refs(chords: list[dict], starts: list[float]) -> list[list[int | None]]:
    """Za svaku oznaku iz _chords_per_bar: indeks akorda trake (bez X) koji u tom taktu počinje; None za akord koji
    zvuči od prije (njegova promjena nije samo ovaj takt)."""
    return [[ks[0] if here else None for ks, here in bar] for bar in bar_chord_slots(chords, starts)]


def _parts(starts: list[float], sections: list[dict] | None) -> list[tuple[str, bool, int]]:
    """(naziv, instrumental, ključ dijela) po taktu."""
    if not sections:
        return [("Pjesma", False, 0)] * len(starts)
    out = []
    for s in starts:
        idx = None
        for j, sec in enumerate(sections):
            if sec["s"] <= s + TOL:
                idx = j
        if idx is None:
            out.append(("Uvod", True, -1))
        else:
            sec = sections[idx]
            out.append((str(sec["name"])[:80], bool(sec.get("instrumental", False)), idx))
    return out


def _lyrics(chords: list[dict], lines: list[dict], starts: list[float]) -> dict[int, str] | None:
    """Tekst po taktu; None ako se akordi teksta i nacrta ne poklapaju 1:1."""
    real = [c for c in chords if c["c"] != "X"]
    chart = [lab for sec in lines for ln in sec["lines"] for _, lab in ln["chords"]]
    if len(real) != len(chart):
        return None
    pieces: dict[int, list[str]] = {}
    k, last_bar = 0, 0
    for sec in lines:
        for ln in sec["lines"]:
            lyric = ln.get("lyric") or ""
            cols = [col for col, _ in ln["chords"]]
            if not cols:
                if lyric.strip():
                    pieces.setdefault(last_bar, []).append(lyric)
                continue
            cuts = [0]
            for col in cols[1:]:  # rez usred riječi ide na početak te riječi
                c = min(max(col, cuts[-1]), len(lyric))
                while c > cuts[-1] and c < len(lyric) and not lyric[c].isspace() and not lyric[c - 1].isspace():
                    c -= 1
                cuts.append(c)
            cuts.append(len(lyric))
            in_line: dict[int, str] = {}  # dijelovi istog reda su susjedni: spajaju se bez razmaka
            for j in range(len(cols)):
                bar = _bar_of(starts, real[k + j]["s"])
                in_line[bar] = in_line.get(bar, "") + lyric[cuts[j]:cuts[j + 1]]
                last_bar = bar
            for bar, piece in in_line.items():
                if piece.strip():
                    pieces.setdefault(bar, []).append(piece)
            k += len(cols)
    return {bar: " ".join(" ".join(p).split()) for bar, p in pieces.items()}


def build_doc(chords: list[dict], beats: list[float], key: str | None, sections: list[dict] | None = None,
              lines: list[dict] | None = None) -> tuple[dict, dict, list[str]]:
    starts = bar_starts(beats)
    if not starts:
        raise ObjavaError("Pjesma nema dobe: pokreni analizu")
    chords = sorted(({"c": str(c["c"]), "s": float(c["s"]), "e": float(c["e"])} for c in chords),
                    key=lambda c: c["s"])
    per_bar = _chords_per_bar(chords, starts)
    warnings: list[str] = []
    text: dict[int, str] = {}
    if lines:
        found = _lyrics(chords, lines, starts)
        if found is None:
            warnings.append("Tekst nije poslan: akordi teksta i nacrta se ne poklapaju (provjeri pregled)")
        else:
            text = found
    parts: list[dict] = []
    last = None
    for i, (name, inst, idx) in enumerate(_parts(starts, sections)):
        if idx != last:
            parts.append({"naziv": name, "instrumental": inst, "taktovi": []})
            last = idx
        parts[-1]["taktovi"].append({"akordi": per_bar[i], "tekst": text.get(i, "")[:1000]})
    doc = {"format": 1, "tonalitet": key if isinstance(key, str) and key and key != "N" else None, "dijelovi": parts}
    return doc, {"taktovi": [round(s, 3) for s in starts]}, warnings


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def song_source(ref: SongRef) -> dict:
    """Akordi s vremenima i dobe od kojih se pravi doc: nacrt pregleda ako postoji (draft=True), inače analiza."""
    an = _read(ref.work_dir / "analysis.json") or {}
    draft = song_draft(ref)
    if draft:
        return {"chords": draft["chords"], "beats": draft.get("beat_grid") or an.get("beats") or [],
                "key": an.get("key"), "sections": draft.get("sections"), "lines": draft.get("lines"), "draft": True,
                "tempo": an.get("tempo")}
    if an.get("chords"):
        return {"chords": an["chords"], "beats": an.get("beats") or [], "key": an.get("key"), "sections": None,
                "lines": None, "draft": False, "tempo": an.get("tempo")}
    raise ObjavaError("Pjesma još nema akorda: pokreni analizu")


def song_payload(ref: SongRef) -> dict:
    """Podaci verzije za server (bez audija): iz nacrta pregleda ako postoji, inače iz analize."""
    src = song_source(ref)
    doc, beat_map, warn = build_doc(src["chords"], src["beats"], src["key"], src["sections"], src["lines"])
    artist, title = split_title(ref.folder)
    tempo = src["tempo"]
    from desktop.izvor import read_izvor

    return {"naziv": title[:200], "izvodjac": (artist or "Nepoznat izvođač")[:200], "doc": doc,
            "youtube": read_izvor(ref).get("youtube"),
            "tonalitet": doc["tonalitet"], "bpm": round(float(tempo), 2) if isinstance(tempo, (int, float))
            and 20 <= tempo <= 400 else None, "beat_map": beat_map, "upozorenja": warn}


STATE = "objava.json"


def published(ref: SongRef, oblak) -> dict | None:
    """Stanje objave za ovaj server i ovaj nalog (drugi nalog ne može mijenjati tu verziju)."""
    st = _read(ref.work_dir / STATE)
    if not st or st.get("server") != oblak.server or not isinstance(st.get("version_id"), int):
        return None
    if st.get("email") != oblak.status().get("email"):
        return None
    return st


def _remember(ref: SongRef, oblak, vid: int, rev: int, javno: bool, tekst_javno: bool, doc_h: str | None,
              meta_h: str | None) -> None:
    from desktop.preuzimanje import replace_file

    ref.work_dir.mkdir(parents=True, exist_ok=True)
    tmp = ref.work_dir / (STATE + ".tmp")
    tmp.write_text(json.dumps({"server": oblak.server, "email": oblak.status().get("email"), "version_id": vid,
                               "revizija": rev, "javno": javno, "tekst_javno": tekst_javno,
                               "doc_hash": doc_h, "meta_hash": meta_h}), encoding="utf-8")
    replace_file(tmp, ref.work_dir / STATE)


def version_meta(p: dict, javno: bool, tekst_javno: bool) -> dict:
    """Postavke verzije (PATCH): vidljivost, tonalitet, tempo, taktovi i YouTube link."""
    return {"javno": javno, "tekst_javno": tekst_javno, "tonalitet": p["tonalitet"], "bpm": p["bpm"],
            "beat_map": p["beat_map"], "youtube": p["youtube"]}


def publish(oblak, ref: SongRef, javno: bool, tekst_javno: bool, web_url: str | None) -> dict:
    """Prva objava pravi verziju, sljedeća novu reviziju; novija revizija na serveru → OblakError 409.

    Revizija se pamti odmah poslije PUT-a (da prekid ne zaključa pjesmu), ali postavke (meta_hash) tek kad PATCH
    prođe: ako padne, pjesma i dalje čeka objavu potvrđenih (tada ide samo update_settings)."""
    from desktop.oblak import OblakError
    from desktop.potvrdjene import doc_hash

    p = song_payload(ref)
    if not p["youtube"]:
        raise ObjavaError("Dodaj YouTube link snimka: po njemu se zna koja je tačno verzija pjesme")
    meta = version_meta(p, javno, tekst_javno)
    doc_h = doc_hash(p["doc"])
    st = published(ref, oblak)
    if st:
        vid = st["version_id"]
        try:
            rev = oblak.request("PUT", f"/api/versions/{vid}/doc",
                                {"doc": p["doc"], "osnova": st["revizija"], "poruka": "Objava iz programa"})["revizija"]
        except OblakError as e:
            if e.status == 409:
                raise OblakError(409, "Na serveru je novija revizija (npr. usvojen prijedlog); "
                                      "objava je zaustavljena da se ne pregazi") from None
            if e.status != 404:
                raise
            st = None  # verzija je obrisana na serveru: nova objava
        else:
            _remember(ref, oblak, vid, rev, st.get("javno", javno), st.get("tekst_javno", tekst_javno), doc_h,
                      st.get("meta_hash"))
            oblak.request("PATCH", f"/api/versions/{vid}", meta)
    if not st:
        r = oblak.request("POST", "/api/versions", {"naziv": p["naziv"], "izvodjac": p["izvodjac"],
                                                     "doc": p["doc"], **meta})
        vid, rev = r["id"], r["revizija"]
    _remember(ref, oblak, vid, rev, javno, tekst_javno, doc_h, doc_hash(meta))
    return {"version_id": vid, "revizija": rev, "javno": javno, "tekst_javno": tekst_javno,
            "url": f"{web_url.rstrip('/')}/#/verzija/{vid}" if web_url else None, "upozorenja": p["upozorenja"]}


def update_settings(oblak, ref: SongRef, javno: bool, tekst_javno: bool) -> None:
    """Samo postavke objavljene verzije (vidljivost, link, taktovi), bez nove revizije: doc je već na serveru."""
    from desktop.potvrdjene import doc_hash

    st = published(ref, oblak)
    if st is None:
        raise ObjavaError("Pjesma još nije objavljena")
    p = song_payload(ref)
    meta = version_meta(p, javno, tekst_javno)
    oblak.request("PATCH", f"/api/versions/{st['version_id']}", meta)
    _remember(ref, oblak, st["version_id"], st["revizija"], javno, tekst_javno, st.get("doc_hash"), doc_hash(meta))
