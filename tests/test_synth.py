import soundfile as sf

from tests.synth import make_stems


def _dur(p):
    info = sf.info(str(p))
    return info.frames / info.samplerate


def test_make_stems_writes_four_tracks(tmp_path):
    truth = make_stems(tmp_path)
    for name in ("vocals", "bass", "drums", "other"):
        assert abs(_dur(tmp_path / f"{name}.wav") - 16.0) <= 0.01
    assert not (tmp_path / "guitar.wav").exists()
    assert len(truth) == 8
    assert truth[0] == {"c": "Bm", "s": 0.0, "e": 2.0}


def test_make_stems_writes_six_tracks(tmp_path):
    truth = make_stems(tmp_path, six_stems=True)
    for name in ("vocals", "bass", "drums", "other", "guitar", "piano"):
        assert (tmp_path / f"{name}.wav").exists()
    assert len(truth) == 8
