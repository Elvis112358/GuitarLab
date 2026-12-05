"""Čitanje teksta s akordima (akordi.txt).

Format:
    [Strofa 1]              naziv dijela
    Bm              F#      red akorda (svi tokeni su akordi); kolona se pamti
    Još uvek seća me sve    red teksta ispod reda akorda
    | Bm | F# E |           taktovi: jedan akord po taktu ili više jednako podijeljenih
    Takt: 3/4               broj doba u taktu za taktove od tog mjesta (zadano 4)
Ostali redovi se zanemaruju za akorde, a čuvaju kao tekst.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path

from engine.evaluate import is_chord_label, to_mirex

_HEADER = re.compile(r"^\s*\[(.+?)\]\s*$")
_METER = re.compile(r"^\s*takt\s*:\s*(\d+)\s*/\s*(\d+)\s*$", re.IGNORECASE)
_TOKEN = re.compile(r"\S+")
# Token koji izgleda kao akord (i kad ga rječnik ne zna): korijen + uobičajeni nastavci.
# „Bio“, „Da“, „Ali“ nisu akordi jer slova iza korijena nisu nastavci akorda.
_SHAPE = re.compile(r"^(N\.C\.|[A-H][#b]?(m|maj|min|dim|aug|sus|add|M|\+|-|°|ø|#|b|\d|\(|\))*(/[A-H][#b]?)?)$")
_HOLD = re.compile(r"^[-/.%]+$")  # „Bm - - - F#“: crtice drže akord


# Dio bez pjevanja po nazivu: „Intro“, „Solo · Nastavak 1“… Takav dio nema stihova, a u ground truth je instrumental.
_INSTRUMENTAL = re.compile(r"^\s*(intro|uvod|instrumental|solo|outro|interlude|me(đ|dj)uigra|za(vr|vrš)etak)",
                           re.IGNORECASE)


def is_instrumental(name: str | None) -> bool:
    return bool(name and _INSTRUMENTAL.match(name))


class ChartError(ValueError):
    pass


@dataclass
class ChartChord:
    label: str
    line: int
    col: int
    section: int
    beats: float | None = None
    tokens: list[tuple[int, int]] = field(default_factory=list)  # (red, kolona) svih tokena; spojeni ih ima više

    def __post_init__(self):
        if not self.tokens:
            self.tokens = [(self.line, self.col)]


@dataclass
class ChartLine:
    chords: list[tuple[int, str]]
    lyric: str | None


@dataclass
class Section:
    name: str
    lines: list[ChartLine] = field(default_factory=list)


@dataclass
class Chart:
    sections: list[Section]
    chords: list[ChartChord]


def _label(token: str) -> str:
    return "N" if to_mirex(token) == "N" else token


def _bar_chords(line: str, lineno: int, section: int, beats_per_bar: int) -> list[ChartChord]:
    out = []
    pos = 0
    for part in line.split("|"):
        start = line.index(part, pos) if part else pos
        pos = start + len(part) + 1
        tokens = list(_TOKEN.finditer(part))
        for m in tokens:
            if not is_chord_label(m.group()):
                raise ChartError(f"red {lineno}, kolona {start + m.start() + 1}: nepoznat akord '{m.group()}'")
            out.append(ChartChord(_label(m.group()), lineno, start + m.start(), section, beats_per_bar / len(tokens)))
    return out


def _merge(chords: list[ChartChord]) -> list[ChartChord]:
    merged: list[ChartChord] = []
    for c in chords:
        if merged and merged[-1].label == c.label:
            prev = merged[-1]
            prev.beats = prev.beats + c.beats if prev.beats is not None and c.beats is not None else None
            prev.tokens = prev.tokens + c.tokens
        else:
            merged.append(ChartChord(c.label, c.line, c.col, c.section, c.beats, list(c.tokens)))
    return merged


def _chord_tokens(line: str) -> list:
    return [t for t in _TOKEN.finditer(line) if not _HOLD.match(t.group())]


def line_kind(line: str) -> str:
    """Vrsta reda u akordi.txt: blank, header, meter, bar, hold (samo „-“), chords ili lyric."""
    if not line.strip():
        return "blank"
    if _HEADER.match(line):
        return "header"
    if _METER.match(line):
        return "meter"
    stripped = line.strip()
    if stripped.startswith("|") and stripped.endswith("|") and len(stripped) > 1:
        return "bar"
    tokens = _chord_tokens(line)
    if not tokens:
        return "hold"
    shaped = [is_chord_label(t.group()) or bool(_SHAPE.match(t.group())) for t in tokens]
    # Većina tokena liči na akord; kod neriješenog („E da“ / „Bm Fxx“) red s malim slovom je tekst.
    tie = 2 * sum(shaped) == len(shaped) and not any(t.group()[0].islower() for t in tokens)
    return "chords" if sum(shaped) > len(shaped) / 2 or tie else "lyric"


def parse_chart(text: str) -> Chart:
    sections: list[Section] = []
    chords: list[ChartChord] = []
    beats_per_bar = 4
    pending: ChartLine | None = None

    def current() -> Section:
        if not sections:
            sections.append(Section("Uvod"))
        return sections[-1]

    def flush():
        nonlocal pending
        if pending is not None:
            current().lines.append(pending)
            pending = None

    for lineno, raw in enumerate(text.lstrip("﻿").splitlines(), start=1):
        line = raw.rstrip()
        kind = line_kind(line)
        if kind == "blank":
            flush()
            continue
        if kind == "header":
            flush()
            sections.append(Section(_HEADER.match(line).group(1).strip()))
            continue
        if kind == "meter":
            flush()
            beats_per_bar = int(_METER.match(line).group(1))
            continue
        if kind == "bar":
            flush()
            current()
            bar = _bar_chords(line, lineno, len(sections) - 1, beats_per_bar)
            chords.extend(bar)
            current().lines.append(ChartLine([(c.col, c.label) for c in bar], None))
            continue
        if kind == "hold":  # samo „-“: red akorada bez promjene (akord se drži), stih ispod mu pripada
            flush()
            current()
            pending = ChartLine([], None)
            continue
        if kind == "chords":
            tokens = _chord_tokens(line)
            # Red akorda: svaki token mora biti poznat akord, inače greška (nikad tiho preskakanje).
            bad = next((t for t in tokens if not is_chord_label(t.group())), None)
            if bad is not None:
                raise ChartError(f"red {lineno}, kolona {bad.start() + 1}: nepoznat akord '{bad.group()}'")
            flush()
            current()
            row = [ChartChord(_label(t.group()), lineno, t.start(), len(sections) - 1) for t in tokens]
            chords.extend(row)
            pending = ChartLine([(c.col, c.label) for c in row], None)
            continue
        if pending is not None:
            pending.lyric = line
            flush()
        else:
            current().lines.append(ChartLine([], line))
    flush()
    if not chords:
        raise ChartError("tekst nema nijednog akorda")
    return Chart(sections, _merge(chords))


def read_chart(path: Path) -> Chart:
    try:
        return parse_chart(Path(path).read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError:
        raise ChartError(f"{path}: fajl nije u UTF-8 kodiranju; sačuvaj ga kao UTF-8") from None
    except ChartError as e:
        raise ChartError(f"{path}: {e}") from None
