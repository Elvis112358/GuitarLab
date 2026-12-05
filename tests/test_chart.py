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
