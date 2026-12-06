"""Doc verzije sa servera → akordi.txt; ono što se upiše mora se pročitati u isti niz akorada (parse_chart)."""
import pytest

from engine.chart import line_kind, parse_chart
from tests.server.helpers import doc as server_doc
from tools.docchart import DocChartError, doc_chord_sequence, doc_to_chart


def part(naziv, taktovi, instrumental=False):
    return {"naziv": naziv, "instrumental": instrumental, "taktovi": [{"akordi": a, "tekst": t} for a, t in taktovi]}


def make(*parts):
    return {"format": 1, "tonalitet": "Am", "dijelovi": list(parts)}


def labels(text):
    return [c.label for c in parse_chart(text).chords]


def test_roundtrip_simple():
    d = server_doc()
    text = doc_to_chart(d)
    assert labels(text) == doc_chord_sequence(d) == ["Am", "C", "G", "Am"]
    assert "[Uvod]" in text and "[Strofa 1]" in text and "Godine prolaze" in text


def test_instrumental_part_uses_bar_lines():
    d = make(part("Solo", [(["Bm"], ""), (["F#"], ""), (["E", "E7"], ""), (["Bm"], ""), (["D"], "")], True))
    lines = doc_to_chart(d).splitlines()
    assert lines[0] == "[Solo]"
    assert lines[1].startswith("|") and lines[1].count("|") == 5 and line_kind(lines[1]) == "bar"
    assert line_kind(lines[2]) == "bar" and "D" in lines[2]
    beats = [c.beats for c in parse_chart("\n".join(lines)).chords]
    assert beats[:4] == [4, 4, 2, 2]


def test_multi_chord_bar_columns():
    d = make(part("Strofa", [(["Am", "E7"], "Ja sam"), (["Dm"], "tvoj")]))
    text = doc_to_chart(d)
    chords_row, lyric_row = text.splitlines()[1:3]
    assert lyric_row.startswith("Ja sam")
    assert chords_row.index("Am") == 0 and chords_row.index("Dm") == lyric_row.index("tvoj")
    assert 0 < chords_row.index("E7") < chords_row.index("Dm") - 2
    assert labels(text) == ["Am", "E7", "Dm"]


def test_tight_bar_widens_lyric():
    d = make(part("Strofa", [(["Am", "E7", "Dm", "G7"], "Ja"), (["C"], "ti")]))
    text = doc_to_chart(d)
    chords_row, lyric_row = text.splitlines()[1:3]
    assert chords_row.index("C") == lyric_row.index("ti")
    assert labels(text) == ["Am", "E7", "Dm", "G7", "C"]


def test_bar_without_lyrics_keeps_chords():
    d = make(part("Strofa", [(["Am"], "Prvi stih"), (["C"], ""), (["G"], "treći")]))
    assert labels(doc_to_chart(d)) == ["Am", "C", "G"]
    d2 = make(part("Strofa", [(["Am"], "Prvi"), (["F"], "")]), part("Refren", [(["C"], ""), (["G"], "")]))
    assert labels(doc_to_chart(d2)) == ["Am", "F", "C", "G"]


def test_long_part_wraps_rows():
    d = make(part("Strofa", [([c], "riječ " * 3) for c in ["Am", "C", "G", "F", "Am", "C"]]))
    text = doc_to_chart(d)
    lyric_rows = [ln for ln in text.splitlines() if line_kind(ln) == "lyric"]
    assert len(lyric_rows) >= 2 and all(len(r.rstrip()) <= 60 for r in lyric_rows)
    assert labels(text) == doc_chord_sequence(d)


def test_sequence_merges_neighbours_and_skips_empty_bars():
    d = make(part("A", [(["Am"], "x"), (["Am"], "y"), ([], "z"), (["C"], "w")]), part("B", [(["C"], ""), (["N"], "")], True))
    assert doc_chord_sequence(d) == ["Am", "C", "N"]
    assert labels(doc_to_chart(d)) == ["Am", "C", "N"]


def test_ambiguous_lyric_rejected():
    with pytest.raises(DocChartError, match="Red"):
        doc_to_chart(make(part("Strofa", [(["Am"], "A E")])))


def test_unknown_chord_rejected():
    with pytest.raises(DocChartError, match="Xyz"):
        doc_to_chart(make(part("Strofa", [(["Xyz"], "tekst")])))


def test_newlines_in_text_and_names_are_flattened():
    d = make(part("Strofa\n1", [(["Am"], "prvi\nred")]))
    text = doc_to_chart(d)
    assert "[Strofa 1]" in text and "prvi red" in text


def test_roundtrip_from_publish():
    from desktop.objava import build_doc
    from tests.desktop.test_objava import BEATS, CHORDS, LINES, SECTIONS
    d, _, warnings = build_doc(CHORDS, BEATS, "Am", SECTIONS, LINES)
    assert not warnings
    assert labels(doc_to_chart(d)) == doc_chord_sequence(d)
