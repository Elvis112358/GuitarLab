"""Vremena riječi iz work/<pjesma>/rijeci.json uz stihove nacrta (desktop/rijeci.py)."""
import json

from desktop.rijeci import word_times
from tools.groundtruth import TEKST
from tools.tekst_pjesme import lyrics_sha, read_lyrics

TEXT = "[Strofa]\nJa te volim\njako jako\n[Refren]\nOj ti\n"


def w(line, i):
    return {"s": 10 * line + i, "e": 10 * line + i + 0.5, "p": 0.9}


def make(tmp_path, text=TEXT, sha=None):
    chart, work = tmp_path / "pjesma", tmp_path / "work"
    chart.mkdir(parents=True)
    work.mkdir(parents=True)
    (chart / TEKST).write_text(text, encoding="utf-8")
    lyr = read_lyrics(text)
    words = [{"line": li, "i": i, **w(li, i)} for li, l in enumerate(lyr.lines) for i in range(len(l.split()))]
    (work / "rijeci.json").write_text(json.dumps({"tekst_sha": sha or lyrics_sha(lyr), "words": words}), encoding="utf-8")
    return chart, work


def L(lyric, chords=()):
    return {"chords": [list(c) for c in chords], "lyric": lyric}


def chart(strofa=("Ja te volim", "jako jako"), refren=("Oj ti",)):
    return [{"name": "Strofa", "lines": [L(x) if not isinstance(x, dict) else x for x in strofa]},
            {"name": "Refren", "lines": [L(x) for x in refren]}]


SAME = [[[w(0, 0), w(0, 1), w(0, 2)], [w(1, 0), w(1, 1)]], [[w(2, 0), w(2, 1)]]]


def test_isti_tekst(tmp_path):
    c, k = make(tmp_path)
    assert word_times(c, k, chart()) == SAME


def test_interpunkcija_i_velika_slova(tmp_path):
    c, k = make(tmp_path)
    assert word_times(c, k, chart(strofa=("Ja, te VOLIM!", "jako jako")))[0][0] == [w(0, 0), w(0, 1), w(0, 2)]


def test_ispravljena_rijec(tmp_path):
    c, k = make(tmp_path)
    out = word_times(c, k, chart(strofa=("Ja te volimo", "jako jako")))
    assert out[0][0] == [w(0, 0), w(0, 1), None]
    assert out[0][1] == SAME[0][1] and out[1] == SAME[1]


def test_dodan_stih(tmp_path):
    c, k = make(tmp_path)
    out = word_times(c, k, chart(strofa=("Ja te volim", "nova linija", "jako jako")))
    assert out[0] == [SAME[0][0], [None, None], SAME[0][1]]
    assert out[1] == SAME[1]


def test_obrisan_stih(tmp_path):
    c, k = make(tmp_path)
    out = word_times(c, k, chart(strofa=("Ja te volim",)))
    assert out == [[SAME[0][0]], SAME[1]]


def test_instrumentalni_redovi(tmp_path):
    c, k = make(tmp_path)
    bars = L(None, [(0, "D"), (2, "A")])
    out = word_times(c, k, chart(strofa=(bars, "Ja te volim", L(""), "jako jako")))
    assert out == [[None, SAME[0][0], [], SAME[0][1]], SAME[1]]


def test_bez_podataka(tmp_path):
    c, k = make(tmp_path)
    assert word_times(c, k, None) is None
    (k / "rijeci.json").write_text("{nije json", encoding="utf-8")
    assert word_times(c, k, chart()) is None
    assert not (k / "rijeci.json").exists()  # oštećen fajl je premješten u arhivu (tools/rijeci.py)
    assert word_times(c, k, chart()) is None
    c2, k2 = make(tmp_path / "b")
    (c2 / TEKST).unlink()
    assert word_times(c2, k2, chart()) is None


def test_drugi_tekst_sha(tmp_path):
    c, k = make(tmp_path, sha="0123456789abcdef")
    assert word_times(c, k, chart()) is None


def test_losa_rijec_ne_rusi_ostale(tmp_path):
    c, k = make(tmp_path)
    data = json.loads((k / "rijeci.json").read_text(encoding="utf-8"))
    data["words"][1]["s"] = "x"  # riječ (0, 1)
    (k / "rijeci.json").write_text(json.dumps(data), encoding="utf-8")
    out = word_times(c, k, chart())
    assert out[0][0] == [w(0, 0), None, w(0, 2)]
    assert out[0][1] == SAME[0][1] and out[1] == SAME[1]


def test_osteceni_fajl_vraca_arhivu(tmp_path):
    from tools.rijeci import spremi
    c, k = make(tmp_path)
    good = json.loads((k / "rijeci.json").read_text(encoding="utf-8"))
    spremi(k, good)
    spremi(k, {**good, "words": good["words"][:1]})  # puna verzija ide u arhivu
    (k / "rijeci.json").write_text("{pola", encoding="utf-8")
    assert word_times(c, k, chart()) == SAME


def test_arhiva_se_ne_moze_pisati(tmp_path, monkeypatch):
    from tools import rijeci as r
    c, k = make(tmp_path)
    (k / "rijeci.json").write_text("{pola", encoding="utf-8")

    def boom(*a, **kw):
        raise OSError("zaključano")

    monkeypatch.setattr(r, "_replace", boom)
    assert word_times(c, k, chart()) is None


# --- Pogled „Uz pjesmu“ (plan 2A, Task 3): ručna vremena i ispravljen tekst riječi ---
import math

import pytest

from desktop.rijeci import rename_in_lyrics, set_word_time, word_key
from tools.rijeci import ucitaj


def test_word_key(tmp_path):
    c, _ = make(tmp_path)
    assert word_key(c, chart(), 0, 0, 1) == (0, 1)
    assert word_key(c, chart(), 1, 0, 1) == (2, 1)
    assert word_key(c, chart(strofa=("Ja ti volim", "jako jako")), 0, 0, 1) is None
    assert word_key(c, chart(), 0, 0, 9) is None


def test_set_word_time_rucno(tmp_path):
    c, k = make(tmp_path)
    set_word_time(c, k, chart(), 0, 0, 1, 0.8, 1.6)
    lyr = read_lyrics(TEXT)
    entry = next(x for x in ucitaj(k, lyrics_sha(lyr))["words"] if (x["line"], x["i"]) == (0, 1))
    assert entry == {"line": 0, "i": 1, "s": 0.8, "e": 1.6, "p": 0.9, "rucno": True}
    assert word_times(c, k, chart())[0][0][1] == {"s": 0.8, "e": 1.6, "p": 0.9}


def test_set_word_time_preko_susjeda(tmp_path):
    c, k = make(tmp_path)
    with pytest.raises(ValueError, match="Riječ ne može preći susjednu riječ"):
        set_word_time(c, k, chart(), 0, 0, 2, 0.9, 2.5)  # počinje prije početka „te“ (1.0)
    with pytest.raises(ValueError, match="Riječ ne može preći susjednu riječ"):
        set_word_time(c, k, chart(), 0, 0, 0, 0.0, 1.6)  # završava poslije kraja „te“ (1.5)


def test_set_word_time_neispravno(tmp_path):
    c, k = make(tmp_path)
    for s, e in ((1.2, 1.2), (math.nan, 1.4), (True, 1.4), (-0.1, 0.4)):
        with pytest.raises(ValueError):
            set_word_time(c, k, chart(), 0, 0, 1, s, e)


def test_set_word_time_bez_rijeci_json(tmp_path):
    c, k = make(tmp_path)
    (k / "rijeci.json").unlink()
    with pytest.raises(ValueError, match="Pjesma nema vremena riječi"):
        set_word_time(c, k, chart(), 0, 0, 1, 0.8, 1.4)


def test_set_word_time_rijec_bez_para(tmp_path):
    c, k = make(tmp_path)
    with pytest.raises(ValueError, match="Ova riječ se razlikuje od teksta poravnanja"):
        set_word_time(c, k, chart(strofa=("Ja ti volim", "jako jako")), 0, 0, 1, 0.8, 1.4)


def test_rename_in_lyrics_cuva_vremena(tmp_path):
    c, k = make(tmp_path)
    rename_in_lyrics(c, k, chart(), 0, 0, 1, "ti")
    assert (c / TEKST).read_text(encoding="utf-8") == "[Strofa]\nJa ti volim\njako jako\n[Refren]\nOj ti\n"
    assert word_times(c, k, chart(strofa=("Ja ti volim", "jako jako"))) == SAME


def test_rename_in_lyrics_bez_teksta_ne_radi_nista(tmp_path):
    c, k = make(tmp_path)
    (c / TEKST).unlink()
    rename_in_lyrics(c, k, chart(), 0, 0, 1, "ti")
    assert not (c / TEKST).exists()
