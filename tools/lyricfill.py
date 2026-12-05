"""Raspored zalijepljenog teksta pjesme u editor na stranici za pregled.

Elvis zalijepi cijeli tekst. Stihovi koji već postoje se prepoznaju (bez obzira na kvačice, interpunkciju
i velika slova), a ostali redom popunjavaju mjesta „…“ (tools/chartprep.py). Poredak je monoton
(najmanja cijena, kao poravnanje nizova), pa ponovljen refren kasnije u pjesmi ide u kasnija mjesta.
Akordi iznad novog stiha stanu na isti slog kao iznad stiha u uzoru (red akorada je kopiran iz uzora).
Niz akorada se nikad ne mijenja; ništa se ne upisuje u fajl (to radi tek Primijeni).
"""
import re
import unicodedata
from difflib import SequenceMatcher

import numpy as np

from engine.chart import _HEADER, _TOKEN, line_kind
from tools.chartprep import PLACEHOLDER

MATCH_MIN = 0.6     # sličnost od koje je zalijepljeni stih „isti“ kao postojeći
COST_FILL = 0.2     # novi stih u mjesto „…“
COST_SKIP_LINE = 0.4  # postojeći stih kojeg nema u zalijepljenom tekstu
COST_EMPTY = 0.5    # mjesto ostaje prazno
COST_LEFTOVER = 1.0  # zalijepljeni stih bez mjesta
_VOWELS = set("aeiouAEIOU")


def _norm(s: str) -> str:
    s = s.replace("đ", "dj").replace("Đ", "Dj")
    s = "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))
    return " ".join(re.sub(r"[^\w\s]", " ", s.lower()).split())


def _pasted_lines(lyrics: str) -> list[str]:
    out = []
    for raw in lyrics.lstrip("﻿").splitlines():
        line = raw.strip()
        if not line or _HEADER.match(line) or line == PLACEHOLDER:
            continue
        if line_kind(line) != "lyric":  # redovi akorada, taktovi i „-“ iz zalijepljenog teksta se preskaču
            continue
        out.append(line)
    return out


SPLIT_RATIO = 1.6   # zalijepljeni red s ovoliko puta više slogova od uobičajenog stiha nosi više stihova
SPLIT_MATCH = 0.8   # dio reda koji je ovoliko sličan postojećem stihu je granica podjele


def _syllables(s: str) -> int:
    return sum(ch in _VOWELS for ch in s)


def _split_line(line: str, target: float, known: list[str]) -> list[str]:
    """Dug red podijeli na stihove: prvo na granici postojećeg stiha, inače na jednake dijelove po slogovima."""
    if target <= 0 or _syllables(line) < SPLIT_RATIO * target:
        return [line]
    words = line.split()
    if len(words) < 2:
        return [line]
    best = None
    for i in range(1, len(words)):
        left = _norm(" ".join(words[:i]))
        sim = max((SequenceMatcher(None, left, k).ratio() for k in known), default=0.0)
        if sim >= SPLIT_MATCH and (best is None or sim > best[0]):
            best = (sim, i)
    if best is None:
        parts = max(2, round(_syllables(line) / target))
        want = _syllables(line) / parts
        acc, i = 0, 0
        cuts = []
        for w in range(len(words) - 1):
            acc += _syllables(words[w])
            cuts.append((abs(acc - want), w + 1))
        i = min(cuts)[1]
    else:
        i = best[1]
    head = " ".join(words[:i]).rstrip(",;")
    return [head] + _split_line(" ".join(words[i:]), target, known)


def _nuclei(s: str) -> list[int]:
    return [i for i, ch in enumerate(s) if ch in _VOWELS]


def _onset(s: str, nuclei: list[int], k: int) -> int:
    """Kolona gdje počinje k-ti slog: početak riječi za prvi slog riječi, inače suglasnik prije samoglasnika."""
    pos = nuclei[k]
    start = pos
    while start > 0 and not s[start - 1].isspace():
        start -= 1
    if not any(start <= p < pos for p in nuclei):
        return start
    return max(nuclei[k - 1] + 1, pos - 1)


def place_chords(row: str, template: str, lyric: str) -> str:
    """Red akorada `row` stoji iznad stiha `template`; vrati ga pomjerenog za stih `lyric`, slog za slog."""
    t_nuc, l_nuc = _nuclei(template), _nuclei(lyric)
    if not t_nuc or not l_nuc:
        return row
    out, last_end = "", -1
    for m in _TOKEN.finditer(row):
        c, tok = m.start(), m.group()
        k = sum(1 for p in t_nuc if p < c)
        if k < len(l_nuc):
            col = _onset(lyric, l_nuc, k)
        else:
            col = len(lyric) + (c - len(template))
        col = max(col, last_end + 1, 0)
        out += " " * (col - len(out)) + tok
        last_end = col + len(tok)
    return out


def _cost_match(p: str, e: str) -> float | None:
    sim = SequenceMatcher(None, p, e).ratio()
    return 1.0 - sim if sim >= MATCH_MIN else None


def fill_lyrics(text: str, lyrics: str) -> tuple[str, dict]:
    lines = text.lstrip("﻿").splitlines()
    end_nl = text.endswith("\n")
    entries = []  # (indeks reda, je li mjesto, normalizovan tekst)
    for i, line in enumerate(lines):
        if line.strip() == PLACEHOLDER:
            entries.append((i, True, ""))
        elif line_kind(line) == "lyric":
            entries.append((i, False, _norm(line)))
    # Izvori teksta često drže dva otpjevana stiha u jednom redu; dijele se na dužinu stihova u pjesmi.
    known_raw = [lines[e[0]] for e in entries if not e[1]]
    known = [e[2] for e in entries if not e[1]]
    target = float(np.median([_syllables(x) for x in known_raw])) if known_raw else 0.0
    pasted, split = [], 0
    for p in _pasted_lines(lyrics):
        parts = _split_line(p, target, known)
        split += len(parts) > 1
        pasted.extend(parts)
    norm = [_norm(p) for p in pasted]
    n, m = len(pasted), len(entries)

    # C[i][j]: cijena da zalijepljeni stih i stane na mjesto j (None: nije isti kao postojeći stih j)
    C = [[COST_FILL if e[1] else _cost_match(norm[i], e[2]) for e in entries] for i in range(n)]
    # D[i][j]: najmanja cijena za pasted[i:] i entries[j:]
    INF = float("inf")
    D = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            if i == n and j == m:
                continue
            best = INF
            if i < n and j < m:
                c = C[i][j]
                if c is not None:
                    best = c + D[i + 1][j + 1]
            if j < m:
                best = min(best, (COST_EMPTY if entries[j][1] else COST_SKIP_LINE) + D[i][j + 1])
            if i < n:
                best = min(best, COST_LEFTOVER + D[i + 1][j])
            D[i][j] = best

    fills: dict[int, str] = {}
    leftover: list[str] = []
    known = 0
    i = j = 0
    eps = 1e-9
    while i < n or j < m:  # naprijed, uz prednost: spoji/popuni, pa preskoči postojeći, pa višak
        if i < n and j < m:
            c = C[i][j]
            if c is not None and c + D[i + 1][j + 1] <= D[i][j] + eps:
                if entries[j][1]:
                    fills[entries[j][0]] = pasted[i]
                else:
                    known += 1
                i, j = i + 1, j + 1
                continue
        if j < m and (COST_EMPTY if entries[j][1] else COST_SKIP_LINE) + D[i][j + 1] <= D[i][j] + eps:
            j += 1
            continue
        leftover.append(pasted[i])
        i += 1

    templates = {}  # red akorada -> stih ispod njega u uzoru (zadnji prije mjesta)
    out = list(lines)
    for k, line in enumerate(lines):
        if k in fills:
            row = lines[k - 1] if k and line_kind(lines[k - 1]) == "chords" else None
            if row is not None and row.rstrip() in templates:
                out[k - 1] = place_chords(row, templates[row.rstrip()], fills[k])
            out[k] = fills[k]
        elif k and line_kind(line) == "lyric" and line.strip() != PLACEHOLDER and line_kind(lines[k - 1]) == "chords":
            templates[lines[k - 1].rstrip()] = line
    for k in fills:  # uzor može biti i iza mjesta (npr. kad dio s tekstom dolazi kasnije)
        row = lines[k - 1] if k and line_kind(lines[k - 1]) == "chords" else None
        if row is not None and out[k - 1] == row and row.rstrip() not in templates:
            later = next((lines[x + 1] for x in range(k, len(lines) - 1)
                          if lines[x].rstrip() == row.rstrip() and line_kind(lines[x + 1]) == "lyric"
                          and lines[x + 1].strip() != PLACEHOLDER), None)
            if later is not None:
                out[k - 1] = place_chords(row, later, fills[k])
    report = {
        "prepoznato": known,
        "popunjeno": len(fills),
        "prazno": sum(1 for e in entries if e[1]) - len(fills),
        "visak": leftover,
        "podijeljeno": split,
    }
    return "\n".join(out) + ("\n" if end_nl else ""), report
