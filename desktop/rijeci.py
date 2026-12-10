"""Vremena riječi za player: work/<pjesma>/rijeci.json (faza 11A) uz stihove nacrta.

`line` u rijeci.json je redni broj stiha u training/<pjesma>/tekst.txt (tools/tekst_pjesme.py). Stihovi iz akordi.txt
mogu se u međuvremenu razlikovati (ispravljena riječ, dodan ili obrisan stih), pa se stihovi poravnaju po tekstu,
a vrijeme dobija samo riječ koja je ostala ista. Izlaz nosi samo brojeve, nikad tekst.
"""
from difflib import SequenceMatcher
from pathlib import Path

from tools.groundtruth import TEKST
from tools.rijeci import ucitaj
from tools.tekst_pjesme import lyrics_sha, norm_word, read_lyrics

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


def word_times(chart_dir: Path, work_dir: Path, lines: list[dict] | None) -> Times | None:
    """Paralelno s player_data["lines"]: po redu None (instrumental) ili lista {s, e, p} / None po riječi."""
    if not lines:
        return None
    try:
        lyr = read_lyrics((chart_dir / TEKST).read_text(encoding="utf-8"))
        data = ucitaj(work_dir, lyrics_sha(lyr))  # loša riječ ne ruši ostale: popravka iz arhive (tools/rijeci.py)
        if data is None or data.get("tekst_sha") != lyrics_sha(lyr):
            return None  # tekst.txt promijenjen poslije poravnanja: brojevi stihova više ne vrijede
        times = {(x["line"], x["i"]): {"s": float(x["s"]), "e": float(x["e"]), "p": float(x["p"])}
                 for x in data["words"]}
        out: Times = [[None if ln.get("lyric") is None else [None] * len(ln["lyric"].split()) for ln in sec["lines"]]
                      for sec in lines]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    flat = [(si, li, ln["lyric"]) for si, sec in enumerate(lines) for li, ln in enumerate(sec["lines"])
            if ln.get("lyric") is not None]
    chart_norm = [_norm_words(lyric) for _, _, lyric in flat]
    text_norm = [_norm_words(x) for x in lyr.lines]
    for ci, ti in _pairs([" ".join(x) for x in chart_norm], [" ".join(x) for x in text_norm]):
        si, li, _ = flat[ci]
        for wc, wt in _equal_words(chart_norm[ci], text_norm[ti]):
            out[si][li][wc] = times.get((ti, wt))
    return out
