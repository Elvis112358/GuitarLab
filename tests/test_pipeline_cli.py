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
    assert set(res) - set(golden) == {"lead", "nesigurno"}  # novo u fazi 11 B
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
    lead = res["lead"]
    assert [n["p"] for n in lead] == [59, 64, 76]  # 88 je iznad 22. praga, ispada
    assert all({"str", "fret", "c"} <= set(n) for n in lead)
    assert {n["str"] for n in lead[:2]} != {lead[0]["str"]}  # istovremene note na različitim žicama
    assert lead[1]["c"] == 1.0 and lead[0]["c"] < 1.0
    assert res["nesigurno"] == {"vokal": 0.5, "lead": 0.5}


def test_analyze_stems_without_guitar_notes(synth_stems):
    res = analyze_stems(synth_stems[0], AnalysisConfig())
    assert res["lead"] == []


def test_vocal_notes_have_confidence(synth_stems):
    res = analyze_stems(synth_stems[0], AnalysisConfig())
    assert res["notes"] and all(0 <= n["c"] <= 1 for n in res["notes"])
    assert all("c" not in n for n in res["bass"])
