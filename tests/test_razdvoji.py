"""Razdvajanje za gitariste: gitara iz becruily modela, ostalo iz Demucsa na traci bez gitare."""
from pathlib import Path

import numpy as np
import pytest

from tools.razdvoji import GUITAR_MAIN, assemble, guitar_share, mixes, stem_name


def _a(*v):
    return np.array(v, dtype=np.float32)


def test_stem_name_reads_label_from_separator_file():
    assert stem_name(Path("audio_(Guitar)_becruily_guitar.wav")) == "guitar"
    assert stem_name(Path("x_(Other)_htdemucs_6s.wav")) == "other"
    assert stem_name(Path("bez_gitare.wav")) is None


def test_stem_name_of_chained_separation_is_the_last_label():
    assert stem_name(Path("audio_(Other)_becruily_guitar_(Bass)_htdemucs_6s.wav")) == "bass"


def test_assemble_takes_guitar_from_guitar_model_and_folds_demucs_guitar_into_other():
    rest = {"vocals": _a(1, 1, 1), "drums": _a(2, 2, 2), "bass": _a(3, 3, 3),
            "guitar": _a(0.5, 0.5, 0.5), "piano": _a(4, 4, 4), "other": _a(5, 5, 5)}
    out = assemble(_a(9, 9, 9, 9), rest)
    assert set(out) == {"guitar", "vocals", "drums", "bass", "piano", "other"}
    np.testing.assert_allclose(out["guitar"], [9, 9, 9])          # skraćeno na najkraću traku
    np.testing.assert_allclose(out["other"], [5.5, 5.5, 5.5])     # ostatak gitare iz Demucsa ide u „ostalo“
    np.testing.assert_allclose(out["piano"], [4, 4, 4])


def test_assemble_without_piano_stem():
    rest = {"vocals": _a(1), "drums": _a(2), "bass": _a(3), "other": _a(5)}
    out = assemble(_a(9), rest)
    assert set(out) == {"guitar", "vocals", "drums", "bass", "other"}


def test_mixes_backing_track_and_karaoke():
    stems = {"guitar": _a(.01), "vocals": _a(.02), "drums": _a(.04), "bass": _a(.08), "other": _a(.16)}
    m = mixes(stems)
    np.testing.assert_allclose(m["bez_gitare"], [.30], rtol=1e-6)
    np.testing.assert_allclose(m["bez_vokala"], [.29], rtol=1e-6)


def test_mixes_never_clip():
    stems = {"guitar": _a(0.8), "vocals": _a(0.8), "drums": _a(0.0), "bass": _a(0.0), "other": _a(0.0)}
    assert float(np.abs(mixes(stems)["bez_gitare"]).max()) <= 0.99


def test_guitar_share_is_energy_of_guitar_among_all_stems():
    stems = {"guitar": _a(1, -1), "vocals": _a(2, 2), "bass": _a(1, 1), "drums": _a(0, 0), "other": _a(1, 1)}
    assert abs(guitar_share(stems) - 2 / (2 + 8 + 2 + 0 + 2)) < 1e-9


def test_guitar_share_without_guitar_stem_is_zero():
    assert guitar_share({"vocals": _a(1), "other": _a(1)}) == 0.0


def test_threshold_splits_quiet_and_main_guitar():
    # Bajaga: gitara 1,9 % (Demucs), Smak: 37,5 %; prag je između
    assert 0.019 < GUITAR_MAIN < 0.375


def test_mask_factor_reads_yaml_with_python_tuples():
    pytest.importorskip("yaml")  # yaml je samo u .venv-sep; tamo: .venv-sep\Scripts\python -m pytest tests/test_razdvoji.py
    from tools.razdvoji import mask_factor
    text = "model:\n  freqs_per_bands: !!python/tuple\n  - 2\n  - 4\n  mlp_expansion_factor: 1\n"
    assert mask_factor(text) == 1
    assert mask_factor("model:\n  dim: 384\n") == 4
