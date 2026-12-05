"""Izmjena akorada u tekstu akordi.txt bez pomjeranja stihova.

Akordi stoje u koloni iznad riječi, pa se novi akord upisuje na isto mjesto. Duži akord gura susjede udesno
samo koliko mora (barem jedan razmak, ako ga je bilo).
"""
import re

from engine.align import transpose_label
from engine.chart import _HOLD, line_kind
from engine.evaluate import is_chord_label, to_mirex

_PIECE = re.compile(r"\||[^\s|]+")  # „|“ je zaseban komad, da se taktovi „|Bm|“ ne slijepe s akordom


def _rewrite_line(line: str, changes: dict[int, str]) -> str:
    body, cr = (line[:-1], "\r") if line.endswith("\r") else (line, "")
    out, prev_old_end, prev_new_end = "", 0, 0
    for m in _PIECE.finditer(body):
        tok = changes.get(m.start(), m.group())
        gap = 1 if m.start() > prev_old_end else 0
        col = max(m.start(), prev_new_end + gap) if out else m.start()
        out = out.ljust(col) + tok
        prev_old_end, prev_new_end = m.end(), len(out)
    return out + cr if out else line


def rewrite_tokens(text: str, changes: dict[tuple[int, int], str]) -> str:
    """Zamijeni tokene na (red od 1, kolona od 0) novim tekstom; ostali tokeni zadržavaju kolonu gdje mogu."""
    lines = text.split("\n")
    by_line: dict[int, dict[int, str]] = {}
    for (lineno, col), new in changes.items():
        if not 1 <= lineno <= len(lines) or not any(m.start() == col for m in _PIECE.finditer(lines[lineno - 1])):
            raise ValueError(f"red {lineno}, kolona {col + 1}: tu nema akorda")
        by_line.setdefault(lineno, {})[col] = new
    for lineno, ch in by_line.items():
        lines[lineno - 1] = _rewrite_line(lines[lineno - 1], ch)
    return "\n".join(lines)


def transpose_text(text: str, semis: int) -> str:
    """Svi akordi u redovima akorada i taktova pomjereni za `semis` polutona; stihovi, N.C. i „-“ ostaju."""
    if semis % 12 == 0:
        return text
    changes = {}
    for lineno, line in enumerate(text.split("\n"), start=1):
        if line_kind(line.rstrip("\r")) not in ("chords", "bar"):
            continue
        for m in _PIECE.finditer(line):
            tok = m.group()
            if tok == "|" or _HOLD.match(tok) or not is_chord_label(tok) or to_mirex(tok) == "N":
                continue
            changes[(lineno, m.start())] = transpose_label(tok, semis)
    return rewrite_tokens(text, changes)
