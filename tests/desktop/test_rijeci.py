"""Vremena riječi iz work/<pjesma>/rijeci.json uz stihove nacrta (desktop/rijeci.py)."""
import json

from desktop.rijeci import word_times
from tools.groundtruth import TEKST
from tools.tekst_pjesme import lyrics_sha, read_lyrics

TEXT = "[Strofa]\nJa te volim\njako jako\n[Refren]\nOj ti\n"


def w(line, i):
    return {"s": 10 * line + i, "e": 10 * line + i + 0.5, "p": 0.9, "izvor": "whisper"}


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
    assert word_times(c, k, chart())[0][0][1] == {"s": 0.8, "e": 1.6, "p": 0.9, "izvor": "rucno"}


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


# --- plan 2B: izvor, usklađivanje tekst.txt, vremena stihova ---
from desktop.rijeci import set_line_start, sync_lyrics  # noqa: E402


def _words(k, text):
    return {(x["line"], x["i"]): x for x in ucitaj(k, lyrics_sha(read_lyrics(text)))["words"]}


def test_stari_fajl_bez_izvora_je_whisper(tmp_path):
    c, k = make(tmp_path)
    d = json.loads((k / "rijeci.json").read_text(encoding="utf-8"))
    for x in d["words"]:
        x.pop("izvor")
    (k / "rijeci.json").write_text(json.dumps(d), encoding="utf-8")
    assert word_times(c, k, chart())[0][0][0]["izvor"] == "whisper"


def test_sync_lyrics_pise_tekst_kad_ga_nema(tmp_path):
    c, k = make(tmp_path)
    (c / TEKST).unlink()
    assert sync_lyrics(c, k, chart()) is True
    assert read_lyrics((c / TEKST).read_text(encoding="utf-8")).lines == ["Ja te volim", "jako jako", "Oj ti"]
    assert "[Strofa]" in (c / TEKST).read_text(encoding="utf-8")
    assert sync_lyrics(c, k, chart()) is False


def test_sync_lyrics_prenosi_vremena_istih_rijeci(tmp_path):
    c, k = make(tmp_path)
    new = chart(strofa=("Ja te volim", "nova linija", "jako jako"))
    assert sync_lyrics(c, k, new) is True
    text = (c / TEKST).read_text(encoding="utf-8")
    assert read_lyrics(text).lines == ["Ja te volim", "nova linija", "jako jako", "Oj ti"]
    got = _words(k, text)
    assert got[(0, 2)]["s"] == w(0, 2)["s"] and got[(2, 1)]["s"] == w(1, 1)["s"] and got[(3, 0)]["s"] == w(2, 0)["s"]
    assert (1, 0) not in got
    assert word_times(c, k, new)[0][2] == SAME[0][1]


def test_sync_lyrics_instrumental_se_preskace(tmp_path):
    c, k = make(tmp_path)
    (c / TEKST).unlink()
    lines = [{"name": "Intro", "lines": [L(None, [(0, "Am")])]}] + chart()
    sync_lyrics(c, k, lines)
    assert "[Intro]" not in (c / TEKST).read_text(encoding="utf-8")


def test_set_line_start_kucanje(tmp_path):
    c, k = make(tmp_path)
    set_line_start(c, k, chart(), 0, 1, 9.0, "kucanje")  # „jako jako“: početak 9 s, sljedeći stih (Oj ti) u 20 s
    got = _words(k, TEXT)
    assert got[(1, 0)] == {"line": 1, "i": 0, "s": 9.0, "e": 14.5, "p": 1.0, "izvor": "kucanje"}
    assert (1, 1) not in got  # ostale riječi stiha se procjenjuju
    assert got[(0, 2)]["e"] <= 9.0 and got[(2, 0)] == {"line": 2, "i": 0, **w(2, 0)}
    assert word_times(c, k, chart())[0][1] == [{"s": 9.0, "e": 14.5, "p": 1.0, "izvor": "kucanje"}, None]


def test_set_line_start_ne_prelazi_prethodni_stih(tmp_path):
    c, k = make(tmp_path)
    with pytest.raises(ValueError, match="Početak stiha ne može preći prethodni stih"):
        set_line_start(c, k, chart(), 0, 1, 0.0, "kucanje")  # prije početka prvog stiha


def test_set_line_start_kasniji_stihovi_prije_kucnutog_gube_vremena(tmp_path):
    """Kucanje ide naprijed: stih koji po starim vremenima počinje prije kucnutog mjesta je pogrešan i čeka svoj udarac."""
    c, k = make(tmp_path)
    assert set_line_start(c, k, chart(), 0, 1, 25.0, "kucanje") == 1  # poslije početka „Oj ti“ (20 s): 1 stih obrisan
    got = _words(k, TEXT)
    assert got[(1, 0)]["s"] == 25.0 and got[(1, 0)]["e"] == 27.0  # bez sljedećeg stiha: 4 s / 2 riječi
    assert not any(line == 2 for line, _ in got)


def test_set_line_start_rijeci_prethodnog_stiha_ne_preklapaju(tmp_path):
    c, k = make(tmp_path)
    set_line_start(c, k, chart(), 0, 1, 1.2, "kucanje")  # usred „Ja te volim“ (0, 1, 2 s)
    got = _words(k, TEXT)
    assert (0, 2) not in got and got[(0, 1)]["e"] <= 1.2 and got[(0, 0)]["s"] == 0


def test_set_line_start_none_brise_stih(tmp_path):
    c, k = make(tmp_path)
    set_line_start(c, k, chart(), 1, 0, None, "kucanje")
    got = _words(k, TEXT)
    assert not any(line == 2 for line, _ in got)


def test_set_line_start_bez_rijeci_json_i_teksta(tmp_path):
    c, k = make(tmp_path)
    (k / "rijeci.json").unlink()
    (c / TEKST).unlink()
    set_line_start(c, k, chart(), 1, 0, 5.0, "lrc")
    text = (c / TEKST).read_text(encoding="utf-8")
    assert _words(k, text)[(2, 0)]["izvor"] == "lrc"


def test_set_line_start_neispravno(tmp_path):
    c, k = make(tmp_path)
    for s, izvor in ((math.nan, "kucanje"), (True, "kucanje"), (-1.0, "kucanje"), (5.0, "whisper")):
        with pytest.raises(ValueError):
            set_line_start(c, k, chart(), 1, 0, s, izvor)



def test_set_line_starts_zamijeni_sva_vremena(tmp_path):
    from desktop.rijeci import set_line_starts
    c, k = make(tmp_path)
    set_line_starts(c, k, chart(), [(0, 3.0), (2, 9.0)], "lrc")
    got = _words(k, TEXT)
    assert got == {(0, 0): {"line": 0, "i": 0, "s": 3.0, "e": 5.0, "p": 1.0, "izvor": "lrc"},
                   (2, 0): {"line": 2, "i": 0, "s": 9.0, "e": 11.0, "p": 1.0, "izvor": "lrc"}}
    with pytest.raises(ValueError, match="redom"):
        set_line_starts(c, k, chart(), [(0, 3.0), (2, 3.0)], "lrc")


def _rucno(k, line, i):
    d = json.loads((k / "rijeci.json").read_text(encoding="utf-8"))
    for x in d["words"]:
        if (x["line"], x["i"]) == (line, i):
            x["rucno"] = True
    (k / "rijeci.json").write_text(json.dumps(d), encoding="utf-8")
    return (k / "rijeci.json").read_text(encoding="utf-8")


def test_set_line_start_ne_brise_rucna_vremena_kasnijeg_stiha(tmp_path):
    c, k = make(tmp_path)
    before = _rucno(k, 2, 1)  # „ti“ u „Oj ti“ (21 s) postavljen rukom
    with pytest.raises(ValueError, match="Oj ti"):
        set_line_start(c, k, chart(), 0, 1, 25.0, "kucanje")
    assert (k / "rijeci.json").read_text(encoding="utf-8") == before


def test_set_line_start_ne_brise_rucna_vremena_prethodnog_stiha(tmp_path):
    c, k = make(tmp_path)
    before = _rucno(k, 0, 2)  # „volim“ (2 s) postavljen rukom
    with pytest.raises(ValueError, match="Ja te volim"):
        set_line_start(c, k, chart(), 0, 1, 1.2, "kucanje")
    assert (k / "rijeci.json").read_text(encoding="utf-8") == before
