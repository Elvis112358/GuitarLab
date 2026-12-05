"""Verzije modela: svaka je pun skup parametara u engine/verzije/, zadnja je ujedno podrazumijevana."""
import json

import pytest

from engine.config import AnalysisConfig, load_config
from engine.verzije import VERZIJE_DIR, latest_version, version_config, version_names


def test_versions_listed_in_order():
    names = version_names()
    assert names[:4] == ["v1", "v2", "v3", "v4"]
    assert latest_version() == names[-1]


def test_latest_version_equals_defaults():
    assert version_config(latest_version()) == AnalysisConfig()


def test_v1_is_old_model():
    c = version_config("v1").chords
    assert c.softmax_scale == 12.0
    assert c.key_penalty == 0.0


def test_v2_uses_key_and_sharper_scores():
    c = version_config("v2").chords
    assert c.softmax_scale == 20.0
    assert c.key_penalty == 0.1


def test_v2_penalizes_every_chord_outside_key():
    assert version_config("v2").chords.key_third_gate == 0.0


def test_v3_lets_clearly_heard_third_through():
    c = version_config("v3").chords
    assert c.key_penalty == 0.1
    assert c.key_third_gate == 0.125


def test_v4_takes_tuning_from_mix():
    assert version_config("v4").chords.tuning_from_mix is True
    for old in ("v1", "v2", "v3"):
        assert version_config(old).chords.tuning_from_mix is False


def test_version_files_hold_full_chord_params():
    """Promjena podrazumijevanih vrijednosti ne smije tiho promijeniti staru verziju."""
    for name in version_names():
        d = json.loads((VERZIJE_DIR / f"{name}.json").read_text(encoding="utf-8"))
        assert set(d["chords"]) == set(AnalysisConfig().chords.__dataclass_fields__)


def test_version_file_works_as_config():
    assert load_config(VERZIJE_DIR / "v1.json") == version_config("v1")


def test_unknown_version():
    with pytest.raises(ValueError, match="v99"):
        version_config("v99")
