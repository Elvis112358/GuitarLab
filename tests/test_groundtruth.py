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


def test_kandidat_nosi_sigurnost(candidate):
    _, _, cand = candidate
    assert all("conf" in c for c in cand["chords"])
    assert all(isinstance(c["conf"], float) for c in cand["chords"] if c["c"] not in ("X", "N"))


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


def test_sections_follow_moved_chords(candidate):
    p, _, cand = candidate
    data = _confirm_all(cand)
    first_of_second = next(i for i, c in enumerate(data["chords"]) if c.get("sec") == 1)
    data["chords"][first_of_second - 1]["e"] = data["chords"][first_of_second]["s"] = 7.5
    saved = json.loads(save_ground_truth(data, p, confirm=False).read_text(encoding="utf-8"))
    assert [s["name"] for s in saved["sections"]] == ["Strofa 1", "Strofa 2"]
    assert saved["sections"][0]["e"] == 7.5 and saved["sections"][1]["s"] == 7.5
    draft = load_draft(SONG, p)
    assert [c["sec"] for c in draft["chords"] if c["c"] != "X"] == [0, 0, 0, 0, 1, 1, 1, 1]


def test_coverage_warning_rule():
    from tools.groundtruth import coverage_warning
    rec = [{"c": c, "s": i * 2.0, "e": i * 2.0 + 2.0} for i, c in enumerate(["D", "A", "Bm", "G"] * 28)]
    w = coverage_warning(74, rec)
    assert w and "74" in w and "112" in w
    assert coverage_warning(100, rec) is None


def test_coverage_counts_only_real_changes():
    from tools.groundtruth import coverage_warning
    rec = [{"c": "D", "s": 0.0, "e": 2.0}, {"c": "A", "s": 2.0, "e": 2.2}, {"c": "D", "s": 2.2, "e": 4.0},
           {"c": "D", "s": 4.0, "e": 6.0}, {"c": "N", "s": 6.0, "e": 9.0}, {"c": "G", "s": 9.0, "e": 11.0}]
    assert coverage_warning(2, rec) is None  # D (bljesak A, pa opet D), N se ne broji, G = 2 promjene


def test_candidate_warns_when_chart_covers_part_of_song(tmp_path):
    p, _ = make_song(tmp_path)
    stems = p.work / SONG / "stems"
    import shutil
    shutil.rmtree(stems)
    make_stems(stems, seconds=48.0)
    cand = build_candidate(SONG, p, AnalysisConfig())
    assert any("fale ponavljanja" in w for w in cand["warnings"])


def test_candidate_full_chart_has_no_coverage_warning(candidate):
    _, _, cand = candidate
    assert not any("fale ponavljanja" in w for w in cand["warnings"])


def test_reload_keeps_work_when_only_lyrics_change(candidate):
    from tools.groundtruth import reload_chart
    p, _, cand = candidate
    old = _confirm_all(cand)
    old["chords"][1]["s"] = old["chords"][0]["e"] = round(old["chords"][1]["s"] + 0.25, 3)
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    try:
        chart.write_text(before.replace("prvi red teksta", "novi stih"), encoding="utf-8")
        data, summary = reload_chart(old, SONG, p, AnalysisConfig())
    finally:
        chart.write_text(before, encoding="utf-8")
    assert summary is not None and summary["dodano"] == summary["izbrisano"] == 0
    assert [(c["c"], c["s"], c["e"], c["confirmed"]) for c in data["chords"]] == \
           [(c["c"], c["s"], c["e"], c["confirmed"]) for c in old["chords"]]
    assert any(l["lyric"] == "novi stih" for sec in data["lines"] for l in sec["lines"])
    assert old["chords"][0]["e"] == data["chords"][0]["e"]  # stari podaci nisu dirani


def test_reload_merges_an_added_chord(candidate):
    from tools.groundtruth import reload_chart
    p, _, cand = candidate
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    try:
        chart.write_text(before + "\n[Kraj]\nBm\n", encoding="utf-8")
        data, summary = reload_chart(_confirm_all(cand), SONG, p, AnalysisConfig())
    finally:
        chart.write_text(before, encoding="utf-8")
    assert summary["dodano"] == 1
    new = [c for c in data["chords"] if not c["confirmed"]]
    assert [c["c"] for c in new] == ["Bm"] and new[0]["flag"]


def test_reload_realigns_when_text_is_entirely_different(candidate):
    from tools.groundtruth import reload_chart
    p, _, cand = candidate
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    try:
        chart.write_text("[S]\nC Eb Ab\n", encoding="utf-8")
        data, summary = reload_chart(_confirm_all(cand), SONG, p, AnalysisConfig())
    finally:
        chart.write_text(before, encoding="utf-8")
    assert summary is None
    assert all(c["confirmed"] is False for c in data["chords"])


def _delete(data, i):
    """Kao GL.deleteChord na stranici: vrijeme izbrisanog dobija prethodni akord."""
    data["chords"][i - 1]["e"] = data["chords"][i]["e"]
    del data["chords"][i]
    data["deleted"] = data.get("deleted", 0) + 1
    return data


def test_draft_with_deleted_chord_keeps_sections(tmp_path):
    p, _ = make_song(tmp_path)
    data = _confirm_all(build_candidate(SONG, p, AnalysisConfig()))
    real = [i for i, c in enumerate(data["chords"]) if c["c"] != "X"]
    secs_before = [c["sec"] for c in data["chords"]]
    data = _delete(data, real[1])
    save_ground_truth(data, p, confirm=False)
    draft = load_draft(SONG, p)
    assert [c["sec"] for c in draft["chords"]] == secs_before[:real[1]] + secs_before[real[1] + 1:]
    assert draft["deleted"] == 1


def test_reload_keeps_work_after_a_deleted_chord(candidate):
    from tools.groundtruth import reload_chart
    p, _, cand = candidate
    real = [i for i, c in enumerate(cand["chords"]) if c["c"] != "X"]
    old = _delete(_confirm_all(cand), real[2])
    data, summary = reload_chart(old, SONG, p, AnalysisConfig())
    assert summary["dodano"] == 0  # izbrisani na stranici se ne vraća iz akordi.txt
    assert [(c["c"], c["s"], c["e"]) for c in data["chords"]] == [(c["c"], c["s"], c["e"]) for c in old["chords"]]


def test_chart_text_for_page_drops_chords_deleted_on_page():
    from tools.groundtruth import chart_text_for_page
    text = "[S]\nBm   F#   E\nprvi stih\n| D | A |\n"
    old = {"transpose": 0, "deleted": 2,
           "chords": [{"c": "Bm", "s": 0, "e": 4, "sec": 0}, {"c": "E", "s": 4, "e": 6, "sec": 0},
                      {"c": "D", "s": 6, "e": 8, "sec": 0}]}
    assert chart_text_for_page(text, old) == "[S]\nBm        E\nprvi stih\n| D |   |\n"
    old["deleted"] = 0  # bez brisanja na stranici: tekst ostaje (npr. akord dodan u fajl)
    assert chart_text_for_page(text, old) == text


def test_apply_chart_text_writes_file_and_archives(tmp_path):
    from tools.groundtruth import apply_chart_text
    p, _ = make_song(tmp_path)
    old = _confirm_all(build_candidate(SONG, p, AnalysisConfig()))
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    new_text = before.replace("prvi red teksta", "dopisan stih")
    data, summary = apply_chart_text(new_text, old, SONG, p, AnalysisConfig())
    assert chart.read_text(encoding="utf-8") == new_text
    assert [f.read_text(encoding="utf-8") for f in (p.training / SONG / ".arhiva").iterdir()] == [before]
    assert summary["zadrzano"] == len([c for c in old["chords"] if c["c"] != "X"])
    assert data["deleted"] == 0
    assert any(l["lyric"] == "dopisan stih" for sec in data["lines"] for l in sec["lines"])


def test_apply_chart_text_rejects_bad_text_and_keeps_file(tmp_path):
    from engine.chart import ChartError
    from tools.groundtruth import apply_chart_text
    p, _ = make_song(tmp_path)
    old = build_candidate(SONG, p, AnalysisConfig())
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    with pytest.raises(ChartError, match="red 2"):
        apply_chart_text("[S]\nBm Fxx\n", old, SONG, p, AnalysisConfig())
    assert chart.read_text(encoding="utf-8") == before


def test_apply_chart_text_strips_unused_slots(tmp_path):
    from tools.chartprep import PLACEHOLDER
    from tools.groundtruth import apply_chart_text
    p, _ = make_song(tmp_path)
    old = _confirm_all(build_candidate(SONG, p, AnalysisConfig()))
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    edited = before.replace("prvi red teksta", PLACEHOLDER).replace("drugi red teksta", "-\ndrugi red teksta")
    data, summary = apply_chart_text(edited, old, SONG, p, AnalysisConfig())
    assert chart.read_text(encoding="utf-8") == before.replace("prvi red teksta\n", "")
    assert not any(l["lyric"] == PLACEHOLDER for sec in data["lines"] for l in sec["lines"])
    assert summary["promijenjeno"] == summary["dodano"] == summary["izbrisano"] == 0


def test_check_chart_text_lists_changes_and_empty_slots(tmp_path):
    from tools.chartprep import PLACEHOLDER
    from tools.groundtruth import check_chart_text, editor_text
    p, _ = make_song(tmp_path)
    old = build_candidate(SONG, p, AnalysisConfig())
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    assert editor_text(old, SONG, p) == before          # sve popunjeno: nema šta pripremiti
    text = before.replace("prvi red teksta", PLACEHOLDER)
    first = before.splitlines()[1].split()[0]
    text = text.replace(first, "F#m", 1)
    res = check_chart_text(text, old)
    assert res["empty"] == [3]
    assert res["changes"] == [{"op": "promijenjen", "c": "F#m", "old": first, "line": 2}]
    assert chart.read_text(encoding="utf-8") == before   # provjera ništa ne upisuje
    bad = check_chart_text("[S]\nBm Fxx\n", old)
    assert bad["line"] == 2 and "Fxx" in bad["error"]


def test_saved_sections_mark_instrumental_parts():
    from tools.groundtruth import sections_from_chords
    chords = [{"c": "D", "s": 0, "e": 2, "sec": 0}, {"c": "A", "s": 2, "e": 4, "sec": 1}]
    out = sections_from_chords(chords, ["Strofa 1", "Solo · Nastavak 1"])
    assert [s["instrumental"] for s in out] == [False, True]


def test_solo_proposal_marks_section_without_writing(tmp_path):
    from tools.groundtruth import solo_proposal
    p, _ = make_song(tmp_path)
    old = build_candidate(SONG, p, AnalysisConfig())
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    text, rep = solo_proposal(old, SONG, p, 1, True)
    assert "[Solo · Strofa 2]" in text and "drugi red teksta" not in text
    assert rep["visak"] == ["drugi red teksta"]
    assert chart.read_text(encoding="utf-8") == before


def test_section_proposal_refuses_when_text_and_track_differ(tmp_path):
    from tools.groundtruth import solo_proposal
    p, _ = make_song(tmp_path)
    old = build_candidate(SONG, p, AnalysisConfig())
    real = [i for i, c in enumerate(old["chords"]) if c["c"] != "X"]
    old["chords"][real[0]]["c"] = "C#m" if old["chords"][real[0]]["c"] != "C#m" else "Dm"
    with pytest.raises(ValueError, match="usklađ"):
        solo_proposal(old, SONG, p, 1, True)


def test_vocal_suggestions_find_section_without_singing(tmp_path):
    from tools.groundtruth import vocal_suggestions
    p, _ = make_song(tmp_path)
    old = build_candidate(SONG, p, AnalysisConfig())
    start2 = next(c["s"] for c in old["chords"] if c.get("sec") == 1)
    path = p.work / SONG / "stems" / "vocals.wav"
    y, sr = sf.read(str(path))
    y = np.random.default_rng(0).normal(0, 0.3, len(y))
    y[int(start2 * sr):] = 0
    sf.write(str(path), y.astype(np.float32), sr)
    assert vocal_suggestions(old, SONG, p, AnalysisConfig()) == [1]


def _real(data):
    return [c for c in data["chords"] if c["c"] != "X"]


def _other_label(old, k):
    real = _real(old)
    near = {real[j]["c"] for j in (k - 1, k, k + 1) if 0 <= j < len(real)}
    return next(lab for lab in ("C#m", "G#", "D#m", "F") if lab not in near)


def test_change_chord_writes_text_key_and_keeps_times(tmp_path):
    from engine.align import transpose_label
    from engine.chart import read_chart
    from tools.groundtruth import change_chord
    p, _ = make_song(tmp_path, chart_text(2))  # tekst je 2 polutona iznad snimka
    old = _confirm_all(build_candidate(SONG, p, AnalysisConfig()))
    old["chords"][next(i for i, c in enumerate(old["chords"]) if c["c"] != "X")]["confirmed"] = False
    k, new = 1, _other_label(old, 1)
    data, summary = change_chord(old, SONG, p, AnalysisConfig(), k, new)
    before, after = _real(old), _real(data)
    assert [c["c"] for c in after] == [c["c"] for c in before[:k]] + [new] + [c["c"] for c in before[k + 1:]]
    assert [(c["s"], c["e"]) for c in after] == [(c["s"], c["e"]) for c in before]
    assert after[k]["confirmed"] is True and after[k]["flag"] is False  # izabrao ga je Elvis
    assert after[0]["confirmed"] is False                              # ostale potvrde se ne diraju
    chart = read_chart(p.training / SONG / "akordi.txt")
    assert chart.chords[k].label == transpose_label(new, -old["transpose"])  # u tonalitetu teksta
    assert len(list((p.training / SONG / ".arhiva").iterdir())) == 1
    assert summary["promijenjeno"] == 1


def test_change_chord_rejects_bad_label_and_index(tmp_path):
    from tools.groundtruth import change_chord
    p, _ = make_song(tmp_path)
    old = build_candidate(SONG, p, AnalysisConfig())
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="Hxx"):
        change_chord(old, SONG, p, AnalysisConfig(), 0, "Hxx")
    with pytest.raises(ValueError, match="akord"):
        change_chord(old, SONG, p, AnalysisConfig(), len(_real(old)), "D")
    assert chart.read_text(encoding="utf-8") == before


def test_transpose_chart_rewrites_text_only(tmp_path):
    from engine.chart import read_chart
    from tools.groundtruth import reload_chart, transpose_chart
    p, truth = make_song(tmp_path, chart_text(2))
    old = build_candidate(SONG, p, AnalysisConfig())
    assert old["transpose"] % 12 == 10  # tekst je 2 polutona iznad snimka
    save_ground_truth(old, p, confirm=False)
    data = transpose_chart(old, SONG, p, 0)  # tekst u tonalitetu snimka
    assert data["transpose"] == 0
    assert [(c["c"], c["s"], c["e"]) for c in data["chords"]] == [(c["c"], c["s"], c["e"]) for c in old["chords"]]
    assert data["lines"] == old["lines"]  # stranica i dalje pokazuje akorde kako se čuju
    assert [c.label for c in read_chart(p.training / SONG / "akordi.txt").chords] == [c["c"] for c in _real(old)]
    saved = json.loads((p.gt / f"{SONG}.json").read_text(encoding="utf-8"))
    assert saved["transpose"] == 0  # spremljeni nacrt ostaje usklađen s tekstom
    assert len(list((p.training / SONG / ".arhiva").iterdir())) == 1
    _, summary = reload_chart(data, SONG, p, AnalysisConfig())
    assert summary["zadrzano"] == len(_real(old)) and summary["promijenjeno"] == 0


def test_transpose_chart_rejects_out_of_range(tmp_path):
    from tools.groundtruth import transpose_chart
    p, _ = make_song(tmp_path)
    with pytest.raises(ValueError, match="polutona"):
        transpose_chart(build_candidate(SONG, p, AnalysisConfig()), SONG, p, 7)


def test_change_chord_with_flat_name_is_confirmed(tmp_path):
    from tools.groundtruth import change_chord
    p, _ = make_song(tmp_path)
    old = build_candidate(SONG, p, AnalysisConfig())
    k = next(j for j, c in enumerate(_real(old)) if "A#" not in {x["c"] for x in _real(old)[max(0, j - 1):j + 2]})
    data, _ = change_chord(old, SONG, p, AnalysisConfig(), k, "Bb")
    c = _real(data)[k]
    assert c["c"] == "A#" and c["confirmed"] is True and c["flag"] is False


def test_change_chord_can_stay_unconfirmed(tmp_path):
    """Usvoji iz zajednice: akord se mijenja, ali ostaje nepotvrđen dok ga Elvis ne potvrdi (spec)."""
    from tools.groundtruth import change_chord
    p, _ = make_song(tmp_path)
    old = build_candidate(SONG, p, AnalysisConfig())
    k = 1
    data, _ = change_chord(old, SONG, p, AnalysisConfig(), k, _other_label(old, k), confirm=False)
    c = _real(data)[k]
    assert c["confirmed"] is False and c["flag"] is True


def test_chords_from_lyrics_osteceni_rijeci_bez_arhive(tmp_path):
    from tools.groundtruth import chords_from_lyrics
    from tools.rijeci import ARHIVA, poruka
    p = Paths(tmp_path / "training", tmp_path / "work", tmp_path / "gt")
    (tmp_path / "training" / "Pjesma").mkdir(parents=True)
    (tmp_path / "training" / "Pjesma" / "audio.mp3").write_bytes(b"")
    (tmp_path / "training" / "Pjesma" / "akordi.txt").write_text("prvi stih\n", encoding="utf-8")
    work = tmp_path / "work" / "Pjesma"
    work.mkdir(parents=True)
    (work / "rijeci.json").write_text("{pola", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="Nema vremena riječi"):
        chords_from_lyrics("Pjesma", p, AnalysisConfig())
    assert any(x.name.startswith("ostecen-") for x in (work / ARHIVA).iterdir())
    assert poruka(work)["vrsta"] == "nema"


# --- trake za nacrt: trake aktivne analize (stems_model), stare DSP trake samo kao rezerva ---
def _model_stems(w, marker=False):
    d = w / "stems_model"
    d.mkdir(parents=True)
    for n in ("vocals", "bass", "drums", "other"):
        (d / f"{n}.wav").write_bytes(b"")
    (d / "info.json").write_text("{}", encoding="utf-8")
    if marker:
        (d / ".nedovrseno").write_text("", encoding="utf-8")


def test_candidate_stems_uzima_model_trake(tmp_path, monkeypatch):
    from engine.config import AnalysisConfig
    from tools import groundtruth

    w = tmp_path / "p"
    _model_stems(w)
    monkeypatch.setattr(groundtruth, "analyze_song", lambda *a: pytest.fail("ne treba DSP"))
    assert groundtruth.candidate_stems(w, tmp_path / "a.mp3", AnalysisConfig()) == w / "stems_model"


def test_candidate_stems_bez_modela_kao_danas(tmp_path, monkeypatch):
    from engine.config import AnalysisConfig
    from tools import groundtruth

    w = tmp_path / "p"
    w.mkdir()
    calls = []
    monkeypatch.setattr(groundtruth, "analyze_song", lambda audio, work, cfg: calls.append(work))
    assert groundtruth.candidate_stems(w, tmp_path / "a.mp3", AnalysisConfig()) == w / "stems"
    assert calls == [w]


def test_candidate_stems_nedovrseno(tmp_path, monkeypatch):
    from engine.config import AnalysisConfig
    from tools import groundtruth

    w = tmp_path / "p"
    _model_stems(w, marker=True)
    (w / "stems").mkdir()
    for n in ("vocals", "bass", "drums", "other"):
        (w / "stems" / f"{n}.wav").write_bytes(b"")
    monkeypatch.setattr(groundtruth, "analyze_song", lambda *a: pytest.fail("stare trake postoje"))
    assert groundtruth.candidate_stems(w, tmp_path / "a.mp3", AnalysisConfig()) == w / "stems"
