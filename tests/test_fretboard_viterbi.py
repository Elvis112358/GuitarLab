"""Raspored na vratu Viterbijem preko položaja ruke (faza 11 B)."""
import random

from engine.config import FretParams
from engine.fretboard import assign_positions, fold_bass, hand_position

P = FretParams()


def _n(s, p, c=None, e=None):
    n = {"s": s, "e": s + 0.2 if e is None else e, "p": p}
    if c is not None:
        n["c"] = c
    return n


def _pressed(pos):
    return [x["fret"] for x in pos if x and x["fret"] > 0]


def test_hand_position():
    assert hand_position([0, 0], 5) == 5
    assert hand_position([7, 0, 9], 2) == 7


def test_simultaneous_notes_on_different_strings():
    notes = [_n(0.0, p) for p in (40, 47, 52, 56, 59, 64)]
    pos = assign_positions(notes, P.melody_pref, P)
    assert all(pos)
    assert len({x["str"] for x in pos}) == 6
    assert [x["gp"] for x in pos] == [40, 47, 52, 56, 59, 64]


def test_span_respected():
    rnd = random.Random(1)
    notes = []
    for i in range(60):
        a = rnd.randint(45, 72)
        notes += [_n(i * 0.5, a), _n(i * 0.5 + 0.01, a + rnd.choice((3, 4, 5, 7)))]
    pos = assign_positions(notes, P.melody_pref, P)
    for i in range(0, len(pos), 2):
        fr = _pressed(pos[i:i + 2])
        if len(fr) == 2 and min(fr) < P.span_high_from:
            assert max(fr) - min(fr) + 1 <= P.span


def test_span_high_above_12():
    # A4 (69) i C#5 (73) ne mogu zajedno na jednoj žici; na susjednim žicama iznad 12. praga traže raspon 5
    p = FretParams(span=3, span_high=5)
    hi = assign_positions([_n(0, 64 + 14), _n(0.005, 59 + 12 + 6)], 14, p, max_fret=22, fold=False)
    assert all(hi)
    fr = _pressed(hi)
    assert min(fr) >= 12 and max(fr) - min(fr) + 1 <= 5
    lo = assign_positions([_n(0, 59 + 1), _n(0.005, 55 + 5)], 1, FretParams(span=3, span_high=5, max_fret=5))
    fr = _pressed([x for x in lo if x])
    assert len(fr) < 2 or max(fr) - min(fr) + 1 <= 3


def test_scale_stays_in_position():
    scale = [45, 48, 50, 52, 55, 57, 60, 62, 64, 67, 69, 72]
    seq = scale + scale[::-1]
    pos = assign_positions([_n(i * 0.25, p) for i, p in enumerate(seq)], 5, P)
    hands = [x["fret"] for x in pos if x["fret"] > 0]
    assert all(4 <= f <= 9 for f in hands)
    jumps = [abs(a - b) for a, b in zip(hands, hands[1:])]
    assert max(jumps) <= 4


def test_open_string_avoided_high():
    seq = [69, 71, 72, 64, 69, 71]
    pos = assign_positions([_n(i * 0.25, p) for i, p in enumerate(seq)], 9, P)
    assert pos[3]["fret"] != 0


def test_impossible_event_drops_weakest():
    notes = [_n(0.0, p, c) for p, c in zip((40, 45, 50, 55, 59, 64, 69), (0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.1))]
    pos = assign_positions(notes, 7, P)
    assert pos[6] is None
    assert all(pos[:6])
    assert len({x["str"] for x in pos[:6]}) == 6


def test_no_fold_drops_out_of_range():
    pos = assign_positions([_n(0, 90), _n(1, 86)], P.lead_pref, P, max_fret=P.lead_max_fret, fold=False)
    assert pos[0] is None
    assert pos[1] == {"str": 5, "fret": 22, "gp": 86}


def test_fold_moves_octave_like_before():
    [pos] = assign_positions([_n(0, 100)], 7, P)
    assert pos is not None and 0 <= pos["fret"] <= P.max_fret and pos["gp"] % 12 == 100 % 12


def test_other_tuning():
    [pos] = assign_positions([_n(0, 38)], 0, P, tuning=[38, 43, 50, 55, 59, 62])
    assert pos == {"str": 0, "fret": 0, "gp": 38}


def test_bass_single_notes_get_positions():
    notes = [_n(i * 0.5, p) for i, p in enumerate((28, 33, 35, 40, 43, 31, 26))]
    fold_bass(notes, P.bass_min_midi)
    pos = assign_positions(notes, P.bass_pref, P)
    assert all(pos)


def test_missing_c_counts_as_sure():
    notes = [_n(0.0, p) for p in (40, 45, 50, 55, 59, 64)] + [_n(0.0, 69, c=0.99)]
    pos = assign_positions(notes, 7, P)
    assert sum(1 for x in pos if x is None) == 1
    assert pos[6] is None  # 0.99 je slabija od note bez c (1.0)


def test_unsorted_input_keeps_order():
    notes = [_n(2.0, 64), _n(0.0, 40), _n(1.0, 52)]
    pos = assign_positions(notes, 7, P)
    assert [x["gp"] for x in pos] == [64, 40, 52]
