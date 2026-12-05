import re

import pytest

from engine.chart import ChartError, parse_chart, read_chart

SONG = """[Strofa 1]
Bm              F#
Još uvek seća me sve
E               Bm
na tebe ovaj grad

[Refren]
D       A
ti si otišla
"""


def labels(chart):
    return [c.label for c in chart.chords]


def test_sections_and_sequence():
    chart = parse_chart(SONG)
    assert [s.name for s in chart.sections] == ["Strofa 1", "Refren"]
    assert labels(chart) == ["Bm", "F#", "E", "Bm", "D", "A"]
    first = chart.chords[0]
    assert (first.line, first.col, first.section) == (2, 0, 0)
    assert chart.chords[1].col == 16
    assert chart.sections[0].lines[0].lyric == "Još uvek seća me sve"
    assert chart.sections[0].lines[0].chords == [(0, "Bm"), (16, "F#")]


def test_text_before_first_header_is_uvod():
    chart = parse_chart("Bm F#\n[Strofa]\nE\n")
    assert [s.name for s in chart.sections] == ["Uvod", "Strofa"]


def test_bars():
    chart = parse_chart("[Instrumental]\n| Bm | F# E |\nTakt: 3/4\n| D |\n")
    assert [(c.label, c.beats) for c in chart.chords] == [("Bm", 4), ("F#", 2), ("E", 2), ("D", 3)]


def test_merges_repeated_chord():
    chart = parse_chart("Bm   D   Bm\nprvi red\nBm   E\ndrugi red\n")
    assert labels(chart) == ["Bm", "D", "Bm", "E"]
    bars = parse_chart("| Bm | Bm |\n")
    assert [(c.label, c.beats) for c in bars.chords] == [("Bm", 8)]


def test_lyric_line_with_chord_words():
    chart = parse_chart("Bm\nA ja te volim\nF#\nE da\nBm\nNe\n")
    assert labels(chart) == ["Bm", "F#", "Bm"]
    assert [l.lyric for l in chart.sections[0].lines] == ["A ja te volim", "E da", "Ne"]


def test_unknown_chord_errors():
    with pytest.raises(ChartError, match=r"red 1.*Fxx"):
        parse_chart("Bm  Fxx  D\n")


def test_nc_is_n():
    assert labels(parse_chart("Bm N.C. D\n")) == ["Bm", "N", "D"]


def test_read_chart_bom_unicode(tmp_path):
    path = tmp_path / "Još uvek" / "akordi.txt"
    path.parent.mkdir()
    path.write_text("﻿" + SONG, encoding="utf-8")
    assert labels(read_chart(path))[:2] == ["Bm", "F#"]


def test_read_chart_error_names_file(tmp_path):
    path = tmp_path / "akordi.txt"
    path.write_text("Bm Fxx D\n", encoding="utf-8")
    with pytest.raises(ChartError, match="akordi.txt"):
        read_chart(path)


def test_no_chords_errors():
    with pytest.raises(ChartError, match="nijednog akorda"):
        parse_chart("samo tekst\nbez akorada\n")


@pytest.mark.parametrize("line,bad", [("Bm   Fxx", "Fxx"), ("C7b9", "C7b9"), ("E7+  Am", "E7+")])
def test_unknown_chord_never_dropped(line, bad):
    with pytest.raises(ChartError, match=re.escape(f"nepoznat akord '{bad}'")):
        parse_chart(f"[A]\n{line}\nneki tekst\n")


def test_power_chords_and_balkan_half_diminished():
    chart = parse_chart("[A]\nE5   A5   Am7-5\nneki tekst\n")
    assert [c.label for c in chart.chords] == ["E5", "A5", "Am7-5"]


def test_hold_dashes_ignored_on_chord_line():
    chart = parse_chart("[A]\nBm - - - F#\nneki tekst\n")
    assert [c.label for c in chart.chords] == ["Bm", "F#"]


def test_capitalized_lyric_words_stay_lyrics():
    chart = parse_chart("[A]\nBm   F#\nBio sam Ali Da\nEvo Dok\n")
    assert [c.label for c in chart.chords] == ["Bm", "F#"]


@pytest.mark.parametrize("encoding", ["cp1250", "utf-16"])
def test_read_chart_non_utf8_names_file(tmp_path, encoding):
    f = tmp_path / "akordi.txt"
    f.write_text("[A]\nBm\nšuma\n", encoding=encoding)
    with pytest.raises(ChartError, match="akordi.txt.*UTF-8"):
        read_chart(f)


def test_merged_chord_keeps_all_its_tokens():
    ch = parse_chart("[S]\nBm  Bm   F#\ntekst\n| F# | E |\n")
    assert [(c.label, c.tokens) for c in ch.chords] == [("Bm", [(2, 0), (2, 4)]), ("F#", [(2, 9), (4, 2)]), ("E", [(4, 7)])]


def test_dash_only_row_is_an_empty_chord_row():
    """„-“ iznad stiha: akord se tu ne mijenja (mjesto za akord koji fali)."""
    chart = parse_chart("[A]\nBm\nprvi stih\n-\ndrugi stih\n")
    assert [c.label for c in chart.chords] == ["Bm"]
    assert [(ln.chords, ln.lyric) for ln in chart.sections[0].lines] == [([(0, "Bm")], "prvi stih"), ([], "drugi stih")]


def test_is_instrumental_by_name():
    from engine.chart import is_instrumental
    assert is_instrumental("Solo · Nastavak 1") and is_instrumental("Intro") and is_instrumental("Instrumental")
    assert not is_instrumental("Strofa 1") and not is_instrumental("Nastavak 1") and not is_instrumental(None)
