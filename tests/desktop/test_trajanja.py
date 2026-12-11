"""Izmjerene brzine koraka i procjena trajanja analize (nivoi analize)."""
import json

import numpy as np
import soundfile as sf

from desktop.library import resolve
from desktop.trajanja import Brzine, duzina_pjesme
from tests.desktop.conftest import SMAK, make_library


def test_pocetne_bez_fajla(tmp_path):
    assert Brzine(tmp_path / "t.json").get("akordi") == 0.5
    assert Brzine(tmp_path / "t.json").get("nepoznat") == 1.0


def test_zabiljezi_prosjek_i_trajno(tmp_path):
    b = Brzine(tmp_path / "t.json")
    b.zabiljezi("akordi", 240, 240)
    assert b.get("akordi") == 0.75
    assert Brzine(tmp_path / "t.json").get("akordi") == 0.75


def test_zabiljezi_ignorise_losu_duzinu(tmp_path):
    b = Brzine(tmp_path / "t.json")
    b.zabiljezi("akordi", 240, 0)
    b.zabiljezi("akordi", -1, 100)
    assert b.get("akordi") == 0.5 and not (tmp_path / "t.json").exists()


def test_pokvaren_fajl_daje_pocetne(tmp_path):
    f = tmp_path / "t.json"
    f.write_text("{nije json", encoding="utf-8")
    b = Brzine(f)
    assert b.get("akordi") == 0.5
    b.zabiljezi("akordi", 100, 100)
    assert json.loads(f.read_text(encoding="utf-8"))["akordi"] == 0.75


def test_procjena_zbir(tmp_path):
    assert Brzine(tmp_path / "t.json").procjena(["razdvajanje", "akordi"], 100) == 200


def test_procjena_bez_duzine(tmp_path):
    assert Brzine(tmp_path / "t.json").procjena(["akordi"], None) is None


def test_duzina_iz_analize_pa_audija(tmp_path):
    s = make_library(tmp_path)
    ref = resolve(s, f"training:{SMAK}")
    sf.write(str(ref.dir / "audio.wav"), np.zeros(8000, dtype=np.float32), 8000)
    assert duzina_pjesme(ref) == 1.0
    ref.work_dir.mkdir(parents=True, exist_ok=True)
    (ref.work_dir / "analysis.json").write_text(json.dumps({"duration": 12.5}), encoding="utf-8")
    assert duzina_pjesme(ref) == 12.5
    (ref.work_dir / "analysis.json").unlink()
    (ref.dir / "audio.wav").write_bytes(b"nije audio")
    assert duzina_pjesme(ref) is None
