"""Prijedlog instrumentalnih dijelova iz vokalne trake (engine/vocal.py)."""
import numpy as np

from engine.config import AnalysisConfig, VocalParams
from engine.vocal import frame_db, instrumental_spans


def test_quiet_vocal_section_is_instrumental():
    t = np.arange(0, 60, 0.1)
    db = np.where((t >= 20) & (t < 30), -60.0, -20.0)    # 20–30 s bez pjevanja
    flags = instrumental_spans(db, t, [(0, 20), (20, 30), (30, 60)], VocalParams())
    assert flags == [False, True, False]


def test_section_with_some_singing_is_not_instrumental():
    t = np.arange(0, 60, 0.1)
    db = np.full(len(t), -20.0)
    db[(t >= 20) & (t < 30)] = -60.0
    db[(t >= 20) & (t < 25)] = -20.0                      # pola dijela se pjeva
    assert instrumental_spans(db, t, [(0, 20), (20, 30), (30, 60)], VocalParams()) == [False, False, False]


def test_frame_db_of_silence_is_low_and_shape_matches():
    y = np.zeros(22050)
    y[11025:] = 0.5
    db, times = frame_db(y, 22050, 2048)
    assert len(db) == len(times) == 22050 // 2048
    assert db[0] < -100 and db[-1] > -10


def test_vocal_params_are_configurable():
    cfg = AnalysisConfig.from_dict({"vocal": {"quiet_db": 10.0}})
    assert cfg.vocal.quiet_db == 10.0
