"""Razdvajanje za gitariste: gitara iz becruily modela, ostalo iz Demucsa na traci bez gitare."""
import sys
from pathlib import Path

import numpy as np
import pytest

from tools.razdvoji import GUITAR_MAIN, assemble, guitar_share, mixes, stem_name


def _a(*v):
    return np.array(v, dtype=np.float32)


def test_stem_name_reads_label_from_separator_file():
    assert stem_name(Path("audio_(Guitar)_becruily_guitar.wav")) == "guitar"
    assert stem_name(Path("x_(Other)_htdemucs_6s.wav")) == "other"
    assert stem_name(Path("bez_gitare.wav")) is None


def test_stem_name_of_chained_separation_is_the_last_label():
    assert stem_name(Path("audio_(Other)_becruily_guitar_(Bass)_htdemucs_6s.wav")) == "bass"


def test_assemble_takes_guitar_from_guitar_model_and_folds_demucs_guitar_into_other():
    rest = {"vocals": _a(1, 1, 1), "drums": _a(2, 2, 2), "bass": _a(3, 3, 3),
            "guitar": _a(0.5, 0.5, 0.5), "piano": _a(4, 4, 4), "other": _a(5, 5, 5)}
    out = assemble(_a(9, 9, 9, 9), rest)
    assert set(out) == {"guitar", "vocals", "drums", "bass", "piano", "other"}
    np.testing.assert_allclose(out["guitar"], [9, 9, 9])          # skraćeno na najkraću traku
    np.testing.assert_allclose(out["other"], [5.5, 5.5, 5.5])     # ostatak gitare iz Demucsa ide u „ostalo“
    np.testing.assert_allclose(out["piano"], [4, 4, 4])


def test_assemble_without_piano_stem():
    rest = {"vocals": _a(1), "drums": _a(2), "bass": _a(3), "other": _a(5)}
    out = assemble(_a(9), rest)
    assert set(out) == {"guitar", "vocals", "drums", "bass", "other"}


def test_mixes_backing_track_and_karaoke():
    stems = {"guitar": _a(.01), "vocals": _a(.02), "drums": _a(.04), "bass": _a(.08), "other": _a(.16)}
    m = mixes(stems)
    np.testing.assert_allclose(m["bez_gitare"], [.30], rtol=1e-6)
    np.testing.assert_allclose(m["bez_vokala"], [.29], rtol=1e-6)


def test_mixes_never_clip():
    stems = {"guitar": _a(0.8), "vocals": _a(0.8), "drums": _a(0.0), "bass": _a(0.0), "other": _a(0.0)}
    assert float(np.abs(mixes(stems)["bez_gitare"]).max()) <= 0.99


def test_guitar_share_is_energy_of_guitar_among_all_stems():
    stems = {"guitar": _a(1, -1), "vocals": _a(2, 2), "bass": _a(1, 1), "drums": _a(0, 0), "other": _a(1, 1)}
    assert abs(guitar_share(stems) - 2 / (2 + 8 + 2 + 0 + 2)) < 1e-9


def test_guitar_share_without_guitar_stem_is_zero():
    assert guitar_share({"vocals": _a(1), "other": _a(1)}) == 0.0


def test_threshold_splits_quiet_and_main_guitar():
    # Bajaga: gitara 1,9 % (Demucs), Smak: 37,5 %; prag je između
    assert 0.019 < GUITAR_MAIN < 0.375


def test_mask_factor_reads_yaml_with_python_tuples():
    pytest.importorskip("yaml")  # yaml je samo u .venv-sep; tamo: .venv-sep\Scripts\python -m pytest tests/test_razdvoji.py
    from tools.razdvoji import mask_factor
    text = "model:\n  freqs_per_bands: !!python/tuple\n  - 2\n  - 4\n  mlp_expansion_factor: 1\n"
    assert mask_factor(text) == 1
    assert mask_factor("model:\n  dim: 384\n") == 4


# --- napredak i nedovršeni koraci (bez PyTorcha: lažni separator) ---
import json

import soundfile as sf

from tools import razdvoji


class _FakeSep:
    """Upiše trake kao audio-separator; gitara glasna ili tiha po potrebi."""
    calls: list = []

    def __init__(self, out, local, loud_guitar):
        self.out, self.local, self.loud = out, local, loud_guitar

    def separate(self, src):
        _FakeSep.calls.append((self.out.name, self.local))
        ckpt = self.local[0] if self.local else None
        names = {razdvoji.KARAOKE_CKPT: ("Vocals", "Instrumental"),
                 getattr(razdvoji, "SW_CKPT", None): ("bass", "drums", "other", "vocals", "guitar", "piano")}.get(
            ckpt, ("Guitar", "Other") if self.local else ("Vocals", "Bass", "Drums", "Guitar", "Piano", "Other"))
        for n in names:
            amp = {"Guitar": 0.5 if self.loud else 0.005, "Vocals": 0.05 if ckpt is None else 0.03,
                   "piano": 0.02}.get(n, 0.05)
            sf.write(str(self.out / f"audio_({n})_x.wav"), np.full(100, amp, dtype=np.float32), 8000)


@pytest.fixture
def fake_sep(monkeypatch, tmp_path):
    _FakeSep.calls = []
    state = {"loud": False}
    monkeypatch.setattr(razdvoji, "_separator",
                        lambda out, local=None, params=None: _FakeSep(out, local, state["loud"]))
    models = tmp_path / "models"
    models.mkdir()
    for n in (razdvoji.GUITAR_CKPT, razdvoji.GUITAR_YAML, razdvoji.KARAOKE_CKPT, razdvoji.KARAOKE_YAML,
              getattr(razdvoji, "SW_CKPT", "sw.ckpt"), getattr(razdvoji, "SW_YAML", "sw.yaml")):
        (models / n).write_text("x", encoding="utf-8")
    monkeypatch.setattr(razdvoji, "MODELS", models)
    state["models"] = models
    return state


def _song(tmp_path):
    (tmp_path / "training" / "P").mkdir(parents=True)
    sf.write(str(tmp_path / "training" / "P" / "audio.wav"), np.zeros(100, dtype=np.float32), 8000)
    return tmp_path / "training", tmp_path / "work"


def test_unfinished_step_is_redone(tmp_path, fake_sep):
    out = tmp_path / "sep" / "demucs6s"
    out.mkdir(parents=True)
    sf.write(str(out / "audio_(Vocals)_x.wav"), np.zeros(10, dtype=np.float32), 8000)
    (out / razdvoji.MARKER).write_text("", encoding="utf-8")
    files = razdvoji._run(out, tmp_path / "a.wav")
    assert _FakeSep.calls == [("demucs6s", None)]
    assert not (out / razdvoji.MARKER).exists() and set(files) == {"vocals", "bass", "drums", "guitar", "piano", "other"}


def test_finished_step_is_reused(tmp_path, fake_sep):
    out = tmp_path / "sep" / "demucs6s"
    out.mkdir(parents=True)
    sf.write(str(out / "audio_(Vocals)_x.wav"), np.zeros(10, dtype=np.float32), 8000)
    assert set(razdvoji._run(out, tmp_path / "a.wav")) == {"vocals"} and _FakeSep.calls == []


def test_marker_stays_when_separation_fails(tmp_path, monkeypatch):
    class Boom:
        def separate(self, src):
            raise RuntimeError("pad")
    monkeypatch.setattr(razdvoji, "_separator", lambda out, local=None, params=None: Boom())
    out = tmp_path / "sep" / "demucs6s"
    with pytest.raises(RuntimeError):
        razdvoji._run(out, tmp_path / "a.wav")
    assert (out / razdvoji.MARKER).exists()


@pytest.mark.parametrize("loud,steps", [
    (False, ["demucs6s", "spremanje"]),
    (True, ["demucs6s", "becruily_guitar", "becruily_demucs6s", "spremanje"]),
])
def test_progress_steps_in_order(tmp_path, fake_sep, loud, steps):
    fake_sep["loud"] = loud
    training, work = _song(tmp_path)
    rec = []
    out, info = razdvoji.separate_song("P", training, work, progress=lambda k, g: rec.append((k, g)))
    assert rec == [x for k in steps for x in ((k, 0.0), (k, 1.0))]
    assert (out / "info.json").exists() and not (out / razdvoji.MARKER).exists()
    assert info["guitar_model"] == ("becruily" if loud else "htdemucs_6s")


def test_cli_progress_prints_json_lines(tmp_path, fake_sep, capsys):
    training, work = _song(tmp_path)
    assert razdvoji.main(["P", "--training", str(training), "--work", str(work), "--progress"]) == 0
    lines = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("{")]
    assert lines and all(set(json.loads(ln)) == {"korak", "gotovo"} for ln in lines)


def test_cli_error_goes_to_stderr_last_line(tmp_path, capsys):
    # Program za računar na kartici posla pokazuje zadnji red stderr-a: greška mora biti tamo, ne napredak.
    rc = razdvoji.main(["Nema - Pjesme", "--training", str(tmp_path / "training"), "--work", str(tmp_path / "work"), "--progress"])
    err = capsys.readouterr().err.strip().splitlines()
    assert rc == 1
    assert err and err[-1].startswith("Nema - Pjesme | GREŠKA:")


def test_without_guitar_model_main_guitar_comes_from_demucs(tmp_path, fake_sep):
    # Korisnička verzija nema becruily (nema licencu): gitara iz Demucsa, uz zabilješku u info.json.
    fake_sep["loud"] = True
    (fake_sep["models"] / razdvoji.GUITAR_CKPT).unlink()
    training, work = _song(tmp_path)
    out, info = razdvoji.separate_song("P", training, work)
    assert info["guitar_model"] == "htdemucs_6s" and info["becruily"] == "nema modela"
    assert _FakeSep.calls == [("demucs6s", None)]


def test_cli_models_dir_option(tmp_path, fake_sep, monkeypatch):
    other = tmp_path / "drugi_modeli"
    other.mkdir()
    monkeypatch.setattr(razdvoji, "MODELS", razdvoji.MODELS)
    training, work = _song(tmp_path)
    fake_sep["loud"] = True
    assert razdvoji.main(["P", "--training", str(training), "--work", str(work), "--models", str(other)]) == 0
    assert razdvoji.MODELS == other
    info = json.loads((work / "P" / razdvoji.OUT_DIR / "info.json").read_text(encoding="utf-8"))
    assert info["guitar_model"] == "htdemucs_6s"  # u drugom folderu nema becruilyja


def test_new_separation_removes_stale_guitar_outputs(tmp_path, fake_sep):
    training, work = _song(tmp_path)
    stems = work / "P" / razdvoji.OUT_DIR
    stems.mkdir(parents=True)
    for n in ("guitar_a", "guitar_b"):
        sf.write(str(stems / f"{n}.wav"), np.zeros(10, dtype=np.float32), 8000)
    (work / "P" / "note_gitare.json").write_text("{}", encoding="utf-8")
    razdvoji.separate_song("P", training, work)
    assert not (stems / "guitar_a.wav").exists() and not (stems / "guitar_b.wav").exists()
    assert not (work / "P" / "note_gitare.json").exists()


# --- faza 11 C: glavni i prateći vokal (karaoke), SW klavir ---

def test_split_vocals_back_is_rest_and_sum_is_vocals():
    voc = np.random.default_rng(0).normal(size=(1000, 2)).astype("float32")
    out = razdvoji.split_vocals(voc, voc[:990] * 0.5)
    assert out["vocals_lead"].shape == voc.shape and out["vocals_back"].shape == voc.shape
    np.testing.assert_allclose(out["vocals_lead"] + out["vocals_back"], voc, atol=1e-6)
    np.testing.assert_allclose(out["vocals_lead"][990:], 0)


def test_add_step_karaoke_writes_lead_back_and_info(tmp_path, fake_sep):
    training, work = _song(tmp_path)
    out, _ = razdvoji.separate_song("P", training, work)
    before = (out / "vocals.wav").read_bytes()
    rec = []
    info = razdvoji.add_step("P", training, work, "karaoke", progress=lambda k, g: rec.append(k))
    assert info["vokali"] == "anvuew"
    assert json.loads((out / "info.json").read_text(encoding="utf-8"))["vokali"] == "anvuew"
    lead, _ = sf.read(str(out / "vocals_lead.wav"), dtype="float32")
    back, _ = sf.read(str(out / "vocals_back.wav"), dtype="float32")
    voc, _ = sf.read(str(out / "vocals.wav"), dtype="float32")
    np.testing.assert_allclose(lead + back, voc, atol=1e-4)
    assert (out / "vocals.wav").read_bytes() == before
    assert (work / "P" / "sep" / "karaoke_anvuew").is_dir() and not (out / razdvoji.MARKER).exists()
    assert rec == ["karaoke", "karaoke", "spremanje", "spremanje"]
    assert _FakeSep.calls[-1] == ("karaoke_anvuew", (razdvoji.KARAOKE_CKPT, razdvoji.KARAOKE_YAML))


def test_add_step_without_stems_is_an_error(tmp_path, fake_sep, capsys):
    training, work = _song(tmp_path)
    rc = razdvoji.main(["P", "--training", str(training), "--work", str(work), "--samo", "karaoke"])
    assert rc == 1 and "razdvoji trake" in capsys.readouterr().err.lower()
    assert not (work / "P" / razdvoji.OUT_DIR / "vocals_lead.wav").exists()


def test_add_step_without_karaoke_model_is_an_error(tmp_path, fake_sep, capsys):
    training, work = _song(tmp_path)
    razdvoji.separate_song("P", training, work)
    (fake_sep["models"] / razdvoji.KARAOKE_CKPT).unlink()
    assert not razdvoji.has_karaoke_model()
    rc = razdvoji.main(["P", "--training", str(training), "--work", str(work), "--samo", "karaoke"])
    assert rc == 1 and "model" in capsys.readouterr().err.lower()


def test_cli_samo_karaoke_progress(tmp_path, fake_sep, capsys):
    training, work = _song(tmp_path)
    razdvoji.separate_song("P", training, work)
    capsys.readouterr()
    assert razdvoji.main(["P", "--training", str(training), "--work", str(work), "--samo", "karaoke", "--progress"]) == 0
    steps = [json.loads(ln)["korak"] for ln in capsys.readouterr().out.splitlines() if ln.startswith("{")]
    assert steps == ["karaoke", "karaoke", "spremanje", "spremanje"]


def test_swap_piano_keeps_sum():
    o, p, s = (np.full((10, 2), v, "float32") for v in (0.3, 0.1, 0.25))
    out = razdvoji.swap_piano(o, p, s[:8])
    assert out["piano"].shape == o.shape and out["other"].shape == o.shape
    np.testing.assert_allclose(out["piano"] + out["other"], o + p, atol=1e-6)


def _sum_tracks(out):
    skip = {"bez_gitare", "bez_vokala", "vocals_lead", "vocals_back", "guitar_a", "guitar_b"}
    return sum(sf.read(str(f), dtype="float32")[0] for f in out.glob("*.wav") if f.stem not in skip)


def test_add_step_klavir_replaces_piano_and_other(tmp_path, fake_sep):
    training, work = _song(tmp_path)
    out, _ = razdvoji.separate_song("P", training, work)
    total = _sum_tracks(out)
    info = razdvoji.add_step("P", training, work, "klavir")
    assert info["klavir"] == "sw"
    piano, _ = sf.read(str(out / "piano.wav"), dtype="float32")
    np.testing.assert_allclose(piano, 0.03, atol=1e-4)  # SW klavir iz _FakeSep (0,02), jačina 1,5 (gornja granica)
    np.testing.assert_allclose(_sum_tracks(out), total, atol=1e-4)
    assert _FakeSep.calls[-1] == ("sw", (razdvoji.SW_CKPT, razdvoji.SW_YAML))


def test_add_step_klavir_twice_does_not_subtract_again(tmp_path, fake_sep):
    training, work = _song(tmp_path)
    out, _ = razdvoji.separate_song("P", training, work)
    total = _sum_tracks(out)
    razdvoji.add_step("P", training, work, "klavir")
    razdvoji.add_step("P", training, work, "klavir")
    np.testing.assert_allclose(_sum_tracks(out), total, atol=1e-4)


def test_reseparation_keeps_sw_piano_and_lead_vocal_from_cache(tmp_path, fake_sep):
    training, work = _song(tmp_path)
    out, _ = razdvoji.separate_song("P", training, work)
    razdvoji.add_step("P", training, work, "karaoke")
    razdvoji.add_step("P", training, work, "klavir")
    _FakeSep.calls = []
    out, info = razdvoji.separate_song("P", training, work)
    assert info["vokali"] == "anvuew" and info["klavir"] == "sw"
    assert (out / "vocals_lead.wav").is_file() and (out / "vocals_back.wav").is_file()
    np.testing.assert_allclose(sf.read(str(out / "piano.wav"), dtype="float32")[0], 0.03, atol=1e-4)
    assert _FakeSep.calls == []  # sve iz keša
    bez_vokala, _ = sf.read(str(out / "bez_vokala.wav"), dtype="float32")
    voc, _ = sf.read(str(out / "vocals.wav"), dtype="float32")
    np.testing.assert_allclose(bez_vokala + voc, _sum_tracks(out), atol=1e-4)  # vocals_lead/back se ne sabiraju


def test_reseparation_without_cache_drops_lead_vocal(tmp_path, fake_sep):
    import shutil
    training, work = _song(tmp_path)
    out, _ = razdvoji.separate_song("P", training, work)
    razdvoji.add_step("P", training, work, "karaoke")
    shutil.rmtree(work / "P" / "sep" / "karaoke_anvuew")
    out, info = razdvoji.separate_song("P", training, work)
    assert "vokali" not in info and not (out / "vocals_lead.wav").exists() and not (out / "vocals_back.wav").exists()


def test_no_normalize_is_accepted_by_audio_separator():
    # audio-separator 0.49 odbija normalization_threshold izvan (0, 1]; 1.0 skalira samo izlaz iznad vrha 1,0
    assert 0 < razdvoji.NO_NORMALIZE <= 1


def test_split_vocals_matches_lead_level_to_normalized_vocals():
    # Demucs vokal je spremljen spušten (vrh 0,9), karaoke izlaz nije: glavni se svede na jačinu vokala
    rng = np.random.default_rng(1)
    lead, back = rng.normal(size=(4000, 2)).astype("float32"), 0.3 * rng.normal(size=(4000, 2)).astype("float32")
    out = razdvoji.split_vocals(0.8 * (lead + back), lead)
    np.testing.assert_allclose(out["vocals_back"], 0.8 * back, atol=0.03)
    np.testing.assert_allclose(out["vocals_lead"] + out["vocals_back"], 0.8 * (lead + back), atol=1e-5)


def test_swap_piano_matches_sw_level():
    rng = np.random.default_rng(2)
    piano, rest = rng.normal(size=(4000, 2)).astype("float32"), rng.normal(size=(4000, 2)).astype("float32")
    out = razdvoji.swap_piano(0.9 * rest + 0.6 * piano, 0.3 * piano, piano)  # Demucs dio klavira je u ostalo
    np.testing.assert_allclose(out["other"], 0.9 * rest, atol=0.05)
    np.testing.assert_allclose(out["piano"] + out["other"], 0.9 * rest + 0.9 * piano, atol=1e-5)


def test_level_gain_is_clamped():
    a = np.ones((100, 2), "float32")
    assert razdvoji.level_gain(10 * a, a) == 1.5 and razdvoji.level_gain(0 * a, a) == 0.5
    assert razdvoji.level_gain(a, 0 * a) == 1.0  # tišina: bez promjene


def test_bez_becruilyja_preskace_model_i_biljezi(tmp_path, fake_sep):
    # Brza i Srednja analiza (nivoi analize): glavna gitara ostaje iz Demucsa, uz zabilješku u info.json.
    fake_sep["loud"] = True
    training, work = _song(tmp_path)
    rec = []
    out, info = razdvoji.separate_song("P", training, work, progress=lambda k, g: rec.append(k), becruily=False)
    assert sorted(set(rec)) == ["demucs6s", "spremanje"]
    assert info["guitar_model"] == "htdemucs_6s" and info["becruily"] == "preskočeno"


def test_cli_bez_becruilyja(tmp_path, fake_sep):
    fake_sep["loud"] = True
    training, work = _song(tmp_path)
    assert razdvoji.main(["P", "--training", str(training), "--work", str(work), "--bez-becruily"]) == 0
    info = json.loads((work / "P" / razdvoji.OUT_DIR / "info.json").read_text(encoding="utf-8"))
    assert info["becruily"] == "preskočeno"


def test_separator_pise_preko_soundfilea_bez_ffmpega(tmp_path, monkeypatch):
    """Korisnička instalacija nema ffmpeg: trake piše soundfile, a mp3 ulaz (MPEG_LAYER_III) daje PCM_16 WAV."""
    import types

    written = []

    class Inst:
        input_subtype = "MPEG_LAYER_III"

        def write_audio_soundfile(self, path, source):
            written.append(self.input_subtype)

    class FakeSeparator:
        def __init__(self, **kw):
            self.kw = kw
            self.check_ffmpeg_installed()

        def check_ffmpeg_installed(self):
            raise FileNotFoundError("ffmpeg")

        def load_model(self, name):
            self.model_instance = Inst()

    mod = types.ModuleType("audio_separator.separator")
    mod.Separator = FakeSeparator
    monkeypatch.setitem(sys.modules, "audio_separator", types.ModuleType("audio_separator"))
    monkeypatch.setitem(sys.modules, "audio_separator.separator", mod)
    sep = razdvoji._separator(tmp_path)
    assert sep.kw["use_soundfile"] is True
    sep.model_instance.write_audio_soundfile(tmp_path / "a.wav", None)
    sep.model_instance.input_subtype = "PCM_24"
    sep.model_instance.write_audio_soundfile(tmp_path / "b.wav", None)
    assert written == ["PCM_16", "PCM_24"]
