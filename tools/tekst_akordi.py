"""Tekst bez akorada + vremena riječi + akordi modela -> akordi.txt (format engine/chart.py).

Pravila (spec docs/superpowers/specs/2026-12-09-faza11-tekst-bez-akorada-design.md):
- akord kraći od jednog udarca ide susjedu (model zna treperiti), isti uzastopni se spajaju;
- promjena akorda u stihu ide iznad riječi koja se tad pjeva, a u pauzi između riječi iznad sljedeće;
- promjena u kratkoj pauzi prije stiha ide na početak tog stiha;
- pauza od najmanje dva takta bez pjevanja je instrumental: red taktova `| A | D G |` po četiri udarca;
- riječ bez trajanja i bez sigurnosti nije nađena; stih kome je nađeno manje od pola riječi je nesiguran
  i ide u tekst bez akorada, ispred sljedećeg sigurnog stiha (Elvis ga provjeri u editoru).
"""
import re
from dataclasses import dataclass, field

import numpy as np

from engine.chart import line_kind
from tools.tekst_pjesme import Lyrics

BAR = 4             # udarca po taktu
INSTR_BARS = 2      # instrumental: pauza od najmanje ovoliko taktova (udah između stihova zna biti i 2 s)
MAX_WORD = 3.0      # s; Whisper zna razvući riječ preko instrumentala
LOST_DUR = 0.05     # s; riječ kraća od ovoga …
LOST_P = 0.05       # … i s manjom sigurnošću nije nađena
LEAD = 1.0          # udarca: promjena ovoliko prije prvog stiha poslije instrumentala pripada stihu


@dataclass
class Placed:
    text: str
    unsure: list[int] = field(default_factory=list)      # stihovi bez vremena (bez akorada)
    instrumental: list[tuple[float, float]] = field(default_factory=list)
    above: dict[int, list[tuple[int, str, float]]] = field(default_factory=dict)  # stih -> (riječ, akord, vrijeme)


def has_chord_rows(text: str) -> bool:
    """Da li tekst već ima akorde (red akorada ili taktova); takav ide starim putem (akordi iz teksta)."""
    return any(line_kind(l.rstrip()) in ("chords", "bar") for l in text.lstrip("﻿").splitlines())


def clean_chords(chords: list[dict], beat: float) -> list[dict]:
    """Bez treperenja: akord kraći od 0,9 udarca ide dužem susjedu; isti uzastopni se spajaju; N se izbacuje."""
    cs = [dict(c) for c in chords if c["e"] > c["s"]]
    while len(cs) > 1:
        k = next((k for k, c in enumerate(cs) if c["e"] - c["s"] < 0.9 * beat), None)
        if k is None:
            break
        prev = cs[k - 1] if k > 0 else None
        nxt = cs[k + 1] if k + 1 < len(cs) else None
        tgt = max((x for x in (prev, nxt) if x), key=lambda x: x["e"] - x["s"])
        if tgt is prev:
            prev["e"] = cs[k]["e"]
        else:
            nxt["s"] = cs[k]["s"]
        del cs[k]
    out: list[dict] = []
    for c in cs:
        if c["c"] == "N":
            continue
        if out and out[-1]["c"] == c["c"] and c["s"] - out[-1]["e"] < beat:
            out[-1]["e"] = c["e"]
        else:
            out.append(c)
    return out


def reliable_words(words: list[dict], lyrics: Lyrics) -> dict[int, list[dict]]:
    by: dict[int, list[dict]] = {}
    for w in words:
        if w["e"] - w["s"] < LOST_DUR and w.get("p", 1.0) < LOST_P:
            continue
        if not 0 <= w["line"] < len(lyrics.lines):
            continue
        by.setdefault(w["line"], []).append(dict(w, e=min(w["e"], w["s"] + MAX_WORD)))
    return {i: sorted(ws, key=lambda w: w["s"]) for i, ws in by.items()
            if len(ws) >= len(lyrics.words(i)) / 2}


def _bars(chords: list[dict], beats: list[float], s: float, e: float) -> list[str]:
    """Taktovi od s do e po četiri udarca; u taktu akordi koji zvuče na udarcima, bez ponavljanja."""
    bt = [b for b in beats if s - 1e-3 <= b < e]
    rows = []
    for k in range(0, len(bt), BAR):
        seq: list[str] = []
        for b in bt[k:k + BAR]:
            c = next((c["c"] for c in chords if c["s"] <= b + 0.05 < c["e"]), None)
            if c and (not seq or seq[-1] != c):
                seq.append(c)
        if seq:
            rows.append(" ".join(seq))
    return rows


def _chord_row(lyric: str, marks: list[tuple[int, str]]) -> str:
    """Red akorada: svaki akord iznad prvog slova svoje riječi; kad se preklope, sljedeći ide desno."""
    starts = [m.start() for m in re.finditer(r"\S+", lyric)]
    row = ""
    for wi, lab in marks:
        col = starts[min(wi, len(starts) - 1)] if starts else 0
        col = max(col, len(row) + 1 if row else 0)
        row = row.ljust(col) + lab
    return row


def place_chords(lyrics: Lyrics, words: list[dict], chords: list[dict], beats: list[float],
                 duration: float) -> Placed:
    beats = [float(b) for b in beats]
    beat = float(np.median(np.diff(beats))) if len(beats) > 1 else 0.5
    gap_min = INSTR_BARS * BAR * beat
    chords = clean_chords(chords, beat)
    ws = reliable_words(words, lyrics)
    sure = sorted(ws)
    span = {i: (ws[i][0]["s"], max(w["e"] for w in ws[i])) for i in sure}

    # prozor svakog sigurnog stiha: od kraja prethodnog (kratka pauza) ili malo prije prve riječi (posle instrumentala)
    win: dict[int, tuple[float, float]] = {}
    instr: list[tuple[float, float]] = []
    prev_end = None
    for i in sure:
        s, e = span[i]
        if prev_end is not None and s - prev_end <= gap_min:
            win[i] = (prev_end, e)
        else:
            lo = max(0.0, s - LEAD * beat)
            if prev_end is None and lo < BAR * beat:
                lo = 0.0  # kratak početak prije pjevanja (manje od takta) pripada prvom stihu
            elif lo - (prev_end or 0.0) > beat:
                instr.append((prev_end or 0.0, lo))
            win[i] = (lo, e)
        prev_end = max(prev_end or e, e)
    if prev_end is None:
        instr.append((0.0, duration))
    elif duration - prev_end >= BAR * beat:
        instr.append((prev_end, duration))
    else:  # kratak kraj poslije pjevanja pripada zadnjem stihu
        win[sure[-1]] = (win[sure[-1]][0], duration)

    above: dict[int, list[tuple[int, str, float]]] = {i: [] for i in sure}
    for c in chords:
        t = c["s"]
        owner = next((i for i in sure if win[i][0] <= t <= win[i][1]), None)
        if owner is None:
            continue  # instrumental: ide u red taktova
        wi = next((w["i"] for w in ws[owner] if t < w["e"]), ws[owner][-1]["i"])
        if not above[owner] or above[owner][-1][1] != c["c"]:
            above[owner].append((wi, c["c"], t))
    # stih na početku dijela (poslije instrumentala) pokazuje akord koji već zvuči, i kad se on ne mijenja
    starts = {i for k, i in enumerate(sure) if k == 0 or span[i][0] - span[sure[k - 1]][1] > gap_min}
    for i in starts:
        first = ws[i][0]["i"]
        if above[i] and above[i][0][0] == first:
            continue
        t = span[i][0]
        sounding = next((c["c"] for c in chords if c["s"] <= t < c["e"]), None)
        if sounding and not (above[i] and above[i][0][1] == sounding):
            above[i].insert(0, (first, sounding, t))

    # izlaz redom kroz vrijeme: instrumentali i stihovi; nesigurni stihovi ispred sljedećeg sigurnog
    items: list[tuple[float, str, object]] = [(s, "instr", (s, e)) for s, e in instr]
    items += [(win[i][0], "line", i) for i in sure]
    items.sort(key=lambda x: (x[0], x[1] != "instr"))
    unsure = [i for i in range(len(lyrics.lines)) if i not in ws]
    out: list[str] = []
    sung_before = False
    after_instr = True
    n_part = 0
    section_name: str | None = None
    emitted = set()

    def header(name: str):
        out.extend(["", f"[{name}]"])

    def lyric_line(i: int):
        nonlocal section_name, n_part, after_instr
        if i in lyrics.sections:
            section_name = lyrics.sections[i]
            header(section_name)
        elif after_instr:
            if section_name is None:
                n_part += 1
            header(section_name or f"Dio {n_part}")
        after_instr = False
        row = _chord_row(lyrics.lines[i], [(wi, lab) for wi, lab, _ in above.get(i, [])])
        if row:
            out.append(row)
        out.append(lyrics.lines[i])
        emitted.add(i)

    for k, (_, kind, val) in enumerate(items):
        if kind == "instr":
            s, e = val
            rows = _bars(chords, beats, s, e)
            if not rows:
                continue
            last = not any(x[1] == "line" for x in items[k + 1:])
            header("Intro" if not sung_before else ("Outro" if last else "Instrumental"))
            out.append("| " + " | ".join(rows) + " |")
            after_instr = True
            continue
        i = val
        for j in unsure:
            if j < i and j not in emitted:
                lyric_line(j)
        lyric_line(i)
        sung_before = True
    for j in unsure:
        if j not in emitted:
            lyric_line(j)
    text = "\n".join(out).strip() + "\n"
    return Placed(text, unsure, instr, above)


def place_draft_chords(lyrics: Lyrics, words: list[dict], data: dict) -> str:
    """Pogled Uz pjesmu, Zalijepi tekst: akordi nacrta (ne modela) iznad riječi koja se pjeva pri promjeni.

    data su podaci editora: akordi u tonalitetu snimka, pa se vraćaju u tonalitet teksta (transpose)."""
    from engine.align import transpose_label
    from engine.chart import parse_chart

    t = data.get("transpose", 0)
    chords = [{"c": c["c"] if c["c"] == "N" else transpose_label(c["c"], -t), "s": float(c["s"]), "e": float(c["e"])}
              for c in data["chords"] if c["c"] != "X"]
    if not chords:
        raise ValueError("Nacrt nema akorda")
    placed = place_chords(lyrics, words, chords, data.get("beat_grid") or [], max(c["e"] for c in chords))
    parse_chart(placed.text)  # izlaz mora biti ispravan akordi.txt prije nego što se išta upiše
    return placed.text


def spread_words(lyrics: Lyrics, starts: list[tuple[int, float]]) -> list[dict]:
    """Procjena riječi iz početaka stihova (.lrc): ravnomjerno, najviše pola sekunde po riječi."""
    out = []
    for k, (line, s) in enumerate(starts):
        n = len(lyrics.lines[line].split())
        gap = (starts[k + 1][1] if k + 1 < len(starts) else s + 4.0) - s
        step = min(gap, max(1.0, 0.5 * n)) / n
        out.extend({"line": line, "i": i, "s": round(s + i * step, 3), "e": round(s + (i + 1) * step, 3), "p": 1.0}
                   for i in range(n))
    return out
