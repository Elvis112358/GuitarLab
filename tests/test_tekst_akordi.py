"""Faza 11: tekst bez akorada -> akordi modela iznad riječi."""
import json

import pytest

from engine.chart import parse_chart
from engine.config import AnalysisConfig
from tests.synth import PROGRESSION
from tests.test_groundtruth import SONG, make_song
from tools.groundtruth import MODEL_WARNING, TEKST, build_candidate_any, lyrics_only
from tools.tekst_akordi import clean_chords, has_chord_rows, place_chords, reliable_words
from tools.tekst_pjesme import lyrics_sha, read_lyrics

BEATS = [i * 0.5 for i in range(80)]  # 120 BPM, 40 s


def test_read_lyrics_sections_and_blank_lines():
    ly = read_lyrics("﻿[Strofa]\nPrvi  red\n\n drugi red \n[Refren]\ntreći\n")
    assert ly.lines == ["Prvi red", "drugi red", "treći"]
    assert ly.sections == {0: "Strofa", 2: "Refren"}
    assert lyrics_sha(ly) == lyrics_sha(read_lyrics("Prvi red\ndrugi red\n\ntreći"))  # nazivi ne mijenjaju otisak
    assert lyrics_sha(ly) != lyrics_sha(read_lyrics("Prvi red\ndrugi red\ntreći!"))


def test_has_chord_rows():
    assert not has_chord_rows("[Strofa]\nsamo tekst\njoš teksta\n")
    assert has_chord_rows("Bm   F#\nsamo tekst\n")
    assert has_chord_rows("| Bm | F# |\n")


def test_clean_chords_merges_flicker_and_repeats():
    cs = [{"c": "A", "s": 0.0, "e": 2.0}, {"c": "D", "s": 2.0, "e": 2.2}, {"c": "A", "s": 2.2, "e": 4.0},
          {"c": "N", "s": 4.0, "e": 5.0}, {"c": "G", "s": 5.0, "e": 7.0}]
    out = clean_chords(cs, 0.5)
    assert [c["c"] for c in out] == ["A", "G"]
    assert out[0]["s"] == 0.0 and out[0]["e"] == 4.0


def _words(lines_times):
    """[(stih, [(s, e), ...])] -> riječi kao u rijeci.json."""
    return [{"line": li, "i": wi, "s": s, "e": e, "p": 0.9}
            for li, ts in lines_times for wi, (s, e) in enumerate(ts)]


def test_place_chords_above_sung_word_and_instrumental():
    ly = read_lyrics("jedan dva tri\nčetiri pet šest\n")
    words = _words([(0, [(8.0, 8.8), (9.0, 9.8), (10.0, 11.5)]),
                    (1, [(12.0, 12.8), (13.0, 13.8), (14.0, 15.5)])])
    chords = [{"c": "A", "s": 0.0, "e": 4.0}, {"c": "D", "s": 4.0, "e": 9.2},
              {"c": "E", "s": 9.2, "e": 13.1}, {"c": "A", "s": 13.1, "e": 20.0}]
    r = place_chords(ly, words, chords, BEATS, 20.0)
    chart = parse_chart(r.text)
    names = [s.name for s in chart.sections]
    assert names[0] == "Intro" and names[1] == "Dio 1" and names[-1] == "Outro"
    assert "| A | D |" in r.text  # 8 s instrumentala, takt po četiri udarca
    # D počinje prije prvog stiha (unutar jednog udarca prije riječi) -> iznad prve riječi; E u riječi „dva“
    assert [(wi, lab) for wi, lab, _ in r.above[0]] == [(0, "D"), (1, "E")]
    assert [(wi, lab) for wi, lab, _ in r.above[1]] == [(1, "A")]  # 13.1 s je u riječi „pet“
    row, lyric = r.text.split("[Dio 1]\n")[1].splitlines()[:2]
    assert lyric == "jedan dva tri" and row.index("E") == lyric.index("dva")
    assert r.unsure == []


def test_unsure_line_goes_without_chords_before_next_sure_line():
    ly = read_lyrics("prvi stih ovdje\nizgubljen stih\ntreći stih tu\n")
    words = _words([(0, [(1.0, 1.5), (1.6, 2.0), (2.1, 2.5)]),
                    (1, [(3.0, 3.0), (3.0, 3.0)]),  # bez trajanja: Whisper ga nije našao
                    (2, [(4.0, 4.5), (4.6, 5.0), (5.1, 5.5)])])
    for w in words:
        if w["line"] == 1:
            w["p"] = 0.0
    chords = [{"c": "Bm", "s": 0.0, "e": 3.5}, {"c": "G", "s": 3.5, "e": 6.0}]
    r = place_chords(ly, words, chords, BEATS[:13], 6.0)
    assert r.unsure == [1]
    lines = r.text.splitlines()
    k = lines.index("izgubljen stih")
    assert lines[k - 1] == "prvi stih ovdje"  # bez reda akorada iznad
    assert lines.index("treći stih tu") > k
    parse_chart(r.text)


def test_reliable_words_needs_half_the_line_and_caps_long_words():
    ly = read_lyrics("a b c d\n")
    assert reliable_words(_words([(0, [(0, 1)])]), ly) == {}
    ws = reliable_words(_words([(0, [(0, 1), (1, 9)])]), ly)
    assert ws[0][1]["e"] == 4.0  # riječ duža od 3 s se skraćuje


def test_section_names_from_text_are_kept():
    ly = read_lyrics("[Refren]\njedan dva\n")
    r = place_chords(ly, _words([(0, [(0.5, 1.0), (1.1, 1.6)])]), [{"c": "A", "s": 0.0, "e": 2.0}], BEATS[:5], 2.0)
    assert "[Refren]" in r.text and "Dio" not in r.text


LYRICS = "[Strofa 1]\nprvi red teksta\n\n[Strofa 2]\ndrugi red teksta\n"


def _lyrics_song(root, words):
    p, truth = make_song(root, chart=LYRICS)
    ly = read_lyrics(LYRICS)
    rij = {"tekst_sha": lyrics_sha(ly), "model": "medium", "words": words}
    (p.work / SONG / "rijeci.json").write_text(json.dumps(rij), encoding="utf-8")
    return p, truth


def test_candidate_from_lyrics_only(tmp_path):
    # sintetička pjesma: akord svake 2 s (Bm F# E D …); stih 1 se pjeva 0–7 s, stih 2 8–15 s
    words = _words([(0, [(0.1, 1.9), (2.1, 3.9), (4.1, 7.0)]), (1, [(8.1, 9.9), (10.1, 11.9), (12.1, 15.0)])])
    p, truth = _lyrics_song(tmp_path, words)
    assert lyrics_only(SONG, p)
    cand = build_candidate_any(SONG, p, AnalysisConfig())
    assert cand["source"] == "model" and cand["warnings"][0] == MODEL_WARNING
    folder = p.training / SONG
    assert (folder / TEKST).read_text(encoding="utf-8") == LYRICS
    assert list((folder / ".arhiva").glob("akordi-*.txt"))
    chart = parse_chart((folder / "akordi.txt").read_text(encoding="utf-8"))
    assert [s.name for s in chart.sections] == ["Strofa 1", "Strofa 2"]
    heard = [c["c"] for c in cand["chords"] if c["c"] not in ("X", "N")]
    assert heard[:4] == [name for name, _, _ in PROGRESSION]
    assert not lyrics_only(SONG, p)  # sljedeća priprema ide starim putem


def test_candidate_from_lyrics_needs_matching_word_times(tmp_path):
    p, _ = _lyrics_song(tmp_path, [])
    (p.training / SONG / "akordi.txt").write_text(LYRICS + "treći red\n", encoding="utf-8")
    with pytest.raises(ValueError, match="drugi tekst"):
        build_candidate_any(SONG, p, AnalysisConfig())
    (p.work / SONG / "rijeci.json").unlink()
    with pytest.raises(FileNotFoundError, match="rijeci.json"):
        build_candidate_any(SONG, p, AnalysisConfig())
    assert not (p.training / SONG / TEKST).exists()


def test_spread_words_iz_pocetaka_stihova():
    from tools.tekst_akordi import spread_words
    from tools.tekst_pjesme import read_lyrics
    lyr = read_lyrics("jedan dva tri\nčetiri\n")
    ws = spread_words(lyr, [(0, 10.0), (1, 30.0)])
    assert [(w["line"], w["i"], w["s"], w["e"]) for w in ws] == [(0, 0, 10.0, 10.5), (0, 1, 10.5, 11.0),
                                                               (0, 2, 11.0, 11.5), (1, 0, 30.0, 31.0)]
