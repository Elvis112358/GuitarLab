"""Spisak pjesama, audio i trake s Range, podaci za Player."""
import json
from urllib.parse import quote

import pytest

from desktop.library import resolve
from tests.desktop.conftest import DJ, QUEEN, SMAK, make_client, make_library, write_wav


def url(song_id, *rest):
    return "/".join(["/api/songs", quote(song_id, safe=""), *rest])


@pytest.fixture
def lib(tmp_path):
    s = make_library(tmp_path)
    with make_client(s, dist=tmp_path / "nema") as c:
        yield c, s, tmp_path


def _stems(work_dir, names=("guitar", "vocals", "bass", "drums", "other")):
    for n in names:
        write_wav(work_dir / "stems_model" / f"{n}.wav", seconds=0.1)
    for n in ("bez_gitare", "bez_vokala"):
        write_wav(work_dir / "stems_model" / f"{n}.wav", seconds=0.1)
    (work_dir / "stems_model" / "info.json").write_text(json.dumps({"guitar_share": 0.3, "guitar_model": "becruily"}),
                                                        encoding="utf-8")


def test_songs_list(lib):
    c, _, _ = lib
    songs = c.get("/api/songs").json()["songs"]
    assert [x["id"] for x in songs] == [f"training:{DJ}", f"training:{SMAK}", f"batch2:{QUEEN}"]
    assert songs[1]["akordi"] == "nacrt"


def test_audio_supports_range(lib):
    c, s, root = lib
    size = (root / "training" / SMAK / "audio.wav").stat().st_size
    r = c.get(url(f"training:{SMAK}", "audio"), headers={"Range": "bytes=0-99"})
    assert r.status_code == 206 and len(r.content) == 100
    assert r.headers["content-range"] == f"bytes 0-99/{size}"
    assert r.headers["content-type"].startswith("audio/wav")
    r = c.get(url(f"training:{SMAK}", "audio"), headers={"Range": "bytes=-10"})
    assert r.status_code == 206 and len(r.content) == 10
    r = c.get(url(f"training:{SMAK}", "audio"), headers={"Range": "bytes=999999999-"})
    assert r.status_code == 416
    r = c.get(url(f"training:{SMAK}", "audio"))
    assert r.status_code == 200 and len(r.content) == size


def test_audio_route_with_unicode_id(lib):
    c, _, _ = lib
    r = c.get(url(f"training:{DJ}", "audio"))
    assert r.status_code == 200 and r.headers["content-type"].startswith("audio/mpeg")
    assert c.get(url(f"batch2:{QUEEN}", "audio")).status_code == 200


def test_unknown_song_404(lib):
    c, _, _ = lib
    assert c.get(url("training:nema", "audio")).status_code == 404
    assert c.get(url("training:nema", "player")).status_code == 404
    assert "error" in c.get(url("training:nema", "player")).json()


def test_unknown_stem_404(lib):
    c, s, _ = lib
    _stems(resolve(s, f"training:{SMAK}").work_dir)
    assert c.get(url(f"training:{SMAK}", "stems", "guitar")).status_code == 200
    assert c.get(url(f"training:{SMAK}", "stems", "bez_vokala")).status_code == 200
    for bad in ("audio", "info", "..%2F..%2Fx", "piano"):
        assert c.get(url(f"training:{SMAK}", "stems", bad)).status_code == 404


def test_player_without_stems_plays_original(lib):
    c, _, _ = lib
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    assert d["stems"] == [] and d["audio"] == url(f"batch2:{QUEEN}", "audio")
    assert (d["title"], d["artist"]) == ("You Don't Fool Me", "Queen")


def test_player_without_piano(lib):
    c, s, _ = lib
    _stems(resolve(s, f"training:{SMAK}").work_dir)
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert [x["name"] for x in d["stems"]] == ["guitar", "vocals", "bass", "drums", "other"]
    assert d["stems"][0]["url"] == url(f"training:{SMAK}", "stems", "guitar")
    assert d["guitar_model"] == "becruily"


def test_player_with_piano_keeps_order(lib):
    c, s, _ = lib
    _stems(resolve(s, f"training:{SMAK}").work_dir, ("piano", "other", "guitar", "vocals", "bass", "drums"))
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert [x["name"] for x in d["stems"]] == ["guitar", "vocals", "bass", "drums", "piano", "other"]


def test_player_without_chart_uses_analysis(lib):
    c, s, _ = lib
    ref = resolve(s, f"batch2:{QUEEN}")
    ref.work_dir.mkdir(parents=True)
    (ref.work_dir / "analysis.json").write_text(json.dumps({"key": "D", "tempo": 120.4, "chords": [
        {"c": "D", "s": 0.0, "e": 1.5}, {"c": "A", "s": 1.5, "e": 3.0}]}), encoding="utf-8")
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    assert d["chords_source"] == "analiza" and d["lines"] is None and d["sections"] == []
    assert [(x["c"], x["s"], x["e"]) for x in d["chords"]] == [("D", 0.0, 1.5), ("A", 1.5, 3.0)]
    assert d["key"] == "D" and d["tempo"] == 120


def test_player_nothing(lib):
    c, _, _ = lib
    d = c.get(url(f"training:{DJ}", "player")).json()
    assert d["chords"] == [] and d["chords_source"] is None and d["lines"] is None


def test_player_with_draft(lib):
    c, s, root = lib
    gt = {"song": SMAK, "source": "tekst", "transpose": 0, "reviewed": False,
          "chords": [{"c": "Am", "s": 0.0, "e": 0.5}, {"c": "C", "s": 0.5, "e": 1.0}],
          "sections": [{"name": "Strofa", "s": 0.0, "e": 1.0, "instrumental": False}],
          "beat_grid": [], "align": {}, "pending": [1], "secs": [0, 0], "deleted": 0}
    (root / "ground_truth" / f"{SMAK}.json").write_text(json.dumps(gt), encoding="utf-8")
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert d["chords_source"] == "ground_truth"
    assert [x["c"] for x in d["chords"]] == ["Am", "C"] and d["chords"][1]["flag"] is True
    assert d["lines"] and d["lines"][0]["name"] == "Strofa"
    assert d["sections"][0]["name"] == "Strofa"


def test_player_sends_notes_bass_beats(lib):
    c, s, _ = lib
    ref = resolve(s, f"batch2:{QUEEN}")
    ref.work_dir.mkdir(parents=True)
    (ref.work_dir / "analysis.json").write_text(json.dumps({"chords": [{"c": "D", "s": 0.0, "e": 2.0}],
        "beats": [0.5, 1.0, 1.5],
        "notes": [{"s": 0.1, "e": 0.4, "p": 62, "str": 3, "fret": 7, "gp": 62}, {"s": 0.5, "e": 0.6, "p": 30}],
        "bass": [{"s": 0.0, "e": 0.5, "p": 38, "str": 1, "fret": 5, "gp": 50}]}), encoding="utf-8")
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    assert d["notes"] == [{"s": 0.1, "e": 0.4, "p": 62, "gp": 62, "str": 3, "fret": 7}]  # nota bez žice/praga ispada
    assert d["bass"] == [{"s": 0.0, "e": 0.5, "p": 38, "gp": 50, "str": 1, "fret": 5}]  # stvarni ton i ton na gitari
    assert d["beats"] == [0.5, 1.0, 1.5] and d["analiza"] is True


def _draft(root, beat_grid=()):
    gt = {"song": SMAK, "source": "tekst", "transpose": 0, "reviewed": False,
          "chords": [{"c": "Am", "s": 0.0, "e": 0.5}, {"c": "C", "s": 0.5, "e": 1.0}],
          "sections": [{"name": "Strofa", "s": 0.0, "e": 1.0, "instrumental": False}],
          "beat_grid": list(beat_grid), "align": {}, "pending": [1], "secs": [0, 0], "deleted": 0}
    (root / "ground_truth" / f"{SMAK}.json").write_text(json.dumps(gt), encoding="utf-8")


def test_player_draft_without_analysis_has_empty_layers(lib):
    c, _, root = lib
    _draft(root)
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert d["chords_source"] == "ground_truth"
    assert d["notes"] == [] and d["bass"] == [] and d["beats"] == [] and d["analiza"] is False


def test_player_beats_prefer_draft_grid(lib):
    c, s, root = lib
    _draft(root, beat_grid=[0.0, 0.5])
    ref = resolve(s, f"training:{SMAK}")
    ref.work_dir.mkdir(parents=True)
    (ref.work_dir / "analysis.json").write_text(json.dumps({"beats": [9.0], "notes": [], "bass": []}), encoding="utf-8")
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert d["beats"] == [0.0, 0.5] and d["analiza"] is True  # isti izvor kao objava (desktop/objava.song_source)
