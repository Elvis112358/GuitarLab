"""Alat tools/note_gitare.py: basic-pitch na gitarskoj traci → work/<pjesma>/note_gitare.json."""
import builtins
import json

from tests.desktop.conftest import write_wav
from tools import note_gitare
from tools.note_gitare import guitar_path, main

SONG = "Izvođač - Pjesma"


def test_guitar_path_prefers_model_stems(tmp_path):
    assert guitar_path(tmp_path) is None
    write_wav(tmp_path / "stems" / "guitar.wav", seconds=0.1)
    assert guitar_path(tmp_path) == tmp_path / "stems" / "guitar.wav"
    write_wav(tmp_path / "stems_model" / "guitar.wav", seconds=0.1)
    assert guitar_path(tmp_path) == tmp_path / "stems_model" / "guitar.wav"


def _args(tmp_path, *extra):
    return [SONG, "--training", str(tmp_path / "training"), "--work", str(tmp_path / "work"), *extra]


def test_main_without_guitar_stem_exits_zero(tmp_path, capsys):
    assert main(_args(tmp_path)) == 0
    assert "Nema gitarske trake" in capsys.readouterr().out
    assert not (tmp_path / "work" / SONG / "note_gitare.json").exists()


def test_main_writes_json(tmp_path, monkeypatch, capsys):
    write_wav(tmp_path / "work" / SONG / "stems_model" / "guitar.wav", seconds=0.1)
    seen = {}

    def fake(wav, p):
        seen["wav"], seen["p"] = wav, p
        return [{"s": 0.5, "e": 0.9, "p": 66, "a": 0.4}, {"s": 0.1, "e": 0.4, "p": 64, "a": 0.6}]

    monkeypatch.setattr(note_gitare, "transcribe", fake)
    cfg = tmp_path / "cfg.json"
    cfg.write_text(json.dumps({"guitar": {"onset_threshold": 0.6}}), encoding="utf-8")
    assert main(_args(tmp_path, "--config", str(cfg), "--progress")) == 0
    out = json.loads((tmp_path / "work" / SONG / "note_gitare.json").read_text(encoding="utf-8"))
    assert out["alat"] == "basic-pitch" and out["model"] == "onnx"
    assert out["mapa"] == "stems_model"
    assert out["params"]["onset_threshold"] == 0.6 and seen["p"].onset_threshold == 0.6
    assert out["trake"] == {"guitar": [[0.1, 0.4, 64, 0.6], [0.5, 0.9, 66, 0.4]]}  # sortirano po početku
    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines() if x.startswith("{")]
    assert lines[0] == {"korak": "gitara", "gotovo": 0.0} and lines[-1] == {"korak": "gitara", "gotovo": 1.0}


def test_main_without_basic_pitch_exits_3(tmp_path, monkeypatch, capsys):
    write_wav(tmp_path / "work" / SONG / "stems" / "guitar.wav", seconds=0.1)
    real = builtins.__import__

    def no_bp(name, *a, **kw):
        if name.startswith("basic_pitch"):
            raise ImportError("nema")
        return real(name, *a, **kw)

    monkeypatch.setattr(builtins, "__import__", no_bp)
    assert main(_args(tmp_path)) == 3
    assert "basic-pitch nije instaliran" in capsys.readouterr().err


def test_main_writes_all_guitar_tracks(tmp_path, monkeypatch, capsys):
    for n in ("guitar", "guitar_a", "guitar_b"):
        write_wav(tmp_path / "work" / SONG / "stems_model" / f"{n}.wav", seconds=0.1)
    seen = []

    def fake(wav, p):
        seen.append(wav.name)
        return [{"s": 0.1, "e": 0.4, "p": 60 + len(seen), "a": 0.5}]

    monkeypatch.setattr(note_gitare, "transcribe", fake)
    assert main(_args(tmp_path, "--progress")) == 0
    out = json.loads((tmp_path / "work" / SONG / "note_gitare.json").read_text(encoding="utf-8"))
    assert seen == ["guitar.wav", "guitar_a.wav", "guitar_b.wav"]
    assert out["trake"] == {"guitar": [[0.1, 0.4, 61, 0.5]], "guitar_a": [[0.1, 0.4, 62, 0.5]],
                            "guitar_b": [[0.1, 0.4, 63, 0.5]]}
    gotovo = [json.loads(x)["gotovo"] for x in capsys.readouterr().out.splitlines() if x.startswith("{")]
    assert gotovo == sorted(gotovo) and gotovo[-1] == 1.0


def test_old_notes_removed_before_transcription(tmp_path, monkeypatch, capsys):
    write_wav(tmp_path / "work" / SONG / "stems_model" / "guitar.wav", seconds=0.1)
    old = tmp_path / "work" / SONG / "note_gitare.json"
    old.write_text('{"notes": [[0, 1, 60, 1]]}', encoding="utf-8")

    def boom(wav, p):
        raise RuntimeError("basic-pitch pao")

    monkeypatch.setattr(note_gitare, "transcribe", boom)
    try:
        main(_args(tmp_path))
    except RuntimeError:
        pass
    assert not old.exists()  # stare note pripadaju staroj traci; analiza ih ne smije uzeti
