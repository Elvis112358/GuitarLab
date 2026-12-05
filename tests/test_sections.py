"""Instrumentalni dijelovi (solo) i granice dijelova u akordi.txt. Svi stihovi su izmišljeni."""
import pytest

from engine.chart import parse_chart
from tools.chartprep import PLACEHOLDER
from tools.sections import move_boundary, set_solo

SONG = (
    "[Intro]\n"
    "D A\n"
    "\n"
    "[Strofa 1]\n"
    "D       A\n"
    "prvi stih ovdje\n"
    "Hm      G\n"
    "drugi stih ovdje\n"
    "\n"
    "[Nastavak 1]\n"
    "D       A\n"
    "treci stih ovdje\n"
    "Hm      G\n"
    "cetvrti stih ovdje\n"
    "\n"
    "[Nastavak 2]\n"
    "D       A\n"
    f"{PLACEHOLDER}\n"
    "Hm      G\n"
    f"{PLACEHOLDER}\n"
)


def _labels(text):
    return [c.label for c in parse_chart(text).chords]


def _block(text, header):
    return text.split(header + "\n")[1].split("\n\n")[0].splitlines()


def test_mark_solo_renames_and_pushes_lyrics_forward():
    out, rep = set_solo(SONG, 2, True)
    assert _block(out, "[Solo · Nastavak 1]") == ["D       A", "Hm      G"]
    assert _block(out, "[Nastavak 2]")[1::2] == ["treci stih ovdje", "cetvrti stih ovdje"]
    assert rep == {"naziv": "Solo · Nastavak 1", "prazno": 0, "visak": []}
    assert _labels(out) == _labels(SONG)


def test_unmark_solo_pulls_lyrics_back():
    out, _ = set_solo(SONG, 2, True)
    back, rep = set_solo(out, 2, False)
    assert _block(back, "[Nastavak 1]")[1::2] == ["treci stih ovdje", "cetvrti stih ovdje"]
    assert _block(back, "[Nastavak 2]")[1::2] == [PLACEHOLDER, PLACEHOLDER]
    assert rep["naziv"] == "Nastavak 1" and rep["prazno"] == 2
    assert _labels(back) == _labels(SONG)


def test_lyrics_without_room_are_reported():
    short = SONG.split("\n[Nastavak 2]")[0] + "\n"
    out, rep = set_solo(short, 2, True)
    assert rep["visak"] == ["treci stih ovdje", "cetvrti stih ovdje"]
    assert "treci" not in out


def test_move_boundary_by_whole_row():
    out, _ = move_boundary(SONG, 3, 8)          # Nastavak 2 počinje od „Hm“ u Nastavku 1
    assert _block(out, "[Nastavak 1]") == ["D       A", "treci stih ovdje"]
    assert _block(out, "[Nastavak 2]")[:2] == ["Hm      G", "cetvrti stih ovdje"]
    chart = parse_chart(out)
    assert [c.section for c in chart.chords][6:10] == [2, 2, 3, 3]
    assert _labels(out) == _labels(SONG)


def test_move_boundary_later_takes_rows_from_next_section():
    out, _ = move_boundary(SONG, 3, 12)         # Nastavak 1 dobija i prvi red Nastavka 2
    assert [c.section for c in parse_chart(out).chords][10:14] == [2, 2, 3, 3]
    assert _labels(out) == _labels(SONG)


def test_move_boundary_splits_a_row_into_solo():
    text = "[A]\nD   A   Hm  G\nprvi dio teksta ovdje\n\n[Solo]\nEm F#m\n"
    out, rep = move_boundary(text, 1, 2)        # solo počinje od Hm
    assert _block(out, "[A]") == ["D   A", "prvi dio"]
    assert _block(out, "[Solo]") == ["Hm  G", "Em F#m"]
    assert rep["visak"] == ["teksta ovdje"]
    assert _labels(out) == _labels(text)


@pytest.mark.parametrize("k", [6, 14, 2])
def test_move_boundary_keeps_a_chord_in_each_section(k):
    with pytest.raises(ValueError):
        move_boundary(SONG, 3, k)
