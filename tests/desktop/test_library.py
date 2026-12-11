"""Izvori pjesama, ID-evi i stanje pjesme iz fajlova."""
import json
from pathlib import Path

import pytest

from desktop.library import list_songs, resolve, song_state, stems_ready
from desktop.settings import load_settings
from tests.desktop.conftest import DJ, QUEEN, SMAK, make_library, write_wav


def test_default_settings_when_file_missing(tmp_path):
    s = load_settings(tmp_path / "nema.json", tmp_path)
    assert [x.key for x in s.sources] == ["training", "batch2", "moje"]
    assert s.sources[0].training == tmp_path / "training"
    assert s.sources[1].work == tmp_path / "work" / "batch2"
    assert s.sources[2].training == Path.home() / "Documents" / "GuitarLab"
    assert s.default_source == "moje"


def test_settings_from_file(tmp_path):
    f = tmp_path / "guitarlab.json"
    f.write_text(json.dumps({"sources": [{"key": "a", "name": "A", "training": "t", "work": "w", "gt": "g"}],
                             "default_source": "a"}), encoding="utf-8")
    s = load_settings(f, tmp_path)
    assert s.sources[0].training == tmp_path / "t" and s.default_source == "a"


@pytest.mark.parametrize("cfg", [
    {"sources": [{"key": "a", "name": "A", "training": "t", "work": "w", "gt": "g"}], "default_source": "b"},
    {"sources": [{"key": "a", "name": "A", "training": "t", "work": "w", "gt": "g", "x": 1}]},
    {"sources": [], "nesto": 1},
    {"sources": [{"key": "a:b", "name": "A", "training": "t", "work": "w", "gt": "g"}]},
])
def test_settings_reject_bad_config(tmp_path, cfg):
    f = tmp_path / "guitarlab.json"
    f.write_text(json.dumps(cfg), encoding="utf-8")
    with pytest.raises(ValueError):
        load_settings(f, tmp_path)


def test_lists_only_song_folders(tmp_path):
    s = make_library(tmp_path)
    ids = [r.id for r in list_songs(s)]
    assert ids == [f"training:{DJ}", f"training:{SMAK}", f"batch2:{QUEEN}"]


def test_ids_roundtrip_unicode_names(tmp_path):
    s = make_library(tmp_path)
    for ref in list_songs(s):
        assert resolve(s, ref.id) == ref
    ref = resolve(s, f"training:{DJ}")
    assert ref.dir == tmp_path / "training" / DJ
    assert ref.work_dir == tmp_path / "work" / DJ
    assert ref.paths.gt == tmp_path / "ground_truth"


@pytest.mark.parametrize("bad", ["training:../x", "nepoznat:a", "training:", "training", f"batch2:{SMAK}",
                                 "training:Prazan", "training:README.md"])
def test_resolve_rejects_unknown_and_traversal(tmp_path, bad):
    s = make_library(tmp_path)
    with pytest.raises(KeyError):
        resolve(s, bad)


def test_state_chart_and_review(tmp_path):
    s = make_library(tmp_path)
    assert song_state(resolve(s, f"training:{DJ}"))["akordi"] == "nema"
    assert song_state(resolve(s, f"training:{SMAK}"))["akordi"] == "nacrt"
    gt = tmp_path / "ground_truth" / f"{SMAK}.json"
    gt.write_text(json.dumps({"reviewed": False, "chords": []}), encoding="utf-8")
    assert song_state(resolve(s, f"training:{SMAK}"))["akordi"] == "nacrt"
    gt.write_text(json.dumps({"reviewed": True, "chords": []}), encoding="utf-8")
    assert song_state(resolve(s, f"training:{SMAK}"))["akordi"] == "potvrdjeno"


def _stems(work_dir, info=True, marker=False):
    for n in ("vocals", "bass", "drums", "other", "guitar"):
        write_wav(work_dir / "stems_model" / f"{n}.wav", seconds=0.1)
    if info:
        (work_dir / "stems_model" / "info.json").write_text(
            json.dumps({"guitar_share": 0.37, "threshold": 0.1, "guitar_model": "becruily"}), encoding="utf-8")
    if marker:
        (work_dir / "stems_model" / ".nedovrseno").write_text("", encoding="utf-8")


def test_state_stems_and_analysis(tmp_path):
    s = make_library(tmp_path)
    ref = resolve(s, f"training:{SMAK}")
    st = song_state(ref)
    assert st["trake"] == "nema" and st["key"] is None and st["guitar_share"] is None
    _stems(ref.work_dir)
    (ref.work_dir / "analysis.json").write_text(json.dumps({"key": "Bm", "tempo": 129.2, "chords": [
        {"c": "N", "s": 0, "e": 1}, {"c": "Bm", "s": 1, "e": 2}, {"c": "F#", "s": 2, "e": 3},
        {"c": "Bm", "s": 3, "e": 4}]}), encoding="utf-8")
    st = song_state(ref)
    assert st["trake"] == "gotove" and st["guitar_share"] == 0.37 and st["guitar_model"] == "becruily"
    assert st["key"] == "Bm" and st["tempo"] == 129 and st["chords"] == ["Bm", "F#"]
    assert st["posao"] is None


def test_unknown_key_is_none(tmp_path):
    s = make_library(tmp_path)
    ref = resolve(s, f"training:{SMAK}")
    ref.work_dir.mkdir(parents=True)
    (ref.work_dir / "analysis.json").write_text(json.dumps({"key": "N", "tempo": 0, "chords": []}), encoding="utf-8")
    assert song_state(ref)["key"] is None


def test_stems_model_with_marker_is_not_ready(tmp_path):
    _stems(tmp_path, marker=True)
    assert not stems_ready(tmp_path)
    (tmp_path / "stems_model" / ".nedovrseno").unlink()
    assert stems_ready(tmp_path)


def test_stems_without_info_not_ready(tmp_path):
    _stems(tmp_path, info=False)
    assert not stems_ready(tmp_path)


def test_title_and_artist_split(tmp_path):
    s = make_library(tmp_path)
    st = song_state(resolve(s, f"training:{SMAK}"))
    assert (st["artist"], st["title"], st["source"], st["source_name"]) == ("Smak", "Ljudi nije fer", "training", "Trening")
    write_wav(tmp_path / "moje" / "Bez izvodjaca" / "audio.wav")
    st = song_state(resolve(s, "moje:Bez izvodjaca"))
    assert (st["artist"], st["title"]) == ("", "Bez izvodjaca")


def test_song_state_reports_vokali_and_klavir(tmp_path):
    from desktop.library import resolve, song_state
    from tests.desktop.conftest import SMAK, make_library, write_wav

    s = make_library(tmp_path)
    ref = resolve(s, f"training:{SMAK}")
    from desktop.library import REQUIRED_STEMS
    for n in REQUIRED_STEMS:
        write_wav(ref.work_dir / "stems_model" / f"{n}.wav", seconds=0.1)
    (ref.work_dir / "stems_model" / "info.json").write_text(json.dumps({"vokali": "anvuew", "klavir": "sw"}))
    assert stems_ready(ref.work_dir)
    st = song_state(ref)
    assert (st["vokali"], st["klavir"]) == ("anvuew", "sw")
