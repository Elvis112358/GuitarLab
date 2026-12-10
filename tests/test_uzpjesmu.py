import pytest

from engine.chart import parse_chart
from tools.uzpjesmu import add_chord, delete_chord, line_rows, move_chord, rename_word, word_at, word_spans

# redovi: 1 [Strofa], 2 "Am      C" (Am kol. 0, C kol. 8), 3 „Ja te volim jako“ (Ja 0–2, te 3–5, volim 6–11, jako 12–16),
#         4 prazan, 5 „nema akorada ovdje“ (nema 0–4, akorada 5–12, ovdje 13–18), 6 [Solo], 7 „| Am | C |“
T = "[Strofa]\nAm      C\nJa te volim jako\n\nnema akorada ovdje\n[Solo]\n| Am | C |\n"


def _row(text: str, n: int) -> str:
    return text.split("\n")[n - 1]


def test_line_rows():
    assert line_rows(T) == [[(2, 3), (None, 5)], [(7, None)]]


def test_line_rows_uvod_bez_naslova_i_hold():
    assert line_rows("Am\nla\n-\nbez promjene\n") == [[(1, 2), (3, 4)]]


def test_word_spans_i_word_at():
    sp = word_spans("Ja te  volim")
    assert sp == [(0, 2), (3, 5), (7, 12)]
    assert (word_at(sp, 0), word_at(sp, 6), word_at(sp, 40)) == (0, 2, 2)
    assert word_at([], 3) is None


def test_move_chord():
    out = move_chord(T, 0, 0, 1, 1)
    assert _row(out, 2) == "Am C"
    assert _row(out, 3) == "Ja te volim jako"
    assert [c.label for c in parse_chart(out).chords] == [c.label for c in parse_chart(T).chords]


def test_move_chord_na_zauzetu_rijec():
    with pytest.raises(ValueError, match="Iznad te riječi već je akord"):
        move_chord(T, 0, 0, 1, 0)


def test_move_ne_stane():
    text = "C#m7    F\nab cd ef\n"
    with pytest.raises(ValueError, match="Akord ne stane iznad te riječi"):
        move_chord(text, 0, 0, 1, 1)


def test_move_greske_adrese():
    with pytest.raises(ValueError):
        move_chord(T, 0, 0, 1, 9)  # nema riječi
    with pytest.raises(ValueError):
        move_chord(T, 1, 0, 0, 0)  # red taktova
    with pytest.raises(ValueError):
        move_chord(T, 0, 0, 5, 0)  # nema akorda
    with pytest.raises(ValueError):
        move_chord(T, 3, 0, 0, 0)  # nema dijela


def test_delete_chord_i_prazan_red():
    out = delete_chord(T, 0, 0, 1)
    assert _row(out, 2) == "Am"
    out = delete_chord(out, 0, 0, 0)
    assert "Ja te volim jako" in out
    assert parse_chart(out).sections[0].lines[0].chords == []
    assert out.split("\n")[1] == "Ja te volim jako"
    assert "| Am | C |" in out


def test_delete_zadnjeg():
    with pytest.raises(ValueError, match="Pjesma mora imati bar jedan akord"):
        delete_chord("Am\nla\n", 0, 0, 0)


def test_delete_u_taktu_odbijen():
    with pytest.raises(ValueError):
        delete_chord(T, 1, 0, 0)


def test_add_chord():
    out = add_chord(T, 0, 1, 2, "G")
    lines = out.split("\n")
    i = lines.index("nema akorada ovdje")
    assert lines[i - 1] == " " * 13 + "G"
    assert _row(add_chord(T, 0, 0, 1, "Em"), 2) == "Am Em   C"


def test_add_nepoznat():
    with pytest.raises(ValueError, match="Nepoznat akord: 'H7x'"):
        add_chord(T, 0, 0, 1, "H7x")


def test_add_na_zauzetu():
    with pytest.raises(ValueError, match="Iznad te riječi već je akord"):
        add_chord(T, 0, 0, 2, "G")


def test_rename_word():
    out = rename_word(T, 0, 0, 0, "Mi")
    assert (_row(out, 2), _row(out, 3)) == ("Am      C", "Mi te volim jako")
    out = rename_word(T, 0, 0, 0, "Jaaa")
    assert (_row(out, 2), _row(out, 3)) == ("Am        C", "Jaaa te volim jako")
    out = rename_word(T, 0, 0, 3, "jakoo")
    assert (_row(out, 2), _row(out, 3)) == ("Am      C", "Ja te volim jakoo")


def test_rename_skracivanje_cuva_rijec_akorda():
    out = rename_word(T, 0, 0, 0, "J")
    assert (_row(out, 2), _row(out, 3)) == ("Am     C", "J te volim jako")


def test_rename_neispravno():
    for bad in ("", "  ", "dvije riječi"):
        with pytest.raises(ValueError, match="Riječ ne može biti prazna ni imati razmak"):
            rename_word(T, 0, 0, 0, bad)


def test_red_s_drugim_oznakama():
    text = "Am - - C\nla la la la\n"
    with pytest.raises(ValueError, match="Red akorada ima i druge oznake"):
        move_chord(text, 0, 0, 1, 2)
    with pytest.raises(ValueError, match="Red akorada ima i druge oznake"):
        add_chord(text, 0, 0, 1, "G")
    out = delete_chord(text, 0, 0, 1)
    assert _row(out, 1) == "Am - -"


def test_crlf_i_bom():
    out = move_chord("﻿Am    C\r\nla la\r\n", 0, 0, 1, 1)
    assert out == "﻿Am C\r\nla la\r\n"


def test_move_ne_prelazi_drugi_akord():
    text = "Am    C\nJa te volim jako\n"  # Am iznad „Ja“, C iznad „volim“ (kol. 6)
    with pytest.raises(ValueError, match="Akord ne može preći drugi akord"):
        move_chord(text, 0, 0, 0, 3)  # Am preko C na „jako“
    assert move_chord(text, 0, 0, 0, 1).split("\n")[0] == "   Am C"


def test_rename_skracena_rijec_akord_u_sredini_ostaje_u_rijeci():
    assert rename_word("  Am\nabcdefgh ide\n", 0, 0, 0, "abc") == "  Am\nabc ide\n"


def test_rename_skracena_rijec_ne_lijepi_akorde():
    with pytest.raises(ValueError):
        rename_word("Am   C\nabcdefgh ide\n", 0, 0, 0, "ab")


@pytest.mark.parametrize("text,word,new", [("G\nOj\n", 0, "E"), ("G\nA ti\n", 1, "Ti")])
def test_rename_stih_ne_postaje_red_akorada(text, word, new):
    with pytest.raises(ValueError):
        rename_word(text, 0, 0, word, new)


def test_delete_zadnjeg_akorda_u_redu_ne_spaja_redove():
    text = "Bm   F#\nG\nja te volim\n"
    out = delete_chord(text, 0, 1, 0)
    assert line_rows(out) == line_rows(text)
    assert [lab for s in parse_chart(out).sections for ln in s.lines for _, lab in ln.chords] == ["Bm", "F#"]
    assert parse_chart(out).sections[0].lines[1].lyric == "ja te volim"
