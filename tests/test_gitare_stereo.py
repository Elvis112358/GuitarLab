"""Stereo razdvajanje gitara po panorami (tools/gitare_stereo.py, dopuna faze 11 B)."""
import json

import numpy as np
import soundfile as sf

from engine.config import StereoParams
from tools.gitare_stereo import main, split_stereo, stereo_info

SR = 22050
P = StereoParams()


def _tone(f, sec=3.0):
    t = np.arange(int(SR * sec)) / SR
    return 0.3 * np.sin(2 * np.pi * f * t)


def _wide():
    left, right = _tone(220), _tone(330)
    return np.stack([left + 0.05 * right, right + 0.05 * left])  # (2, n): skoro potpuno lijevo i desno


def _energy_at(x, f):
    spec = np.abs(np.fft.rfft(x.mean(axis=0)))
    freqs = np.fft.rfftfreq(x.shape[1], 1 / SR)
    return float(spec[np.argmin(np.abs(freqs - f))] ** 2)


def test_hard_panned_tones_split():
    y = _wide()
    info = stereo_info(y, SR, P)
    assert info["siroko"] is True
    a, b = split_stereo(y, SR, P, info["granica"])
    assert _energy_at(a, 220) >= 0.9 * (_energy_at(a, 220) + _energy_at(b, 220))
    assert _energy_at(b, 330) >= 0.9 * (_energy_at(a, 330) + _energy_at(b, 330))


def test_masks_sum_to_input():
    y = _wide()
    a, b = split_stereo(y, SR, P, stereo_info(y, SR, P)["granica"])
    assert a.shape == y.shape == b.shape
    assert np.allclose(a + b, y, atol=1e-4)


def test_mono_is_not_wide():
    m = _tone(220) + _tone(330)
    info = stereo_info(np.stack([m, m]), SR, P)
    assert info["siroko"] is False
    assert info["korelacija"] > 0.99


def _song(tmp_path, y):
    stems = tmp_path / "work" / "Pjesma" / "stems_model"
    stems.mkdir(parents=True)
    sf.write(stems / "guitar.wav", y.T, SR)
    (stems / "info.json").write_text(json.dumps({"guitar_model": "becruily"}), encoding="utf-8")
    (tmp_path / "training" / "Pjesma").mkdir(parents=True)
    return stems


def test_cli_writes_split_when_wide(tmp_path):
    stems = _song(tmp_path, _wide())
    assert main(["Pjesma", "--training", str(tmp_path / "training"), "--work", str(tmp_path / "work")]) == 0
    assert (stems / "guitar_a.wav").is_file() and (stems / "guitar_b.wav").is_file()
    info = json.loads((stems / "info.json").read_text(encoding="utf-8"))
    assert info["guitar_model"] == "becruily" and info["stereo"]["siroko"] is True


def test_cli_removes_old_split_when_not_wide(tmp_path):
    m = _tone(220)
    stems = _song(tmp_path, np.stack([m, m]))
    for n in ("guitar_a", "guitar_b"):
        sf.write(stems / f"{n}.wav", np.zeros((100, 2)), SR)
    assert main(["Pjesma", "--training", str(tmp_path / "training"), "--work", str(tmp_path / "work")]) == 0
    assert not (stems / "guitar_a.wav").exists() and not (stems / "guitar_b.wav").exists()
    assert json.loads((stems / "info.json").read_text(encoding="utf-8"))["stereo"]["siroko"] is False


def test_cli_without_guitar_is_ok(tmp_path):
    (tmp_path / "work" / "Pjesma").mkdir(parents=True)
    (tmp_path / "training" / "Pjesma").mkdir(parents=True)
    assert main(["Pjesma", "--training", str(tmp_path / "training"), "--work", str(tmp_path / "work")]) == 0


def test_cli_removes_old_split_before_work(tmp_path, monkeypatch):
    import tools.gitare_stereo as gs

    stems = _song(tmp_path, _wide())
    for n in ("guitar_a", "guitar_b"):
        sf.write(stems / f"{n}.wav", np.zeros((100, 2)), SR)

    def boom(*a, **k):
        raise RuntimeError("pad")

    monkeypatch.setattr(gs, "split_stereo", boom)
    try:
        main(["Pjesma", "--training", str(tmp_path / "training"), "--work", str(tmp_path / "work")])
    except RuntimeError:
        pass
    assert not (stems / "guitar_a.wav").exists() and not (stems / "guitar_b.wav").exists()
