import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from engine.config import AnalysisConfig
from engine.pipeline import analyze_stems
from tests.synth import make_stems

ROOT = Path(__file__).resolve().parent.parent


def _run(*args):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, encoding="utf-8")


def test_analyze_stems_matches_golden(synth_stems, golden):
    res = analyze_stems(synth_stems[0], AnalysisConfig())
    engine = res.pop("engine")
    assert set(res) - set(golden) == {"lead", "ritam", "nesigurno"}  # novo u fazi 11 B
    for key in ("key", "contour"):
        assert res[key] == golden[key], key
    # note i bas isti kao zlatni; žica i prag su novi raspored (Viterbi, faza 11 B), a c (sigurnost) je novo polje,
    # zato se porede bez njih
    pos = ("str", "fret", "gp", "c")
    def strip(notes):
        return [{k: v for k, v in n.items() if k not in pos} for n in notes]

    for key in ("notes", "bass"):
        assert strip(res[key]) == strip(golden[key]), key
        assert all("fret" in n for n in res[key]) or not golden[key]
    assert [c["c"] for c in res["chords"]] == [c["c"] for c in golden["chords"]]
    np.testing.assert_allclose([[c["s"], c["e"]] for c in res["chords"]],
                               [[c["s"], c["e"]] for c in golden["chords"]], atol=1e-3)
    np.testing.assert_allclose(res["beats"], golden["beats"], atol=1e-3)
    assert engine["config"]["chords"]["self_transition"] == 0.85


def test_cli_unicode(tmp_path):
    song = "Još uvek seća me"
    truth = make_stems(tmp_path / "work" / song / "stems")
    r = _run("-m", "engine", "analyze-stems", str(tmp_path / "work" / song / "stems"))
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "work" / song / "analysis.json").exists()
    gt = tmp_path / "ground_truth"
    gt.mkdir()
    (gt / f"{song}.json").write_text(json.dumps({"song": song, "reviewed": True, "chords": truth}, ensure_ascii=False), encoding="utf-8")
    r = _run("eval.py", "--gt", str(gt), "--pred", str(tmp_path / "work"))
    assert r.returncode == 0, r.stderr
    assert song in r.stdout
    assert "PROSJEK" in r.stdout


def test_cli_bad_config(tmp_path):
    make_stems(tmp_path / "stems")
    cfg = tmp_path / "cfg.json"
    cfg.write_text('{"chords": {"bass_weigth": 1}}', encoding="utf-8")
    r = _run("-m", "engine", "analyze-stems", str(tmp_path / "stems"), "--config", str(cfg))
    assert r.returncode != 0
    assert "chords.bass_weigth" in r.stderr


def test_analyze_song_mono_dsp_fallback(tmp_path):
    import soundfile as sf
    stems = tmp_path / "synth"
    make_stems(stems)
    mix = sum(sf.read(str(stems / f"{n}.wav"))[0] for n in ("vocals", "bass", "drums", "other"))
    sf.write(str(tmp_path / "pjesma.wav"), mix, 22050)
    r = _run("-m", "engine", "analyze", str(tmp_path / "pjesma.wav"), "--work", str(tmp_path / "work"))
    assert r.returncode == 0, r.stderr
    res = json.loads((tmp_path / "work" / "analysis.json").read_text(encoding="utf-8"))
    assert res["chords"] and res["engine"]["version"]


def test_build_viewer_utf8(tmp_path):
    r = _run("build_viewer.py", str(ROOT / "tests" / "fixtures" / "golden_synth.json"), str(tmp_path / "index.html"))
    assert r.returncode == 0, r.stderr
    assert "Bm" in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_build_viewer_embeds_relative_audio(tmp_path):
    audio = tmp_path / "training" / "Pjesma č" / "audio.mp3"
    audio.parent.mkdir(parents=True)
    audio.write_bytes(b"x")
    out = tmp_path / "work" / "Pjesma č" / "player.html"
    r = _run("build_viewer.py", str(ROOT / "tests" / "fixtures" / "golden_synth.json"), str(out), str(audio))
    assert r.returncode == 0, r.stderr
    html = out.read_text(encoding="utf-8")
    assert 'const AUDIO_SRC="../../training/Pjesma%20%C4%8D/audio.mp3"' in html


def test_build_viewer_without_audio_keeps_file_button(tmp_path):
    r = _run("build_viewer.py", str(ROOT / "tests" / "fixtures" / "golden_synth.json"), str(tmp_path / "index.html"))
    assert r.returncode == 0, r.stderr
    assert 'const AUDIO_SRC="";' in (tmp_path / "index.html").read_text(encoding="utf-8")


def test_analyze_stems_reads_guitar_notes(synth_stems, tmp_path):
    gn = tmp_path / "note_gitare.json"
    gn.write_text(json.dumps({"alat": "basic-pitch", "notes": [[0.5, 0.9, 64, 0.8], [0.5, 0.9, 59, 0.4],
                                                                [1.0, 1.4, 88, 0.9], [2.0, 2.5, 76, 0.6]]}),
                  encoding="utf-8")
    res = analyze_stems(synth_stems[0], AnalysisConfig(), guitar_notes=gn)
    lead = sorted(res["lead"] + res["ritam"], key=lambda n: (n["s"], n["p"]))  # sve note gitare
    assert [n["p"] for n in lead] == [59, 64, 76]  # 88 je iznad 22. praga, ispada
    assert all({"str", "fret", "c"} <= set(n) for n in lead)
    assert {n["str"] for n in lead[:2]} != {lead[0]["str"]}  # istovremene note na različitim žicama
    assert lead[1]["c"] == 1.0 and lead[0]["c"] < 1.0
    assert res["nesigurno"] == {"vokal": 0.4, "lead": 0.5, "ritam": 0.5}


def test_analyze_stems_without_guitar_notes(synth_stems):
    res = analyze_stems(synth_stems[0], AnalysisConfig())
    assert res["lead"] == [] and res["ritam"] == []
    assert "gitare" not in res


def test_analyze_stems_splits_guitar_roles(synth_stems, tmp_path):
    strums = [[k * 0.5 + 0.005 * i, k * 0.5 + 0.45, p, 0.8] for k in range(8) for i, p in enumerate((40, 47, 52, 56))]
    melody = [[0.25 + k * 0.5, 0.45 + k * 0.5, p, 0.8] for k, p in enumerate((71, 73, 74, 76, 78, 76, 74, 73))]
    gn = tmp_path / "note_gitare.json"
    gn.write_text(json.dumps({"alat": "basic-pitch", "notes": strums + melody}), encoding="utf-8")
    res = analyze_stems(synth_stems[0], AnalysisConfig(), guitar_notes=gn)
    assert sorted(n["p"] for n in res["lead"]) == sorted(m[2] for m in melody)
    assert sorted(n["p"] for n in res["ritam"]) == sorted(s[2] for s in strums)
    assert all({"str", "fret", "c"} <= set(n) for n in res["ritam"])
    g = res["gitare"]
    assert g["zadano"] == "note"
    sl = g["izvori"]["note"]["slojevi"]
    assert [(x["id"], x["naziv"], x["uloga"], x["traka"]) for x in sl] == [
        ("lead", "Lead gitara", "lead", "guitar"), ("ritam", "Ritam gitara", "ritam", "guitar")]
    assert sl[0]["notes"] == res["lead"] and sl[1]["notes"] == res["ritam"]


def test_vocal_notes_have_confidence(synth_stems):
    res = analyze_stems(synth_stems[0], AnalysisConfig())
    assert res["notes"] and all(0 <= n["c"] <= 1 for n in res["notes"])
    assert all("c" not in n for n in res["bass"])


def _two_tracks(tmp_path, lead_side="guitar_b"):
    strums = [[k * 0.5 + 0.005 * i, k * 0.5 + 0.45, p, 0.8] for k in range(8) for i, p in enumerate((40, 47, 52, 56))]
    melody = [[0.25 + k * 0.5, 0.45 + k * 0.5, p, 0.8] for k, p in enumerate((71, 73, 74, 76, 78, 76, 74, 73))]
    other = "guitar_a" if lead_side == "guitar_b" else "guitar_b"
    gn = tmp_path / "note_gitare.json"
    gn.write_text(json.dumps({"alat": "basic-pitch", "trake": {"guitar": strums + melody, lead_side: melody,
                                                                 other: strums}}), encoding="utf-8")
    return gn


def test_stereo_source_layers_follow_tracks(synth_stems, tmp_path):
    res = analyze_stems(synth_stems[0], AnalysisConfig(), guitar_notes=_two_tracks(tmp_path))
    g = res["gitare"]
    assert g["zadano"] == "stereo" and set(g["izvori"]) == {"note", "stereo"}
    sl = {x["id"]: x for x in g["izvori"]["stereo"]["slojevi"]}
    assert (sl["lead"]["traka"], sl["lead"]["naziv"], sl["lead"]["uloga"]) == ("guitar_b", "Lead gitara", "lead")
    assert (sl["ritam"]["traka"], sl["ritam"]["naziv"]) == ("guitar_a", "Ritam gitara")
    assert len(sl["ritam"]["notes"]) == 32 and len(sl["lead"]["notes"]) == 8
    assert res["lead"] == sl["lead"]["notes"] and res["ritam"] == sl["ritam"]["notes"]


def test_stereo_same_role_named_by_side(synth_stems, tmp_path):
    strums = [[k * 0.5 + 0.005 * i, k * 0.5 + 0.45, p, 0.8] for k in range(8) for i, p in enumerate((40, 47, 52, 56))]
    gn = tmp_path / "note_gitare.json"
    gn.write_text(json.dumps({"trake": {"guitar": strums, "guitar_a": strums, "guitar_b": strums}}), encoding="utf-8")
    res = analyze_stems(synth_stems[0], AnalysisConfig(), guitar_notes=gn)
    names = sorted(x["naziv"] for x in res["gitare"]["izvori"]["stereo"]["slojevi"])
    assert names == ["Ritam gitara (desno)", "Ritam gitara (lijevo)"]


def test_analyze_stems_melody_uses_lead_vocal(tmp_path, monkeypatch):
    import numpy as np
    import soundfile as sf

    import engine.pipeline as pl
    from tests.synth import make_stems

    make_stems(tmp_path)
    voc, sr = sf.read(str(tmp_path / "vocals.wav"), dtype="float32")
    sf.write(str(tmp_path / "vocals_lead.wav"), np.full_like(voc, 0.25), sr)
    seen = []
    real = pl.pitch_track
    monkeypatch.setattr(pl, "pitch_track", lambda y, s, p: (seen.append(y), real(y, s, p))[1])
    pl.analyze_stems(tmp_path, AnalysisConfig())
    assert np.allclose(seen[0], 0.25, atol=1e-3)  # prvi pyin (Vokal) je na glavnom vokalu


POD_KORACI = ["udarci", "akordi", "melodija", "bas", "gitare", "tonalitet"]


def test_analyze_stems_javlja_pod_korake(synth_stems):
    rec = []
    res = analyze_stems(synth_stems[0], AnalysisConfig(), progress=lambda k, g: rec.append((k, g)))
    assert rec == [(k, 0.0) for k in POD_KORACI]
    plain = analyze_stems(synth_stems[0], AnalysisConfig())
    assert json.dumps(res, sort_keys=True) == json.dumps(plain, sort_keys=True)  # javljanje ne mijenja rezultat


def test_cli_progress_pod_koraci(tmp_path):
    make_stems(tmp_path / "work" / "P" / "stems")
    r = _run("-m", "engine", "analyze-stems", str(tmp_path / "work" / "P" / "stems"), "--progress")
    assert r.returncode == 0, r.stderr
    lines = r.stdout.strip().splitlines()
    assert [json.loads(ln)["korak"] for ln in lines if ln.startswith("{")] == POD_KORACI
    assert lines[-1].endswith("analysis.json")
