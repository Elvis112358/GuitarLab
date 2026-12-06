"""Doc verzije sa servera (dijelovi → taktovi → akordi i tekst) u akordi.txt, format engine/chart.py.

Pjevani dio: red akorada iznad reda teksta, prvi akord takta iznad početka teksta tog takta. Instrumentalni dio (ili dio
bez teksta): redovi taktova „| A | B C |“. Na kraju se tekst pročita parserom: niz akorada mora biti isti kao u doc-u, a
svaki red teksta mora ostati tekst (stih „A E“ bi se pročitao kao akordi) — inače DocChartError, nikad tiho.
"""
from engine.chart import ChartError, line_kind, parse_chart
from engine.evaluate import is_chord_label, to_mirex

BARS_PER_ROW = 4
MAX_ROW_TEXT = 40
EMPTY_BAR = 4  # širina takta bez teksta


class DocChartError(ValueError):
    pass


def _flat(s) -> str:
    return " ".join(str(s or "").split())


def _is_n(label: str) -> bool:
    return to_mirex(label) == "N"


def _token(label: str) -> str:
    return "N.C." if _is_n(label) else label


def _bars(doc: dict) -> list[tuple[int, list[str], str]]:
    out = []
    for i, part in enumerate(doc.get("dijelovi") or []):
        for bar in part.get("taktovi") or []:
            labels = [str(a).strip() for a in bar.get("akordi") or [] if str(a).strip()]
            for a in labels:
                if not is_chord_label(a):
                    raise DocChartError(f"Nepoznat akord '{a}' u dijelu „{_flat(part.get('naziv'))}“")
            out.append((i, labels, _flat(bar.get("tekst"))))
    return out


def doc_chord_sequence(doc: dict) -> list[str]:
    """Oznake redom kako ih parser vraća: bez praznih taktova, susjedni isti spojeni (engine.chart._merge)."""
    out: list[str] = []
    for _, labels, _ in _bars(doc):
        for a in labels:
            a = "N" if _is_n(a) else a
            if not out or out[-1] != a:
                out.append(a)
    return out


def _bar_line(bars: list[tuple[list[str], str]]) -> str:
    cells = [(" " + " ".join(_token(a) for a in labels) + " ") if labels else " " * EMPTY_BAR for labels, _ in bars]
    return "|" + "|".join(cells) + "|"


def _sung_rows(bars: list[tuple[list[str], str]]) -> list[str]:
    """Red akorada i red teksta za taktove jednog reda; prazan tekst svih taktova → red taktova."""
    if not any(text for _, text in bars):
        return [_bar_line(bars)]
    chords, lyric = "", ""
    for labels, text in bars:
        tokens = [_token(a) for a in labels]
        need = sum(len(t) for t in tokens) + max(len(tokens) - 1, 0)
        width = max(len(text), need, EMPTY_BAR if not text else 0)
        start = len(lyric) + (1 if lyric else 0)
        lyric = (lyric + " " if lyric else "") + text.ljust(width)
        chords = chords.ljust(start)
        end = start - 1  # zadnja zauzeta kolona u redu akorada
        for k, t in enumerate(tokens):
            even = start + round(k * width / len(tokens))
            rest = sum(len(x) for x in tokens[k:]) + (len(tokens) - 1 - k)
            pos = min(max(even, end + 2 if k else start), start + width - rest)
            chords = chords.ljust(pos) + t
            end = pos + len(t) - 1
    return [chords.rstrip(), lyric.rstrip()]


def _rows(bars: list[tuple[list[str], str]]) -> list[list[tuple[list[str], str]]]:
    rows: list[list[tuple[list[str], str]]] = []
    length = 0
    for bar in bars:
        add = len(bar[1]) + 1
        if not rows or len(rows[-1]) >= BARS_PER_ROW or (rows[-1] and length + add > MAX_ROW_TEXT + 1):
            rows.append([])
            length = 0
        rows[-1].append(bar)
        length += add
    return rows


def doc_to_chart(doc: dict) -> str:
    bars = _bars(doc)
    lines: list[str] = []
    for i, part in enumerate(doc.get("dijelovi") or []):
        own = [(labels, text) for p, labels, text in bars if p == i]
        if lines:
            lines.append("")
        lines.append(f"[{_flat(part.get('naziv')) or 'Dio'}]")
        if part.get("instrumental") or not any(text for _, text in own):
            lines += [_bar_line(own[k:k + BARS_PER_ROW]) for k in range(0, len(own), BARS_PER_ROW)]
        else:
            for row in _rows(own):
                lines += _sung_rows(row)
    text = "\n".join(lines) + "\n"
    _check(doc, text)
    return text


def _check(doc: dict, text: str) -> None:
    rows = text.splitlines()
    for n, row in enumerate(rows, start=1):
        prev = rows[n - 2] if n > 1 else ""
        if line_kind(prev) == "chords" and line_kind(row) != "lyric" and row.strip():
            raise DocChartError(f"Red {n}: tekst „{row.strip()}“ bi se pročitao kao {line_kind(row)}, ne kao stih")
    try:
        got = [c.label for c in parse_chart(text).chords]
    except ChartError as e:
        raise DocChartError(f"Red ?: {e}") from None
    if got != doc_chord_sequence(doc):
        raise DocChartError(f"Red ?: niz akorada se ne poklapa nakon čitanja ({got} ≠ {doc_chord_sequence(doc)})")
