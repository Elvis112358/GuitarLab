"""Note gitare (faza 11 B): čišćenje izlaza basic-pitcha i sigurnost nota."""
import json

import numpy as np
import pytest

from engine.config import GuitarNoteParams
from engine.lead import clean_notes, note_confidence, read_guitar_notes
from engine.notes import PitchTrack

P = GuitarNoteParams()


def n(s, e, p, a):
    return {"s": s, "e": e, "p": p, "a": a}


def test_merge_fragments():
    out = clean_notes([n(0.22, 0.5, 64, 0.5), n(0.0, 0.2, 64, 0.8)], P)
    assert [(x["s"], x["e"], x["p"]) for x in out] == [(0.0, 0.5, 64)]


def test_reattack_without_gap_stays_two_notes():
    # basic-pitch završi notu tačno na novom udarcu istog tona (razmak 0): to su dva udarca, ne fragmenti
    out = clean_notes([n(0.0, 0.2, 64, 0.8), n(0.2, 0.5, 64, 0.8)], P)
    assert [(x["s"], x["e"]) for x in out] == [(0.0, 0.2), (0.2, 0.5)]


def test_merge_keeps_max_amplitude_and_distinct_pitches():
    out = clean_notes([n(0.0, 0.2, 64, 0.4), n(0.21, 0.5, 64, 0.8), n(0.25, 0.5, 67, 0.8)], P)
    assert [(x["s"], x["p"]) for x in out] == [(0.0, 64), (0.25, 67)]
    assert out[0]["c"] == out[1]["c"] == 1.0  # oba imaju amplitudu 0,8


def test_drop_weak_and_out_of_range():
    raw = [n(0, 1, 64, 0.05), n(0, 1, 30, 0.9), n(0, 1, 90, 0.9), n(0, 1, 60, 0.9)]
    assert [x["p"] for x in clean_notes(raw, P)] == [60]


def test_max_poly_keeps_strongest():
    raw = [n(0.0, 1.0, 50 + i, 0.2 + i * 0.1) for i in range(8)]
    out = clean_notes(raw, P)
    assert sorted(x["p"] for x in out) == [52, 53, 54, 55, 56, 57]


def test_max_poly_only_counts_overlapping_notes():
    raw = [n(float(i), i + 0.5, 50 + i, 0.5) for i in range(8)]  # jedna za drugom
    assert len(clean_notes(raw, P)) == 8


def test_confidence_scaled_to_percentile():
    raw = [n(float(i), i + 0.5, 60, 0.8) for i in range(0, 20, 2)] + [n(1.0, 1.5, 62, 0.4)]
    out = clean_notes(raw, P)
    assert max(x["c"] for x in out) == 1.0
    assert [x["c"] for x in out if x["p"] == 62] == [0.5]
    assert [x["s"] for x in out] == sorted(x["s"] for x in out)
    assert set(out[0]) == {"s", "e", "p", "c"}


def test_read_missing_file_is_none(tmp_path):
    assert read_guitar_notes(tmp_path / "note_gitare.json") is None


def test_read_file(tmp_path):
    f = tmp_path / "note_gitare.json"
    f.write_text(json.dumps({"alat": "basic-pitch", "trake": {"guitar": [[0.1, 0.4, 64, 0.5]],
                                                                "guitar_a": [[0.2, 0.3, 60, 0.7]]}}), encoding="utf-8")
    assert read_guitar_notes(f) == {"guitar": [{"s": 0.1, "e": 0.4, "p": 64, "a": 0.5}],
                                    "guitar_a": [{"s": 0.2, "e": 0.3, "p": 60, "a": 0.7}]}


def test_read_old_format_as_guitar_track(tmp_path):
    f = tmp_path / "note_gitare.json"
    f.write_text(json.dumps({"alat": "basic-pitch", "notes": [[0.1, 0.4, 64, 0.5]]}), encoding="utf-8")
    assert read_guitar_notes(f) == {"guitar": [{"s": 0.1, "e": 0.4, "p": 64, "a": 0.5}]}


def test_note_confidence_median_prob():
    tr = PitchTrack(times=np.arange(10) * 0.1, midi=np.full(10, 60.0), voiced=np.ones(10, bool),
                    prob=np.array([0.1, 0.2, 0.9, 0.8, 0.7, 0.3, 0.3, 0.3, 0.3, 0.3]))
    notes = [{"s": 0.2, "e": 0.5, "p": 60}, {"s": 5.0, "e": 6.0, "p": 60}]
    note_confidence(notes, tr)
    assert notes[0]["c"] == pytest.approx(0.8)
    assert notes[1]["c"] == 0.0  # nijedan okvir


def test_read_corrupt_file_is_none(tmp_path):
    f = tmp_path / "note_gitare.json"
    f.write_text('{"trake": {"guitar": [[0.1, 0.4', encoding="utf-8")
    assert read_guitar_notes(f) is None
    f.write_text('{"trake": {"guitar": [[0.1, "x", 64]]}}', encoding="utf-8")
    assert read_guitar_notes(f) is None
