"""Priprema teksta za editor: mjesta za stihove („…“) i za akorde („-“), bez promjene niza akorada."""
from engine.chart import parse_chart
from tools.chartprep import PLACEHOLDER, placeholder_lines, prepare_for_editing, strip_placeholders


def _labels(text):
    return [c.label for c in parse_chart(text).chords]


SONG = (
    "[Intro]\n"
    "D A Hm G\n"
    "\n"
    "[Strofa 1]\n"
    "D       A\n"
    "prvi izmisljeni stih\n"
    "Hm      G\n"
    "drugi izmisljeni stih\n"
    "\n"
    "[Nastavak 1]\n"
    "D A Hm G\n"
    "\n"
    "[Kraj]\n"
    "Em F#m\n"
    "Em\n"
)


def test_section_without_lyrics_copies_layout_from_template():
    out = prepare_for_editing(SONG)
    block = out.split("[Nastavak 1]\n")[1].split("\n\n")[0].splitlines()
    assert block == ["D       A", PLACEHOLDER, "Hm      G", PLACEHOLDER]


def test_chord_row_without_lyric_gets_placeholder_when_no_template():
    out = prepare_for_editing(SONG)
    block = out.split("[Kraj]\n")[1].splitlines()
    assert block == ["Em F#m", PLACEHOLDER, "Em", PLACEHOLDER]


def test_instrumental_sections_get_no_placeholders():
    out = prepare_for_editing(SONG)
    assert out.split("[Intro]\n")[1].split("\n\n")[0] == "D A Hm G"


def test_lyric_without_chord_row_gets_hold_row_above():
    out = prepare_for_editing("[Strofa]\nD A\nstih jedan\nstih bez akorda\n")
    assert out.splitlines() == ["[Strofa]", "D A", "stih jedan", "-", "stih bez akorda"]


def test_chords_never_change():
    out = prepare_for_editing(SONG)
    assert _labels(out) == _labels(SONG)
    assert _labels(strip_placeholders(out)) == _labels(SONG)


def test_prepare_is_idempotent():
    once = prepare_for_editing(SONG)
    assert prepare_for_editing(once) == once


def test_strip_removes_only_unused_slots():
    out = prepare_for_editing(SONG)
    filled = out.replace(PLACEHOLDER, "dopisan stih", 1)
    stripped = strip_placeholders(filled)
    assert PLACEHOLDER not in stripped
    assert "dopisan stih" in stripped
    assert strip_placeholders(prepare_for_editing("[S]\nD\nstih\nbez\n")) == "[S]\nD\nstih\nbez\n"


def test_placeholder_lines_are_one_based():
    out = prepare_for_editing("[Kraj]\nEm\n")
    assert placeholder_lines(out) == [3]
