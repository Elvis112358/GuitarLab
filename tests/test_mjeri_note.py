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


def test_threshold_sweep_monotonic_share():
    from tools.mjeri_note import threshold_sweep

    ref = [{"s": float(i), "e": i + 0.4, "p": 60} for i in range(10)]
    est = [{"s": float(i), "e": i + 0.4, "p": 60, "c": 0.9} for i in range(6)]
    est += [{"s": i + 0.5, "e": i + 0.8, "p": 62, "c": 0.2} for i in range(4)]  # lažne, nesigurne
    rows = threshold_sweep(ref, est, [0.0, 0.3, 0.6, 0.95])
    shares = [s for _, _, s in rows]
    assert shares == sorted(shares) and shares[0] == 0.0
    assert rows[1][1] == 1.0 and rows[1][2] == 0.4  # granica 0,3: lažne prigušene, sigurne sve tačne
    assert rows[0][1] == 0.6
    assert rows[3] == (0.95, 0.0, 1.0)


def test_in_ok_bars():
    from tools.mjeri_note import in_ok_bars

    bars = [{"s": 0.0, "e": 2.0, "ok": True}, {"s": 2.0, "e": 4.0, "ok": False}, {"s": 4.0, "e": 6.0, "ok": True}]
    notes = [{"s": 1.0}, {"s": 3.0}, {"s": 5.5}, {"s": 7.0}]
    assert in_ok_bars(notes, bars) == [{"s": 1.0}, {"s": 5.5}]


def test_role_accuracy():
    from tools.mjeri_note import role_accuracy

    gp = {"lead": [{"s": 1.0, "e": 1.2, "p": 76}, {"s": 2.0, "e": 2.2, "p": 78}, {"s": 9.0, "e": 9.2, "p": 70}],
          "ritam": [{"s": 1.0, "e": 1.5, "p": 52}, {"s": 3.0, "e": 3.5, "p": 56}]}
    ours = [{"s": 1.02, "p": 76, "uloga": "lead"}, {"s": 2.01, "p": 78, "uloga": "ritam"},
            {"s": 0.99, "p": 52, "uloga": "ritam"}, {"s": 3.03, "p": 56, "uloga": "ritam"}]
    acc = role_accuracy(gp, ours)
    assert acc == {"lead": (1, 2), "ritam": (2, 2)}  # (tačno, upareno); GP nota bez našeg para se ne broji
