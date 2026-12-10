"""Izmjene akordi.txt iz pogleda „Uz pjesmu“: akord iznad riječi (pomjeri, obriši, dodaj) i tekst riječi.

Adresa je kao u podacima stranice (`chart_lines`): dio `sec`, red u dijelu `li`, akord `ci` u `chords` tog reda,
riječ `word` u `lyric.split()`. Sve funkcije primaju i vraćaju cijeli tekst; kad izmjena nije moguća bacaju
ValueError s porukom za korisnika i tekst se ne mijenja.
"""
import re

from engine.chart import _HOLD, _TOKEN, ChartError, line_kind, parse_chart
from engine.evaluate import is_chord_label

BOM = "﻿"
Rows = list[list[tuple[int | None, int | None]]]


def _split(text: str) -> tuple[bool, list[str], list[str]]:
    """(BOM, redovi bez kraja reda, krajevi redova): kao parse_chart (bez BOM-a, splitlines)."""
    bom = text.startswith(BOM)
    body = text[1:] if bom else text
    raw = body.splitlines(keepends=True)
    lines = [r.rstrip("\r\n\x0b\x0c\x1c\x1d\x1e\x85  ") for r in raw]
    ends = [r[len(l):] for r, l in zip(raw, lines)]
    return bom, lines, ends


def _join(bom: bool, lines: list[str], ends: list[str]) -> str:
    return (BOM if bom else "") + "".join(l + e for l, e in zip(lines, ends))


def line_rows(text: str) -> Rows:
    """Za svaki red podataka stranice: (broj reda akorada, broj reda stiha), brojevi od 1; nema ga → None."""
    sections: Rows = []
    pending: list | None = None

    def current() -> list:
        if not sections:
            sections.append([])
        return sections[-1]

    def flush():
        nonlocal pending
        if pending is not None:
            current().append(tuple(pending))
            pending = None

    _, lines, _ = _split(text)
    for lineno, raw in enumerate(lines, start=1):
        kind = line_kind(raw.rstrip())
        if kind in ("blank", "meter"):
            flush()
        elif kind == "header":
            flush()
            sections.append([])
        elif kind == "bar":
            flush()
            current().append((lineno, None))
        elif kind in ("hold", "chords"):
            flush()
            current()
            pending = [lineno, None]
        elif pending is not None:
            pending[1] = lineno
            flush()
        else:
            current().append((None, lineno))
    flush()
    return sections


def word_spans(lyric: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in _TOKEN.finditer(lyric)]


def word_at(spans: list[tuple[int, int]], col: int) -> int | None:
    """Riječ ispod kolone: riječ koja sadrži kolonu, u razmaku sljedeća, iza kraja zadnja (kao wordAt u lyrics.ts)."""
    if not spans:
        return None
    return next((i for i, (_, end) in enumerate(spans) if end > col), len(spans) - 1)


class _Line:
    """Jedan red podataka stranice u tekstu: red akorada (ako ga ima) i red stiha (ako ga ima)."""

    def __init__(self, text: str, sec: int, li: int):
        rows = line_rows(text)
        if not _is_index(sec) or sec >= len(rows) or not _is_index(li) or li >= len(rows[sec]):
            raise ValueError("Taj red ne postoji u tekstu: osvježi editor")
        self.bom, self.lines, self.ends = _split(text)
        self.chord_row, self.lyric_row = rows[sec][li]
        crow = self.lines[self.chord_row - 1] if self.chord_row else ""
        self.bar = self.chord_row is not None and line_kind(crow.rstrip()) == "bar"
        self.tokens = [] if self.bar else [(m.start(), m.group()) for m in _TOKEN.finditer(crow)
                                           if not _HOLD.match(m.group())]
        self.holds = not self.bar and any(_HOLD.match(m.group()) for m in _TOKEN.finditer(crow))
        self.lyric = self.lines[self.lyric_row - 1] if self.lyric_row else ""
        self.spans = word_spans(self.lyric)

    def need_lyric(self):
        if self.bar:
            raise ValueError("Akord u taktu se mijenja samo oznakom (ili u pogledu Tekst)")
        if not self.spans:
            raise ValueError("Ovaj red nema teksta")

    def need_plain(self):
        if self.holds:
            raise ValueError("Red akorada ima i druge oznake: izmijeni ga u pogledu Tekst")

    def word_col(self, word: int) -> int:
        if not _is_index(word) or word >= len(self.spans):
            raise ValueError("Ta riječ ne postoji u stihu: osvježi editor")
        return self.spans[word][0]

    def chord(self, ci: int) -> int:
        if self.bar:
            raise ValueError("Akord u taktu se mijenja samo oznakom (ili u pogledu Tekst)")
        if not _is_index(ci) or ci >= len(self.tokens):
            raise ValueError("Taj akord ne postoji u stihu: osvježi editor")
        return ci

    def taken(self, word: int, skip: int | None = None) -> bool:
        return any(word_at(self.spans, col) == word for k, (col, _) in enumerate(self.tokens) if k != skip)

    def text(self) -> str:
        return _join(self.bom, self.lines, self.ends)


def _is_index(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def _layout(tokens: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Tokeni po koloni; token koji bi se preklopio s prethodnim gura se desno (bar jedan razmak)."""
    out: list[tuple[int, str]] = []
    for col, tok in sorted(tokens, key=lambda t: t[0]):
        if out:
            col = max(col, out[-1][0] + len(out[-1][1]) + 1)
        out.append((col, tok))
    return out


def _render(tokens: list[tuple[int, str]]) -> str:
    row = ""
    for col, tok in tokens:
        row = row.ljust(col) + tok
    return row


def _set_chords(ln: _Line, tokens: list[tuple[int, str]], want: list[int | None]):
    """Upiše red akorada; `want[k]` je riječ iznad koje token k mora stajati (None: bez provjere)."""
    order = sorted(range(len(tokens)), key=lambda k: tokens[k][0])
    placed = _layout([tokens[k] for k in order])
    for (col, _), k in zip(placed, order):
        if want[k] is not None and word_at(ln.spans, col) != want[k]:
            raise ValueError("Akord ne stane iznad te riječi: susjedni akord je preširok. Izmijeni red u pogledu Tekst.")
    row = _render(placed)
    if ln.chord_row is None:
        ln.lines.insert(ln.lyric_row - 1, row)
        ln.ends.insert(ln.lyric_row - 1, ln.ends[ln.lyric_row - 1] or "\n")
    else:
        ln.lines[ln.chord_row - 1] = row


def _shape(text: str) -> tuple[list[str], list[list[bool]]]:
    """Akordi redom (prije spajanja) i oblik pjesme: po dijelu, za svaki red ima li stih."""
    try:
        chart = parse_chart(text)
    except ChartError:
        raise ValueError("Izmjena bi pokvarila tekst: uradi je u pogledu Tekst") from None
    labels = [lab for sec in chart.sections for ln in sec.lines for _, lab in ln.chords]
    return labels, [[ln.lyric is None for ln in sec.lines] for sec in chart.sections]


def _guard(old: str, new: str, added: int) -> str:
    """Izmjena smije promijeniti samo ono što traži: isti redovi i dijelovi, a akorada `added` više (ili manje)."""
    (a, sa), (b, sb) = _shape(old), _shape(new)
    if sa != sb or len(b) != len(a) + added or (added == 0 and a != b):
        raise ValueError("Izmjena bi promijenila akorde ili redove pjesme: uradi je u pogledu Tekst")
    return new


def _words_now(ln: _Line) -> list[int | None]:
    return [word_at(ln.spans, col) for col, _ in ln.tokens]


def move_chord(text: str, sec: int, li: int, ci: int, word: int) -> str:
    ln = _Line(text, sec, li)
    ci = ln.chord(ci)
    ln.need_lyric()
    ln.need_plain()
    col = ln.word_col(word)
    want = _words_now(ln)
    # redoslijed akorada u stihu ostaje isti: inače bi se promijenio niz akorada, ne samo mjesto
    if any((k < ci and w > word) or (k > ci and w < word) for k, w in enumerate(want) if k != ci and w is not None):
        raise ValueError("Akord ne može preći drugi akord")
    if ln.taken(word, skip=ci):
        raise ValueError("Iznad te riječi već je akord")
    want[ci] = word
    tokens = list(ln.tokens)
    tokens[ci] = (col, tokens[ci][1])
    _set_chords(ln, tokens, want)
    return _guard(text, ln.text(), 0)


def delete_chord(text: str, sec: int, li: int, ci: int) -> str:
    ln = _Line(text, sec, li)
    ci = ln.chord(ci)
    row = ln.lines[ln.chord_row - 1]
    col, tok = ln.tokens[ci]
    row = (row[:col] + " " * len(tok) + row[col + len(tok):]).rstrip()
    if row.strip():
        ln.lines[ln.chord_row - 1] = row
        out = ln.text()
    else:  # red bez akorada nestaje; ako bi se stih tako vezao za red akorada iznad, ostaje „-“ (akord se drži)
        hold = _join(ln.bom, ln.lines[:ln.chord_row - 1] + ["-"] + ln.lines[ln.chord_row:], ln.ends)
        del ln.lines[ln.chord_row - 1]
        del ln.ends[ln.chord_row - 1]
        out = ln.text()
    if not any(c for sec in line_rows(out) for c, _ in sec if c and _has_chord(out, c)):
        raise ValueError("Pjesma mora imati bar jedan akord")
    if not row.strip() and _shape(out)[1] != _shape(text)[1]:
        out = hold
    return _guard(text, out, -1)


def _has_chord(text: str, row: int) -> bool:
    line = _split(text)[1][row - 1]
    return any(not _HOLD.match(m.group()) and m.group() != "|" for m in _TOKEN.finditer(line))


def add_chord(text: str, sec: int, li: int, word: int, label: str) -> str:
    ln = _Line(text, sec, li)
    if not isinstance(label, str) or not is_chord_label(label.strip()):
        raise ValueError(f"Nepoznat akord: '{label}'")
    ln.need_lyric()
    ln.need_plain()
    col = ln.word_col(word)
    if ln.taken(word):
        raise ValueError("Iznad te riječi već je akord")
    _set_chords(ln, ln.tokens + [(col, label.strip())], _words_now(ln) + [word])
    return _guard(text, ln.text(), 1)


def rename_word(text: str, sec: int, li: int, word: int, new: str) -> str:
    if not isinstance(new, str) or not new.strip() or re.search(r"\s", new.strip()):
        raise ValueError("Riječ ne može biti prazna ni imati razmak")
    new = new.strip()
    ln = _Line(text, sec, li)
    ln.need_lyric()
    start = ln.word_col(word)
    end = ln.spans[word][1]
    want = _words_now(ln)
    diff = len(new) - (end - start)
    ln.lines[ln.lyric_row - 1] = ln.lyric[:start] + new + ln.lyric[end:]
    ln.spans = word_spans(ln.lines[ln.lyric_row - 1])
    if ln.tokens:
        # akord u sredini riječi ostaje u riječi (nikad lijevo od njenog početka), akordi iza nje se pomjere
        tokens = [(col + diff if col >= end else start + min(col - start, max(0, len(new) - 1)) if col > start else col, tok)
                  for col, tok in ln.tokens]
        if ln.holds:  # red s crticama: samo pomjeri tokene akorada, crtice ostaju na mjestu
            if diff:
                raise ValueError("Red akorada ima i druge oznake: izmijeni ga u pogledu Tekst")
        else:
            _set_chords(ln, tokens, want)
    return _guard(text, ln.text(), 0)
