"""Mjere: raspored na vratu prema GP-u i note prema GP-u (faza 11 B)."""
import pytest

from tools.gp_citaj import GpNote
from tools.mjeri_note import fret_metrics, note_metrics


def _gp(seq):
    return [GpNote(i * 0.5, i * 0.5 + 0.4, 40 + [0, 5, 10, 15, 19, 24][s] + f, s, f) for i, (s, f) in enumerate(seq)]


def _ours(seq):
    return [{"str": s, "fret": f, "gp": 0} for s, f in seq]


def test_fret_metrics_identical():
    seq = [(0, 5), (0, 7), (1, 5), (1, 7), (2, 5)]
    m = fret_metrics(_gp(seq), _ours(seq))
    assert m["ista_pozicija"] == 1.0
    assert m["isti_polozaj"] == 1.0
    assert m["skok_max"] == 0
    assert m["bez_pozicije"] == 0


def test_fret_metrics_counts_jumps_and_missing():
    gp = _gp([(0, 5), (0, 7), (1, 5)])
    m = fret_metrics(gp, [{"str": 0, "fret": 5}, {"str": 0, "fret": 7}, None])
    assert m["ista_pozicija"] == pytest.approx(2 / 3)
    assert m["bez_pozicije"] == 1
    m2 = fret_metrics(gp, _ours([(0, 5), (0, 12), (0, 5)]))
    assert m2["skok_max"] == 3  # ruka (5–8) ide najmanje koliko mora; od 12. praga raspon je 5, pa kažiprst na 8
    assert m2["isti_polozaj"] == pytest.approx(2 / 3)


def test_fret_metrics_counts_span():
    gp = [GpNote(0, 0.4, 45, 0, 5), GpNote(0, 0.4, 55, 1, 10)]
    m = fret_metrics(gp, [{"str": 0, "fret": 5}, {"str": 1, "fret": 10}])
    assert m["preko_raspona"] == 1


def _n(s, p):
    return {"s": s, "e": s + 0.3, "p": p}


def test_note_metrics_onset_tolerance():
    ref = [_n(1.0, 60), _n(2.0, 62)]
    assert note_metrics(ref, [_n(1.04, 60), _n(2.06, 62)])["f1"] == pytest.approx(0.5)
    assert note_metrics(ref, ref)["f1"] == pytest.approx(1.0)


def test_note_metrics_octave():
    ref = [_n(1.0, 60)]
    est = [_n(1.0, 72)]
    assert note_metrics(ref, est)["f1"] == 0.0
    assert note_metrics(ref, est, octave=True)["f1"] == pytest.approx(1.0)


def test_note_metrics_empty():
    m = note_metrics([], [_n(1.0, 60)])
    assert (m["f1"], m["n_ref"], m["n_est"]) == (0.0, 0, 1)
