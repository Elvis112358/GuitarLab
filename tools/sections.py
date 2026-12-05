"""Instrumentalni dijelovi (solo) i granice dijelova u akordi.txt, za stranicu za pregled.

- set_solo: dio dobija naziv „Solo · <stari naziv>“ (ili ga gubi). Instrumentalni dio nema stihova:
  stihovi iz njega i svi iza njega klize u sljedeća mjesta za stih (ili se, kad se oznaka skine, vrate).
- move_boundary: granica između dva susjedna dijela pomjera se na akord k (red akorada se po potrebi
  podijeli, a stih ispod njega na granici riječi). Kad je jedan od dva dijela instrumentalni, stihovi se
  ponovo rasporede od prvog od njih.
Niz akorada se nikad ne mijenja. Rezultat je prijedlog za editor; u fajl ga upisuje tek Primijeni.
"""
import re

from engine.chart import _HEADER, _METER, _TOKEN, line_kind, parse_chart
from tools.chartprep import HOLD, PLACEHOLDER, _instrumental, prepare_for_editing
from tools.lyricfill import place_chords

SOLO = "Solo · "


def _spans(lines: list[str]) -> list[dict]:
    """Dijelovi kako ih broji parse_chart (implicitni „Uvod“ kad sadržaj počne prije prvog naslova)."""
    out: list[dict] = []
    for i, line in enumerate(lines):
        if _HEADER.match(line):
            if out:
                out[-1]["b"] = i
            out.append({"name": _HEADER.match(line).group(1).strip(), "h": i, "a": i + 1, "b": len(lines)})
        elif not out and line.strip() and not _METER.match(line):
            out.append({"name": "Uvod", "h": None, "a": 0, "b": len(lines)})
    return out


def _is_lyric(line: str) -> bool:
    return line.strip() != PLACEHOLDER and line_kind(line) == "lyric"


def _join(lines: list[str], end_nl: bool) -> str:
    return "\n".join(lines) + ("\n" if end_nl else "")


def _template_for(lines: list[str], row: str, before: int) -> str | None:
    """Stih ispod istog reda akorada drugdje u tekstu (najbliži prije, inače poslije)."""
    hits = [i for i in range(len(lines) - 1)
            if lines[i].rstrip() == row.rstrip() and _is_lyric(lines[i + 1])]
    prev = [i for i in hits if i < before]
    pick = prev[-1] if prev else (hits[0] if hits else None)
    return None if pick is None else lines[pick + 1]


def reflow(text: str, start: int) -> tuple[str, dict]:
    """Stihovi od dijela `start` nadalje, redom, u mjesta za stih neinstrumentalnih dijelova od `start` nadalje."""
    lines = text.splitlines()
    end_nl = text.endswith("\n")
    spans = _spans(lines)
    lyrics: list[str] = []
    drop: set[int] = set()
    positions: list[int] = []
    for k, s in enumerate(spans):
        if k < start:
            continue
        solo = _instrumental(s["name"])
        for i in range(s["a"], s["b"]):
            line = lines[i]
            if _is_lyric(line):
                lyrics.append(line)
            if solo:
                if _is_lyric(line) or line.strip() == PLACEHOLDER:
                    drop.add(i)
                    if i and lines[i - 1].strip() == HOLD:
                        drop.add(i - 1)
            elif _is_lyric(line) or line.strip() == PLACEHOLDER:
                positions.append(i)
    out = list(lines)
    for n, i in enumerate(positions):
        new = lyrics[n] if n < len(lyrics) else PLACEHOLDER
        old = lines[i]
        row = lines[i - 1] if i and line_kind(lines[i - 1]) == "chords" else None
        if row is not None and new != PLACEHOLDER and new != old:
            ref = old if _is_lyric(old) else _template_for(lines, row, i - 1)
            if ref is not None:
                out[i - 1] = place_chords(row, ref, new)
        out[i] = new
    out = [x for i, x in enumerate(out) if i not in drop]
    report = {"prazno": max(0, len(positions) - len(lyrics)), "visak": lyrics[len(positions):]}
    return _join(out, end_nl), report


def _check_same_chords(before: str, after: str):
    if [c.label for c in parse_chart(before).chords] != [c.label for c in parse_chart(after).chords]:
        raise ValueError("Izmjena dijela bi promijenila akorde; ništa nije urađeno")


def set_solo(text: str, sec: int, solo: bool) -> tuple[str, dict]:
    lines = text.lstrip("﻿").splitlines()
    end_nl = text.endswith("\n")
    spans = _spans(lines)
    if not 0 <= sec < len(spans):
        raise ValueError("Nema tog dijela")
    s = spans[sec]
    name = s["name"]
    if solo:
        new = name if _instrumental(name) else SOLO + name
    else:
        new = name[len(SOLO):] if name.startswith(SOLO) else name
        if _instrumental(new):
            raise ValueError(f"„{name}“ je instrumentalni dio po nazivu; preimenuj ga u editoru")
    if s["h"] is None:
        lines.insert(0, f"[{new}]")
    else:
        lines[s["h"]] = f"[{new}]"
    out, report = reflow(prepare_for_editing(_join(lines, end_nl)), sec)
    _check_same_chords(text, out)
    return out, {"naziv": new, **report}


def move_boundary(text: str, sec: int, k: int) -> tuple[str, dict]:
    """Dio `sec` (i>0) počinje od akorda k iz teksta; dio prije njega se skrati ili produži."""
    text = text.lstrip("﻿")
    chart = parse_chart(text)
    lines = text.splitlines()
    end_nl = text.endswith("\n")
    spans = _spans(lines)
    if not 1 <= sec < len(spans) or spans[sec]["h"] is None:
        raise ValueError("Nema tog dijela")
    a = sec - 1
    idx_a = [i for i, c in enumerate(chart.chords) if c.section == a]
    idx_b = [i for i, c in enumerate(chart.chords) if c.section == sec]
    if not idx_a or not idx_b:
        raise ValueError("Granica se pomjera samo između dva dijela s akordima")
    if not idx_a[0] < k <= idx_b[-1]:
        raise ValueError("Svaki dio mora zadržati bar jedan akord")
    header = lines[spans[sec]["h"]]
    line, col = chart.chords[k].tokens[0]
    row_i = line - 1
    if k == idx_b[0]:
        return prepare_for_editing(text), {"naziv": spans[sec]["name"], "prazno": 0, "visak": []}
    if line_kind(lines[row_i]) == "bar" and any(t.start() < col for t in _TOKEN.finditer(lines[row_i])
                                                 if t.group() != "|"):
        raise ValueError("Granica dijela ne može biti unutar reda taktova")

    # 1) ukloni stari naslov (i prazan red ispred njega)
    h = spans[sec]["h"]
    remove = {h} | ({h - 1} if h and not lines[h - 1].strip() else set())
    keep = [i for i in range(len(lines)) if i not in remove]
    lines = [lines[i] for i in keep]
    row_i = keep.index(row_i)

    # 2) novi naslov ispred akorda k; red akorada (i stih ispod) se dijeli kad k nije prvi u redu
    row = lines[row_i]
    first = all(_HOLD_TOKEN.match(t.group()) for t in _TOKEN.finditer(row[:col]))
    if first:
        ins = [header] if row_i and not lines[row_i - 1].strip() else ["", header]
        lines[row_i:row_i] = ins
    else:
        left, right = row[:col].rstrip(), row[col:]
        has_lyric = row_i + 1 < len(lines) and (_is_lyric(lines[row_i + 1]) or lines[row_i + 1].strip() == PLACEHOLDER)
        new_rows = []
        lines[row_i] = left
        if has_lyric and _is_lyric(lines[row_i + 1]):
            lyric = lines[row_i + 1]
            cut = lyric.rfind(" ", 0, col + 1)
            cut = 0 if cut < 0 else cut
            rest = lyric[cut:].lstrip(" ")
            start = len(lyric) - len(lyric[cut:].lstrip(" ")) if rest else col
            lines[row_i + 1] = lyric[:cut].rstrip() or PLACEHOLDER
            new_rows = [" " * max(0, col - start) + right] + ([rest] if rest else [])
        else:
            new_rows = [right.lstrip()]
        at = row_i + (2 if has_lyric else 1)
        lines[at:at] = ["", header] + new_rows

    out = prepare_for_editing(_join(lines, end_nl))
    names = [s["name"] for s in _spans(out.splitlines())]
    report = {"naziv": names[sec], "prazno": 0, "visak": []}
    if _instrumental(names[a]) or _instrumental(names[sec]):
        out, rr = reflow(out, a)
        report.update(rr)
    _check_same_chords(text, out)
    return out, report


_HOLD_TOKEN = re.compile(r"^[-/.%]+$")
