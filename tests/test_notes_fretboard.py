import copy

import pytest

from engine.config import AnalysisConfig
from engine.fretboard import assign_positions_greedy as assign_positions, fold_bass
from engine.notes import contour, pitch_track, segment_notes
from engine.stems import load_stems

POS_KEYS = ("str", "fret", "gp")


@pytest.fixture(scope="module")
def tracks(synth_stems):
    cfg = AnalysisConfig()
    st = load_stems(synth_stems[0], cfg.sr)
    return cfg, pitch_track(st.vocals, cfg.sr, cfg.melody), pitch_track(st.bass, cfg.sr, cfg.bass)


def _strip(notes):
    return [{k: v for k, v in n.items() if k not in POS_KEYS} for n in notes]


def test_melody_matches_golden(tracks, golden):
    cfg, mel, _ = tracks
    assert segment_notes(mel, cfg.sr, cfg.melody) == _strip(golden["notes"])
    assert contour(mel, cfg.melody, cfg.contour_step) == golden["contour"]


def test_bass_matches_golden(tracks, golden):
    cfg, _, bas = tracks
    notes = segment_notes(bas, cfg.sr, cfg.bass)
    fold_bass(notes, cfg.fret.bass_min_midi)
    for n, pos in zip(notes, assign_positions(notes, cfg.fret.bass_pref, cfg.fret)):
        if pos:
            n.update(pos)
    assert notes == golden["bass"]


def test_positions_matches_golden(tracks, golden):
    cfg, mel, _ = tracks
    notes = segment_notes(mel, cfg.sr, cfg.melody)
    positions = assign_positions(notes, cfg.fret.melody_pref, cfg.fret)
    assert positions == [{k: n[k] for k in POS_KEYS} if "str" in n else None for n in golden["notes"]]


def test_out_of_range_note():
    fret = AnalysisConfig().fret
    [pos] = assign_positions([{"s": 0, "e": 1, "p": 100}], 7, fret)
    assert pos is None or 0 <= pos["fret"] <= fret.max_fret
