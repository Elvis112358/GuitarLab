"""Vremena riječi za player: work/<pjesma>/rijeci.json (faza 11A) uz stihove nacrta.

`line` u rijeci.json je redni broj stiha u training/<pjesma>/tekst.txt (tools/tekst_pjesme.py). Stihovi iz akordi.txt
mogu se u međuvremenu razlikovati (ispravljena riječ, dodan ili obrisan stih), pa se stihovi poravnaju po tekstu,
a vrijeme dobija samo riječ koja je ostala ista. Izlaz nosi samo brojeve, nikad tekst.
"""
import math
import re
import threading
from difflib import SequenceMatcher
from pathlib import Path

from tools.groundtruth import TEKST
from tools.rijeci import spremi, ucitaj
from tools.tekst_pjesme import _HEADER, lyrics_sha, norm_word, read_lyrics

Times = list[list[list[dict | None] | None]]


def _norm_words(line: str) -> list[str]:
    return [norm_word(x) for x in line.split()]


def _pairs(a: list, b: list) -> list[tuple[int, int]]:
    """Parovi (i, j) iz blokova equal i replace iste dužine."""
    out = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            out.extend(zip(range(i1, i2), range(j1, j2)))
    return out


def _equal_words(a: list[str], b: list[str]) -> list[tuple[int, int]]:
    out = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out.extend(zip(range(i1, i2), range(j1, j2)))
    return out


def _keys(lyr, lines: list[dict]) -> dict[tuple[int, int, int], tuple[int, int]]:
    """Riječ nacrta (dio, red, riječ) -> riječ teksta poravnanja (stih, riječ): stihovi po tekstu, pa iste riječi."""
    flat = [(si, li, ln["lyric"]) for si, sec in enumerate(lines) for li, ln in enumerate(sec["lines"])
            if ln.get("lyric") is not None]
    chart_norm = [_norm_words(lyric) for _, _, lyric in flat]
    text_norm = [_norm_words(x) for x in lyr.lines]
    out = {}
    for ci, ti in _pairs([" ".join(x) for x in chart_norm], [" ".join(x) for x in text_norm]):
        si, li, _ = flat[ci]
        for wc, wt in _equal_words(chart_norm[ci], text_norm[ti]):
            out[(si, li, wc)] = (ti, wt)
    return out


def izvor(x: dict) -> str:
    """Odakle je vrijeme riječi: ručna ispravka je uvijek „rucno“; stari fajlovi bez polja su iz poravnanja."""
    return "rucno" if x.get("rucno") is True else x.get("izvor", "whisper")


def word_times(chart_dir: Path, work_dir: Path, lines: list[dict] | None) -> Times | None:
    """Paralelno s player_data["lines"]: po redu None (instrumental) ili lista {s, e, p} / None po riječi."""
    if not lines:
        return None
    try:
        lyr = read_lyrics((chart_dir / TEKST).read_text(encoding="utf-8"))
        data = ucitaj(work_dir, lyrics_sha(lyr))  # loša riječ ne ruši ostale: popravka iz arhive (tools/rijeci.py)
        if data is None or data.get("tekst_sha") != lyrics_sha(lyr):
            return None  # tekst.txt promijenjen poslije poravnanja: brojevi stihova više ne vrijede
        times = {(x["line"], x["i"]): {"s": float(x["s"]), "e": float(x["e"]), "p": float(x["p"]), "izvor": izvor(x)}
                 for x in data["words"]}
        out: Times = [[None if ln.get("lyric") is None else [None] * len(ln["lyric"].split()) for ln in sec["lines"]]
                      for sec in lines]
        keys = _keys(lyr, lines)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    for (si, li, wc), key in keys.items():
        out[si][li][wc] = times.get(key)
    return out


# --- Ispravke iz pogleda „Uz pjesmu“ (plan 2A): ručno vrijeme riječi i ispravljen tekst riječi ---

_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock(work_dir: Path) -> threading.Lock:
    """Jedna ispravka vremena riječi po pjesmi u isto vrijeme (brzi klikovi „ranije“ ne smiju izgubiti izmjenu)."""
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(str(Path(work_dir).resolve()), threading.Lock())


def word_key(chart_dir: Path, lines: list[dict], si: int, li: int, wi: int) -> tuple[int, int] | None:
    """(stih, riječ) u tekst.txt za riječ nacrta; None kad riječ nema para ili nema tekst.txt."""
    try:
        lyr = read_lyrics((chart_dir / TEKST).read_text(encoding="utf-8"))
        return _keys(lyr, lines).get((si, li, wi))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _time(x, name: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f"{name} mora biti broj")
    return float(x)


def set_word_time(chart_dir: Path, work_dir: Path, lines: list[dict], si: int, li: int, wi: int,
                  s: float, e: float) -> None:
    """Vrijeme riječi postavljeno rukom (`rucno: true`): ponovno poravnanje ga ne prepisuje."""
    s, e = _time(s, "Početak"), _time(e, "Kraj")
    if not 0 <= s < e:
        raise ValueError("Riječ mora početi prije nego završi")
    no_times = ValueError("Pjesma nema vremena riječi: prvo poravnaj tekst s vokalom")
    with _lock(work_dir):
        try:
            lyr = read_lyrics((chart_dir / TEKST).read_text(encoding="utf-8"))
        except OSError:
            raise no_times
        data = ucitaj(work_dir, lyrics_sha(lyr))
        if data is None or data.get("tekst_sha") != lyrics_sha(lyr):
            raise no_times
        key = _keys(lyr, lines).get((si, li, wi))
        if key is None:
            raise ValueError("Ova riječ se razlikuje od teksta poravnanja")
        by_key = {(x["line"], x["i"]): x for x in data["words"]}
        prev, nxt = by_key.get((key[0], key[1] - 1)), by_key.get((key[0], key[1] + 1))
        if (prev and s < prev["s"]) or (nxt and e > nxt["e"]):
            raise ValueError("Riječ ne može preći susjednu riječ")
        old = by_key.get(key)
        entry = {"line": key[0], "i": key[1], "s": s, "e": e, "p": old["p"] if old else 1.0, "rucno": True}
        words = [x for x in data["words"] if (x["line"], x["i"]) != key] + [entry]
        data["words"] = sorted(words, key=lambda x: (x["line"], x["i"]))
        spremi(work_dir, data)


def rename_in_lyrics(chart_dir: Path, work_dir: Path, lines: list[dict], si: int, li: int, wi: int, new: str) -> None:
    """Ispravljena riječ nacrta i u tekst.txt, a vremena riječi ostaju (novi tekst_sha u rijeci.json).

    Bez tekst.txt ili kad riječ nema para u njemu ne radi ništa."""
    if not isinstance(new, str) or not new.strip() or re.search(r"\s", new.strip()):
        raise ValueError("Riječ ne može biti prazna ni imati razmak")
    path = chart_dir / TEKST
    with _lock(work_dir):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return
        lyr = read_lyrics(text)
        key = _keys(lyr, lines).get((si, li, wi))
        if key is None:
            return
        new_text = _replace_word(text, key, new.strip())
        old_sha, new_sha = lyrics_sha(lyr), lyrics_sha(read_lyrics(new_text))
        data = ucitaj(work_dir, old_sha)
        path.write_text(new_text, encoding="utf-8")
        if data is not None and data.get("tekst_sha") == old_sha:
            try:
                spremi(work_dir, {**data, "tekst_sha": new_sha})
            except (OSError, ValueError):
                path.write_text(text, encoding="utf-8")  # bez vremena za novi tekst bolje je stari tekst
                raise


def _replace_word(text: str, key: tuple[int, int], new: str) -> str:
    """Riječ `key` (stih kako ga broji read_lyrics, riječ u stihu) zamijenjena; ostatak teksta isti."""
    lines = text.split("\n")
    n = -1
    for k, raw in enumerate(lines):
        line = raw.strip()
        if not line or _HEADER.match(line):
            continue
        n += 1
        if n == key[0]:
            m = list(re.finditer(r"\S+", raw))[key[1]]
            lines[k] = raw[:m.start()] + new + raw[m.end():]
            return "\n".join(lines)
    raise ValueError("Riječ nije nađena u tekstu")


# --- Plan 2B: tekst.txt prati stihove nacrta; vremena stihova iz kucanja i .lrc ---

def chart_lyrics(lines: list[dict]) -> tuple[str, list[tuple[int, int]]]:
    """Tekst stihova nacrta (nazivi dijelova kao [Naziv]) i (dio, red) svakog stiha redom."""
    out, where = [], []
    for si, sec in enumerate(lines):
        named = False
        for li, ln in enumerate(sec["lines"]):
            if ln.get("lyric") is None or not ln["lyric"].split():
                continue
            if not named:
                out.append(f"[{sec.get('name') or 'Dio'}]")
                named = True
            out.append(" ".join(ln["lyric"].split()))
            where.append((si, li))
    return "".join(x + "\n" for x in out), where


def _sync(chart_dir: Path, work_dir: Path, lines: list[dict]) -> bool:
    path = chart_dir / TEKST
    new_text, _ = chart_lyrics(lines)
    new_lyr = read_lyrics(new_text)
    try:
        old_text = path.read_text(encoding="utf-8")
    except OSError:
        old_text = None
    if old_text is not None and read_lyrics(old_text).lines == new_lyr.lines:
        return False
    data = None
    if old_text is not None:
        old_lyr = read_lyrics(old_text)
        old = ucitaj(work_dir, lyrics_sha(old_lyr))
        if old is not None and old.get("tekst_sha") == lyrics_sha(old_lyr):
            by_key = {(x["line"], x["i"]): x for x in old["words"]}
            flat = {sl: n for n, sl in enumerate(chart_lyrics(lines)[1])}
            words = []
            for (si, li, wc), key in _keys(old_lyr, lines).items():
                if key in by_key and (si, li) in flat:
                    words.append({**by_key[key], "line": flat[(si, li)], "i": wc})
            data = {**old, "tekst_sha": lyrics_sha(new_lyr), "words": sorted(words, key=lambda x: (x["line"], x["i"]))}
    path.write_text(new_text, encoding="utf-8")
    if data is not None:
        try:
            spremi(work_dir, data)
        except (OSError, ValueError):
            path.write_text(old_text, encoding="utf-8")  # bez vremena za novi tekst bolje je stari tekst
            raise
    return True


def sync_lyrics(chart_dir: Path, work_dir: Path, lines: list[dict]) -> bool:
    """tekst.txt = stihovi nacrta; vremena riječi koje su ostale iste prelaze na novi tekst. Vraća da li je mijenjano."""
    with _lock(work_dir):
        return _sync(chart_dir, work_dir, lines)


def set_line_start(chart_dir: Path, work_dir: Path, lines: list[dict], si: int, li: int,
                   s: float | None, izvor_: str) -> int:
    """Početak stiha iz kucanja ili .lrc: prva riječ dobija vrijeme, ostale riječi stiha se procjenjuju.

    s=None briše vremena stiha. Riječi prethodnih stihova koje bi prešle novi početak se skrate ili brišu, a kasniji
    stihovi koji po starim vremenima počinju prije s gube vremena (kucanje ide naprijed, oni čekaju svoj udarac).
    Ručno postavljena riječ (rucno) se nikad ne briše ni skraćuje: tada greška, ništa se ne upiše.
    Vraća broj kasnijih stihova koji su izgubili vremena."""
    if izvor_ not in ("kucanje", "lrc"):
        raise ValueError("Početak stiha dolazi iz kucanja ili .lrc")
    if s is not None:
        s = _time(s, "Početak")
        if s < 0:
            raise ValueError("Početak mora biti broj")
    with _lock(work_dir):
        _sync(chart_dir, work_dir, lines)
        lyr = read_lyrics((chart_dir / TEKST).read_text(encoding="utf-8"))
        where = chart_lyrics(lines)[1]
        if (si, li) not in where:
            raise ValueError("Ovaj red nema teksta")
        line = where.index((si, li))
        sha = lyrics_sha(lyr)
        data = ucitaj(work_dir, sha)
        if data is None or data.get("tekst_sha") != sha:
            data = {"tekst_sha": sha, "words": []}
        others = [x for x in data["words"] if x["line"] != line]
        if s is not None:
            starts = {}
            for x in others:
                starts[x["line"]] = min(starts.get(x["line"], x["s"]), x["s"])
            before = [v for k, v in starts.items() if k < line]
            if before and s <= max(before):
                raise ValueError("Početak stiha ne može preći prethodni stih")
            late = {k for k, v in starts.items() if k > line and v <= s}
            for x in others:
                if x.get("rucno") is True and (x["line"] in late or (x["line"] < line and x["e"] > s)):
                    raise ValueError(f"Stih „{lyr.lines[x['line']]}“ ima ručno postavljeno vrijeme poslije ovog udarca: "
                                     "kucni kasnije ili to vrijeme ispravi u pogledu Uz pjesmu")
            after = [v for k, v in starts.items() if k > line and k not in late]
            kept = []
            for x in others:
                if x["line"] in late:
                    continue
                if x["line"] < line and x["s"] >= s:
                    continue  # riječ prethodnog stiha počinje poslije novog početka: procjenjuje se
                kept.append({**x, "e": s} if x["line"] < line and x["e"] > s else x)
            n = len(lyr.lines[line].split())
            span = (min(after) if after else s + 4.0) - s
            others = kept + [{"line": line, "i": 0, "s": s, "e": round(s + span / n, 3), "p": 1.0, "izvor": izvor_}]
        else:
            late = set()
        data["words"] = sorted(others, key=lambda x: (x["line"], x["i"]))
        spremi(work_dir, data)
        return len(late)


def _first_word(line: int, s: float, nxt: float | None, n: int, izvor_: str) -> dict:
    span = (nxt if nxt is not None else s + 4.0) - s
    return {"line": line, "i": 0, "s": s, "e": round(s + span / max(1, n), 3), "p": 1.0, "izvor": izvor_}


def set_line_starts(chart_dir: Path, work_dir: Path, lines: list[dict] | None, starts: list[tuple[int, float]],
                    izvor_: str) -> None:
    """Uvoz .lrc: vremena riječi postaju samo počeci stihova (stih, s) redom; prethodna verzija ide u arhivu.

    lines=None: tekst.txt se ne usklađuje s nacrtom (Zalijepi tekst u nacrt bez stihova ga je upravo upisao)."""
    times = [_time(s, "Početak") for _, s in starts]
    if any(b <= a for a, b in zip(times, times[1:])) or any(t < 0 for t in times):
        raise ValueError("Počeci stihova moraju ići redom")
    with _lock(work_dir):
        if lines is not None:
            _sync(chart_dir, work_dir, lines)
        lyr = read_lyrics((chart_dir / TEKST).read_text(encoding="utf-8"))
        if any(not 0 <= line < len(lyr.lines) for line, _ in starts):
            raise ValueError("Stih ne postoji u tekstu")
        words = [_first_word(line, s, times[k + 1] if k + 1 < len(times) else None, len(lyr.lines[line].split()), izvor_)
                 for k, (line, s) in enumerate(zip([x for x, _ in starts], times))]
        # bez polja model: ponovno poravnanje (Pripremi pregled) ne smije misliti da su ovo vremena iz Whispera
        spremi(work_dir, {"tekst_sha": lyrics_sha(lyr), "words": words})


def vocal_track(work_dir: Path) -> str | None:
    """Koja vokalna traka je dala vremena riječi: „glavni“ (faza 11 C) ili „cijeli“; None kad se ne zna."""
    import json

    try:
        v = json.loads((Path(work_dir) / "rijeci.json").read_text(encoding="utf-8")).get("vokal_traka")
    except (OSError, ValueError, AttributeError):
        return None
    return v if v in ("glavni", "cijeli") else None
