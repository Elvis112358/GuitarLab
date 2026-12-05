import json

from tools.uporedi_verzije import compare_versions, format_versions, main, song_refs


def _setup(tmp_path, synth_stems, reviewed=True):
    stems, truth = synth_stems
    gt = tmp_path / "gt"
    gt.mkdir()
    (gt / "work.json").write_text(json.dumps({"song": "work", "reviewed": reviewed, "chords": truth}), encoding="utf-8")
    return gt, stems.parent.parent  # pjesma "work": <work>/work/stems


def test_song_refs_skips_unreviewed(tmp_path, synth_stems):
    gt, _ = _setup(tmp_path, synth_stems, reviewed=False)
    assert song_refs(gt) == []
    assert [s for s, _ in song_refs(gt, include_unreviewed=True)] == ["work"]


def test_compare_versions_measures_each_version(tmp_path, synth_stems):
    gt, work = _setup(tmp_path, synth_stems)
    res, ests = compare_versions(song_refs(gt), work, ["v1", "v2"])
    assert set(ests) == {"v1", "v2"}
    assert set(res) == {"v1", "v2"}
    assert res["v2"]["work"]["majmin"] >= 0.9
    table = format_versions(res)
    assert "work" in table and "v1" in table and "v2" in table


def test_cli_prints_table(tmp_path, synth_stems, capsys):
    gt, work = _setup(tmp_path, synth_stems)
    assert main(["v1", "v2", "--gt", str(gt), "--work", str(work)]) == 0
    out = capsys.readouterr().out
    assert "v1" in out and "PROSJEK" in out


def test_cli_unknown_version(tmp_path, synth_stems, capsys):
    gt, work = _setup(tmp_path, synth_stems)
    assert main(["v99", "--gt", str(gt), "--work", str(work)]) == 1
    assert "v99" in capsys.readouterr().err
