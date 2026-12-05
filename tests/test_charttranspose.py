"""Izmjena akorada u tekstu akordi.txt bez pomjeranja stihova: jedan akord ili transpozicija svih."""
import pytest

from engine.chart import parse_chart
from tools.charttranspose import rewrite_tokens, transpose_text


def test_shorter_token_keeps_columns():
    text = "[S]\nEm   C    G\nprvi stih ide ovdje\n"
    assert rewrite_tokens(text, {(2, 0): "D"}) == "[S]\nD    C    G\nprvi stih ide ovdje\n"


def test_longer_token_keeps_following_column_when_there_is_room():
    text = "[S]\nG    C\nstih\n"
    assert rewrite_tokens(text, {(2, 0): "F#m"}) == "[S]\nF#m  C\nstih\n"


def test_longer_token_pushes_neighbour_only_as_much_as_needed():
    text = "[S]\nG C D\n"
    assert rewrite_tokens(text, {(2, 0): "F#m7"}) == "[S]\nF#m7 C D\n"


def test_unknown_position_is_an_error():
    with pytest.raises(ValueError, match="red 2"):
        rewrite_tokens("[S]\nG C\n", {(2, 1): "D"})


def test_transpose_moves_chord_and_bar_lines_but_not_lyrics():
    text = "[Strofa]\nEm        C   G/B\nEm je i riječ u stihu\n| Am | D7 |\nTakt: 3/4\n"
    out = transpose_text(text, -2)
    assert out == "[Strofa]\nDm        A#  F/A\nEm je i riječ u stihu\n| Gm | C7 |\nTakt: 3/4\n"
    assert [c.label for c in parse_chart(out).chords] == ["Dm", "A#", "F/A", "Gm", "C7"]


def test_transpose_leaves_no_chord_and_holds():
    assert transpose_text("[S]\nN.C. - G\n", 2) == "[S]\nN.C. - A\n"


def test_transpose_keeps_windows_line_endings():
    assert transpose_text("[S]\r\nG  C\r\nstih\r\n", 2) == "[S]\r\nA  D\r\nstih\r\n"


def test_transpose_zero_is_identity():
    text = "[S]\nEm C\nstih\n"
    assert transpose_text(text, 0) == text

