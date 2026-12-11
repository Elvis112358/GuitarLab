"""Podjela nota gitare na Lead i Ritam (engine/gitare.py, dopuna faze 11 B)."""
from engine.config import SplitParams
from engine.gitare import role_scores, smooth_roles, split_roles

P = SplitParams()
BEATS = [i * 0.5 for i in range(40)]
CHORDS = [{"c": "E", "s": 0.0, "e": 20.0}]
E_SHAPE = (40, 47, 52, 56)  # E2 H2 E3 G#3


def strum(t, shape=E_SHAPE):
    return [{"s": t + 0.005 * k, "e": t + 0.45, "p": p, "c": 1.0} for k, p in enumerate(shape)]


def single(t, p):
    return {"s": t, "e": t + 0.2, "p": p, "c": 1.0}


def roles(notes):
    return dict(zip(((n["s"], n["p"]) for n in notes), split_roles(notes, CHORDS, BEATS, [], P)))


def test_chord_strums_are_ritam():
    notes = [n for k in range(8) for n in strum(k * 0.5)]
    assert set(split_roles(notes, CHORDS, BEATS, [], P)) == {"ritam"}


def test_high_melody_over_chords_is_lead():
    notes = [n for k in range(8) for n in strum(k * 0.5)]
    melody = [single(0.25 + k * 0.5, p) for k, p in enumerate([71, 73, 74, 76, 78, 76, 74, 73])]
    r = roles(notes + melody)
    assert all(r[(m["s"], m["p"])] == "lead" for m in melody)
    assert all(r[(n["s"], n["p"])] == "ritam" for n in notes)


def test_top_note_of_chord_can_be_lead():
    notes = [n for k in range(8) for n in strum(k * 0.5)]
    top = {"s": 2.015, "e": 2.3, "p": 76, "c": 1.0}  # najviša nota hvata u 2,0 s, 20 polutonova iznad
    melody = [single(0.25 + k * 0.5, p) for k, p in enumerate([71, 73, 74, 76, 78, 76, 74, 73])]
    r = roles(notes + melody + [top])
    assert r[(top["s"], top["p"])] == "lead"
    assert all(r[(n["s"], n["p"])] == "ritam" for n in notes if abs(n["s"] - 2.0) < 0.02)


def test_phrase_does_not_jump():
    gaps = [0.25] * 8
    assert smooth_roles([2.0, 2.0, 2.0, -0.5, 2.0, 2.0, 2.0, 2.0], gaps, P) == ["lead"] * 8


def test_long_gap_allows_switch():
    gaps = [0.25, 0.25, 0.25, 2.0, 0.25, 0.25]
    assert smooth_roles([2.0, 2.0, 2.0, -2.0, -2.0, -2.0], gaps, P) == ["lead"] * 3 + ["ritam"] * 3


def test_no_lead_part_all_ritam():
    notes = [n for k in range(8) for n in strum(k * 0.5)] + [single(2.25, 79)]
    assert set(split_roles(notes, CHORDS, BEATS, [], P)) == {"ritam"}


def test_scores_signs():
    notes = strum(0.0) + [single(0.25, 76)]
    s = role_scores(notes, CHORDS, BEATS, [], P)
    assert s[-1] > 0 and all(x < s[-1] for x in s[:-1])


def test_split_empty():
    assert split_roles([], CHORDS, BEATS, [], P) == []
