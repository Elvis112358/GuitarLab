import dataclasses

import numpy as np
import pytest
import soundfile as sf

from engine.beats import track_beats
from engine.chords import compute_chroma, recognize_chords
from engine.config import AnalysisConfig
from engine.evaluate import evaluate_chords
from engine.key import estimate_key
from engine.stems import load_stems


def _recognize(stem_dir, cfg=None):
    cfg = cfg or AnalysisConfig()
    st = load_stems(stem_dir, cfg.sr)
    beats = track_beats(st.mix, cfg.sr, cfg.hop, cfg.beats)
    chroma, bchroma = compute_chroma(st, cfg.hop, cfg.chords)
    return recognize_chords(chroma, bchroma, beats, st.duration, cfg.chords), chroma


@pytest.mark.parametrize("version", ["v1", None])  # stara verzija mora ostati pokretljiva
def test_matches_golden(synth_stems, golden, version):
    from engine.verzije import version_config

    chords, chroma = _recognize(synth_stems[0], version_config(version) if version else None)
    assert [c["c"] for c in chords] == [c["c"] for c in golden["chords"]]
    np.testing.assert_allclose([[c["s"], c["e"]] for c in chords], [[c["s"], c["e"]] for c in golden["chords"]], atol=1e-3)
    assert estimate_key(chroma) == golden["key"]


def test_synth_accuracy(synth_stems):
    stems, truth = synth_stems
    chords, _ = _recognize(stems)
    assert evaluate_chords(truth, chords)["majmin"] >= 0.9


def test_silence_no_crash(tmp_path):
    for name in ("vocals", "bass", "drums", "other"):
        sf.write(str(tmp_path / f"{name}.wav"), np.zeros(2 * 22050, dtype=np.float32), 22050)
    chords, _ = _recognize(tmp_path)
    assert isinstance(chords, list)
    assert all(c["c"] == "N" for c in chords)


def test_param_changes_output(synth_stems):
    base, _ = _recognize(synth_stems[0])
    cfg = AnalysisConfig()
    cfg.chords = dataclasses.replace(cfg.chords, self_transition=0.2)
    loose, _ = _recognize(synth_stems[0], cfg)
    assert len(loose) >= len(base)


def test_large_softmax_scale_stays_finite(synth_stems, golden):
    cfg = AnalysisConfig()
    cfg.chords = dataclasses.replace(cfg.chords, softmax_scale=1000.0)
    chords, _ = _recognize(synth_stems[0], cfg)
    assert [c["c"] for c in chords] == [c["c"] for c in golden["chords"]]
