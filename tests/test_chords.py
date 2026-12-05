import dataclasses

import numpy as np
import pytest
import soundfile as sf

from engine.beats import track_beats
from engine.chords import compute_chroma, recognize_chords
from engine.config import AnalysisConfig
from engine.evaluate import evaluate_chords
from engine.key import estimate_key
from engine.stems import Stems, load_stems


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


def _tuning_stems(sr=22050, dur=3.0):
    """Akordna traka (C dur) je štimovana 0,3 polutona više, a mix je tačno na A440 (kao Hanka: vlastiti štim akorda vara)."""
    t = np.arange(int(sr * dur)) / sr
    tone = lambda midi: np.sin(2 * np.pi * 440.0 * 2 ** ((midi - 69) / 12) * t)
    other = sum(tone(m + 0.3) for m in (60, 64, 67)).astype(np.float32) / 3
    mix = sum(tone(m) for m in (57, 69, 76)).astype(np.float32) / 3
    z = np.zeros_like(other)
    return Stems(vocals=z, bass=z, drums=z, other=other, mix=mix, sr=sr, duration=dur)


def test_tuning_from_mix_drives_chord_chroma():
    import librosa

    st = _tuning_stems()
    p = dataclasses.replace(AnalysisConfig().chords, tuning_from_mix=True)
    chroma, _ = compute_chroma(st, 512, p)
    mix_tuning = librosa.estimate_tuning(y=st.mix, sr=st.sr, bins_per_octave=p.bins_per_octave)
    assert abs(mix_tuning) < 0.1
    expected = librosa.feature.chroma_cqt(y=st.other, sr=st.sr, hop_length=512, bins_per_octave=p.bins_per_octave,
                                          tuning=mix_tuning)
    np.testing.assert_allclose(chroma, expected, atol=1e-6)


def test_tuning_from_chord_signal_when_flag_off():
    st = _tuning_stems()
    on = compute_chroma(st, 512, dataclasses.replace(AnalysisConfig().chords, tuning_from_mix=True))[0]
    off = compute_chroma(st, 512, dataclasses.replace(AnalysisConfig().chords, tuning_from_mix=False))[0]
    assert not np.allclose(on, off, atol=1e-3)  # stari put (v1–v3) štim procjenjuje iz same akordne trake
