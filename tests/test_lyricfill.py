"""Raspored zalijepljenog teksta pjesme u editor: postojeći stihovi se prepoznaju, novi idu u mjesta „…“.

Svi stihovi u testovima su izmišljeni."""
from engine.chart import parse_chart
from tools.chartprep import PLACEHOLDER, prepare_for_editing
from tools.lyricfill import fill_lyrics, place_chords

EDITOR = prepare_for_editing(
    "[Strofa 1]\n"
    "D         A\n"
    "jedan dva tri cetiri\n"
    "Hm   G\n"
    "Šta je, to je\n"
    "\n"
    "[Nastavak]\n"
    "D A Hm G\n"
)


def _labels(text):
    return [c.label for c in parse_chart(text).chords]


def test_known_lines_are_skipped_and_new_ones_fill_slots_in_order():
    pasted = "Jedan dva tri četiri\nsta je to je\n\novo je nova linija\ndruga nova\n"
    out, rep = fill_lyrics(EDITOR, pasted)
    tail = out.split("[Nastavak]\n")[1].splitlines()
    assert tail[1] == "ovo je nova linija" and tail[3] == "druga nova"
    assert rep == {"prepoznato": 2, "popunjeno": 2, "prazno": 0, "visak": [], "podijeljeno": 0}
    assert _labels(out) == _labels(EDITOR)


def test_chords_follow_the_same_syllable_as_in_template():
    out, _ = fill_lyrics(EDITOR, "ovo je nova linija\n")
    tail = out.split("[Nastavak]\n")[1].splitlines()
    assert tail[0] == "D      A"        # A iznad 4. sloga („no“ u „nova“), kao nad „tri“ u uzoru
    assert tail[1] == "ovo je nova linija"


def test_leftover_lines_are_reported_and_empty_slots_counted():
    out, rep = fill_lyrics(EDITOR, "prvi visak\n")
    assert rep["popunjeno"] == 1 and rep["prazno"] == 1
    out, rep = fill_lyrics(EDITOR, "a\nb\nc\nd\n")
    assert rep["popunjeno"] == 2 and rep["visak"] == ["c", "d"]


def test_chord_rows_and_headers_in_pasted_text_are_ignored():
    out, rep = fill_lyrics(EDITOR, "[Refren]\nD   A\nnovi stih\n")
    assert rep["popunjeno"] == 1 and rep["visak"] == []
    assert "novi stih" in out
    assert _labels(out) == _labels(EDITOR)


def test_repeated_known_line_later_in_song_fills_a_slot():
    pasted = "jedan dva tri cetiri\nšta je to je\njedan dva tri cetiri\n"
    out, rep = fill_lyrics(EDITOR, pasted)
    assert rep["prepoznato"] == 2 and rep["popunjeno"] == 1
    assert out.split("[Nastavak]\n")[1].splitlines()[1] == "jedan dva tri cetiri"


def test_no_slots_leaves_text_unchanged():
    text = "[S]\nD\nstih\n"
    out, rep = fill_lyrics(text, "stih\nnovi\n")
    assert out == text and rep["visak"] == ["novi"]


def test_place_chords_keeps_order_and_spacing():
    assert place_chords("D  A", "ma la", "kratko") == "D   A"  # A na 2. slog: suglasnik prije „o“
    assert place_chords("Em F#m", "la la", "x y z la") == "      Em F#m"  # drugi akord se ne preklapa
    assert place_chords("Hm G", "ab cd", "x") == "Hm G"
    assert place_chords("     D", "", "nesto") == "     D"   # bez uzora ostaje kako jeste


SHORT = prepare_for_editing(
    "[Strofa 1]\n"
    "D A\n"
    "jedan dva tri\n"
    "Hm G\n"
    "cetiri pet sest\n"
    "\n"
    "[Nastavak]\n"
    "D A Hm G\n"
)


def test_pasted_line_with_two_sung_lines_is_split_on_known_line():
    out, rep = fill_lyrics(SHORT, "jedan dva tri, cetiri pet sest\nsedam osam devet deset\n")
    tail = out.split("[Nastavak]\n")[1].splitlines()
    assert rep["prepoznato"] == 2 and rep["popunjeno"] == 2 and rep["podijeljeno"] == 2
    assert (tail[1], tail[3]) == ("sedam osam", "devet deset")


def test_lines_of_normal_length_are_not_split():
    _, rep = fill_lyrics(SHORT, "novi kratki stih\ndrugi kratki\n")
    assert rep["podijeljeno"] == 0 and rep["popunjeno"] == 2
