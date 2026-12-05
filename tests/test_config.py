import pytest

from engine.config import AnalysisConfig


def test_defaults_match_legacy():
    cfg = AnalysisConfig()
    assert cfg.chords.self_transition == 0.85
    assert cfg.melody.min_prob == 0.25
    assert cfg.bass.hop == 256
    assert cfg.fret.tuning == [40, 45, 50, 55, 59, 64]


def test_partial_override():
    cfg = AnalysisConfig.from_dict({"chords": {"bass_weight": 0.4}})
    assert cfg.chords.bass_weight == 0.4
    assert cfg.chords.self_transition == 0.85


def test_roundtrip():
    cfg = AnalysisConfig.from_dict({"melody": {"fmax": 1000.0}, "hop": 256})
    assert AnalysisConfig.from_dict(cfg.to_dict()) == cfg


def test_unknown_key_raises():
    with pytest.raises(ValueError, match="chords.bass_weigth"):
        AnalysisConfig.from_dict({"chords": {"bass_weigth": 1}})


def test_wrong_type_raises():
    with pytest.raises(ValueError, match="chords.self_transition"):
        AnalysisConfig.from_dict({"chords": {"self_transition": "visoko"}})
