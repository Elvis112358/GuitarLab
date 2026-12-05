import json
from pathlib import Path

import pytest

from tests.synth import make_stems

GOLDEN = Path(__file__).parent / "fixtures" / "golden_synth.json"


@pytest.fixture(scope="session")
def synth_stems(tmp_path_factory):
    stems = tmp_path_factory.mktemp("synth") / "work" / "stems"
    truth = make_stems(stems)
    return stems, truth


@pytest.fixture(scope="session")
def golden():
    return json.loads(GOLDEN.read_text(encoding="utf-8"))
