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


@pytest.mark.parametrize("bad,key", [
    ({"fret": {"tuning": ["E2", 45, 50, 55, 59, 64]}}, "fret.tuning"),
    ({"fret": {"tuning": [40.5, 45, 50, 55, 59, 64]}}, "fret.tuning"),
    ({"chords": {"qualities": {"maj7": "0,4,7,11"}}}, "chords.qualities"),
])
def test_wrong_element_type_raises(bad, key):
    with pytest.raises(ValueError, match=key):
        AnalysisConfig.from_dict(bad)


@pytest.mark.parametrize("bad,key", [
    ({"chords": {"self_transition": 1.5}}, "chords.self_transition"),
    ({"hop": 0}, "hop"),
    ({"contour_step": 0}, "contour_step"),
    ({"chords": {"bass_fmin": "X9"}}, "chords.bass_fmin"),
    ({"melody": {"min_prob": -0.1}}, "melody.min_prob"),
    ({"chords": {"softmax_scale": 0}}, "chords.softmax_scale"),
])
def test_out_of_range_raises(bad, key):
    with pytest.raises(ValueError, match=key.replace(".", r"\.")):
        AnalysisConfig.from_dict(bad)
