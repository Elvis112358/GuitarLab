import json

import numpy as np
import pytest
import soundfile as sf

from engine.config import AnalysisConfig
from tests.synth import chart_text, make_stems
from tools.groundtruth import Paths, build_candidate, load_draft, save_ground_truth

SONG = "Još uvek"


def make_song(root, chart=None):
    p = Paths(root / "training", root / "work", root / "ground_truth")
    stems = root / "work" / SONG / "stems"
    truth = make_stems(stems)
    mix = sum(sf.read(str(stems / f"{n}.wav"))[0] for n in ("vocals", "bass", "drums", "other"))
    song_dir = p.training / SONG
    song_dir.mkdir(parents=True)
    sf.write(str(song_dir / "audio.wav"), mix.astype(np.float32), 22050)
    if chart is not False:
        (song_dir / "akordi.txt").write_text(chart or chart_text(), encoding="utf-8")
    return p, truth


@pytest.fixture(scope="module")
def candidate(tmp_path_factory):
    p, truth = make_song(tmp_path_factory.mktemp("gt"))
    return p, truth, build_candidate(SONG, p, AnalysisConfig())


def test_build_candidate(candidate):
    _, truth, cand = candidate
    assert cand["reviewed"] is False
    assert cand["transpose"] == 0
    assert [c["c"] for c in cand["chords"] if c["c"] != "X"] == [c["c"] for c in truth]
    assert all(c["confirmed"] is False for c in cand["chords"])
    assert cand["lines"] and cand["beat_grid"]


def _confirm_all(data):
    data = json.loads(json.dumps(data))
    for c in data["chords"]:
        c["confirmed"] = True
    return data


def test_save_never_writes_lyrics(candidate):
    p, _, cand = candidate
    path = save_ground_truth(cand, p, confirm=False)
    text = path.read_text(encoding="utf-8")
    saved = json.loads(text)
    assert "lines" not in saved
    assert "prvi red teksta" not in text
    assert saved["reviewed"] is False
    assert set(saved["chords"][0]) == {"c", "s", "e"}


def test_confirm_requires_all_flags(candidate):
    p, _, cand = candidate
    data = _confirm_all(cand)
    data["chords"][1]["flag"] = True
    data["chords"][1]["confirmed"] = False
    with pytest.raises(ValueError, match="1 nepotvrđen"):
        save_ground_truth(data, p, confirm=True)
    saved = json.loads(save_ground_truth(_confirm_all(data), p, confirm=True).read_text(encoding="utf-8"))
    assert saved["reviewed"] is True


def test_draft_roundtrip_keeps_pending(candidate):
    p, _, cand = candidate
    data = json.loads(json.dumps(cand))
    data["chords"][2]["flag"] = True
    data["chords"][2]["confirmed"] = False
    save_ground_truth(data, p, confirm=False)
    draft = load_draft(SONG, p)
    assert draft["chords"][2]["flag"] is True and draft["chords"][2]["confirmed"] is False
    assert draft["reviewed"] is False


def test_archive_on_overwrite(tmp_path, candidate):
    _, _, cand = candidate
    p = Paths(tmp_path / "training", tmp_path / "work", tmp_path / "gt")
    save_ground_truth(cand, p, confirm=False)
    save_ground_truth(cand, p, confirm=False)
    assert len(list((p.gt / ".arhiva").glob("*.json"))) == 1


def test_missing_chart_errors(tmp_path):
    p, _ = make_song(tmp_path, chart=False)
    with pytest.raises(FileNotFoundError, match="akordi.txt"):
        build_candidate(SONG, p, AnalysisConfig())
