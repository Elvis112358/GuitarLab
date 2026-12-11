import numpy as np
import pytest

from engine.beats import track_beats
from engine.config import AnalysisConfig
from engine.stems import load_stems
from tests.synth import make_stems

SR = 22050


def test_load_four_stems(synth_stems):
    st = load_stems(synth_stems[0], SR)
    assert abs(st.duration - 16.0) <= 0.05
    assert len(st.mix) == len(st.vocals) == len(st.other)


def test_load_six_stems(tmp_path):
    make_stems(tmp_path, six_stems=True)
    st = load_stems(tmp_path, SR)
    assert abs(st.duration - 16.0) <= 0.05
    assert np.abs(st.other).max() > 0.1  # akord iz guitar.wav je pripojen


def test_missing_vocals(tmp_path):
    make_stems(tmp_path)
    (tmp_path / "vocals.wav").unlink()
    with pytest.raises(FileNotFoundError, match="vocals.wav"):
        load_stems(tmp_path, SR)


def test_tempo_synth(synth_stems, golden):
    cfg = AnalysisConfig()
    st = load_stems(synth_stems[0], cfg.sr)
    b = track_beats(st.mix, cfg.sr, cfg.hop, cfg.beats)
    assert 115 <= b.tempo <= 125
    assert b.tempo == pytest.approx(golden["tempo"])
    np.testing.assert_allclose(np.round(b.times, 3), golden["beats"], atol=1e-3)


def test_load_stems_reads_optional_lead_vocal(tmp_path):
    import soundfile as sf
    make_stems(tmp_path)
    voc, sr = sf.read(str(tmp_path / "vocals.wav"), dtype="float32")
    sf.write(str(tmp_path / "vocals_lead.wav"), voc * 0.5, sr)
    plain = load_stems(tmp_path, SR)
    (tmp_path / "vocals_lead.wav").unlink()
    without = load_stems(tmp_path, SR)
    assert without.lead_vocal is None
    assert plain.lead_vocal.shape == plain.vocals.shape
    np.testing.assert_allclose(plain.mix, without.mix)  # glavni vokal ne ulazi u mix (već je u vocals)
