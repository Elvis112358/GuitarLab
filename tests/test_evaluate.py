import pytest

from engine.evaluate import compare, evaluate_chords, to_mirex


@pytest.mark.parametrize("label,expected", [
    ("Bm", "B:min"), ("F#", "F#:maj"), ("E7", "E:7"), ("N", "N"), ("Emaj7", "E:maj7"),
    ("Bm7", "B:min7"), ("E/G#", "E:maj/3"), ("Asus4", "A:sus4"), ("Bdim", "B:dim"),
    ("Hm", "B:min"), ("Bb", "Bb:maj"),
    ("Bm7b5", "B:hdim7"), ("A7sus4", "A:sus4(b7)"), ("A7sus2", "A:sus2(b7)"), ("Asus", "A:sus4"), ("C6/9", "C:maj6(9)"),
    ("Cmaj9", "C:maj9"), ("Am9", "A:min9"), ("G11", "G:11"), ("G13", "G:13"), ("X", "X"), ("N.C.", "N"),
])
def test_to_mirex_table(label, expected):
    assert to_mirex(label) == expected


def test_to_mirex_unknown_raises():
    with pytest.raises(ValueError, match="'Xyz'"):
        to_mirex("Xyz")


def seg(c, s, e):
    return {"c": c, "s": s, "e": e}


def test_perfect_prediction():
    ref = [seg("Bm", 0, 2), seg("F#", 2, 4), seg("E7", 4, 6)]
    res = evaluate_chords(ref, ref)
    assert res == {"root": 1.0, "majmin": 1.0, "sevenths": 1.0}


def test_half_wrong():
    ref = [seg("Bm", 0, 2), seg("F#", 2, 4)]
    est = [seg("Bm", 0, 2), seg("C", 2, 4)]
    assert evaluate_chords(ref, est)["majmin"] == pytest.approx(0.5)


def test_root_vs_quality():
    res = evaluate_chords([seg("E7", 0, 2)], [seg("E", 0, 2)])
    assert res["root"] == 1.0
    assert res["majmin"] == 1.0
    assert res["sevenths"] == 0.0


def test_duration_mismatch():
    ref = [seg("Bm", 0, 4)]
    assert evaluate_chords(ref, [seg("Bm", 0, 6)])["majmin"] == pytest.approx(1.0)
    assert evaluate_chords(ref, [seg("Bm", 0, 2)])["majmin"] == pytest.approx(0.5)


def test_compare_shows_delta():
    out = compare({"a": {"majmin": 0.5}}, {"a": {"majmin": 0.75}})
    assert "50.0 → 75.0 (+25.0)" in out


def test_ref_ends_on_predicted_boundary():
    ref = [seg("Bm", 0, 2), seg("F#", 2, 4)]
    est = [seg("Bm", 0, 2), seg("F#", 2, 4), seg("E", 4, 6)]
    assert evaluate_chords(ref, est)["majmin"] == pytest.approx(1.0)


def test_ref_starts_on_predicted_boundary():
    ref = [seg("F#", 2, 4)]
    est = [seg("Bm", 0, 2), seg("F#", 2, 4)]
    assert evaluate_chords(ref, est)["majmin"] == pytest.approx(1.0)


def test_beats_cropped_to_reference_span():
    from engine.evaluate import evaluate_beats
    est = [0.5 * i for i in range(1, 480)]  # 4 minute, savršeni udarci
    ref = [b for b in est if b <= 30]
    assert evaluate_beats(ref, est) == pytest.approx(1.0)


def test_x_not_scored():
    ref = [seg("X", 0, 2), seg("Bm", 2, 4)]
    est = [seg("C", 0, 2), seg("Bm", 2, 4)]
    assert evaluate_chords(ref, est)["majmin"] == pytest.approx(1.0)


def _write(path, data, bom=False):
    import json
    path.write_text(("﻿" if bom else "") + json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_evaluate_dir_skips_unreviewed(tmp_path):
    from engine.evaluate import evaluate_dir, unreviewed_songs
    gt, pred = tmp_path / "gt", tmp_path / "work"
    gt.mkdir()
    chords = [seg("Bm", 0, 2)]
    _write(gt / "a.json", {"song": "a", "reviewed": True, "chords": chords})
    _write(gt / "b.json", {"song": "b", "chords": chords})
    for song in ("a", "b"):
        (pred / song).mkdir(parents=True)
        _write(pred / song / "analysis.json", {"chords": chords})
    assert set(evaluate_dir(gt, pred)) == {"a", "PROSJEK"}
    assert unreviewed_songs(gt) == ["b"]


def test_read_json_bom(tmp_path):
    from engine.evaluate import read_json
    good, bad = tmp_path / "dobar.json", tmp_path / "pokvaren.json"
    _write(good, {"x": 1}, bom=True)
    bad.write_text("{nije json", encoding="utf-8")
    assert read_json(good) == {"x": 1}
    with pytest.raises(ValueError, match="pokvaren.json"):
        read_json(bad)


def test_read_json_non_utf8_names_file(tmp_path):
    from engine.jsonio import read_json
    f = tmp_path / "pjesma.json"
    f.write_text('{"song": "šuma"}', encoding="cp1250")
    with pytest.raises(ValueError, match="pjesma.json.*UTF-8"):
        read_json(f)
