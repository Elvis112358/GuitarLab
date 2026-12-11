"""Uvoz .lrc (pogled Uz pjesmu, plan 2B): redovi s vremenom i poklapanje sa stihovima pjesme."""
import pytest

from tools.lrc import match_lines, parse_lrc

LRC = """[ar:Bajaga]
[ti:Pjesma]
[length: 03:20]
[00:12.50]Ja te volim
[00:15.00]
[00:18.2]jako jako
[01:02.00][00:21.75]Oj ti
"""


def test_parse_lrc():
    assert parse_lrc(LRC) == [(12.5, "Ja te volim"), (18.2, "jako jako"), (21.75, "Oj ti"), (62.0, "Oj ti")]


def test_parse_lrc_offset_i_vremena_rijeci():
    text = "[offset:+500]\n[00:10.00]<00:10.00>Ja <00:10.40>te\n[00:00.20]prvi\n"
    assert parse_lrc(text) == [(0.0, "prvi"), (9.5, "Ja te")]


def test_parse_lrc_nije_lrc():
    for text in ("", "Ja te volim\njako jako\n", "[Strofa]\nJa te volim\n", "[ar:Neko]\n"):
        with pytest.raises(ValueError, match="nema redova s vremenom"):
            parse_lrc(text)


def test_match_lines_drugi_zapis_i_visak():
    lrc = [(1.0, "UVOD (instrumental)"), (12.5, "Ja, te VOLIM!"), (18.2, "jako jako"), (21.0, "Oj ti"),
           (30.0, "Oj ti")]
    lines = ["Ja te volim", "jako jako", "Oj ti", "nova linija", "Oj ti"]
    assert match_lines(lrc, lines) == [(0, 12.5), (1, 18.2), (2, 21.0), (4, 30.0)]


def test_match_lines_slicna_rijec_i_vrijeme_unazad():
    lrc = [(5.0, "Ja te volim"), (9.0, "jako jakoo"), (8.0, "x"), (20.0, "Oj ti")]
    assert match_lines(sorted(lrc), ["Ja te volim", "jako jako", "Oj ti"]) == [(0, 5.0), (1, 9.0), (2, 20.0)]
    assert match_lines([(5.0, "nesto sasvim drugo")], ["Ja te volim"]) == []
