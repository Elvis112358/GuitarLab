"""Folder za objavu modela: kopije fajlova + manifest.json koji program prihvata."""
import hashlib
import json

import pytest

from desktop.modeli import parse_manifest
from tools.objavi_modele import DEMUCS_FILES, build, latest_engine


def test_build_writes_files_and_valid_manifest(tmp_path):
    src = tmp_path / "models"
    src.mkdir()
    for n in DEMUCS_FILES:
        (src / n).write_bytes(n.encode() * 10)
    eng = tmp_path / "v4.json"
    eng.write_text('{"chords": {}}', encoding="utf-8")
    out = tmp_path / "objava"
    m = build("https://modeli.example/2026.12.06/", out, "2026.12.06", [src / n for n in DEMUCS_FILES], eng, "0.1.0")
    assert parse_manifest(json.loads((out / "manifest.json").read_text(encoding="utf-8"))) == m
    names = [f["name"] for f in m["files"]]
    assert names == [*DEMUCS_FILES, "v4.json"] and m["engine"] == "v4.json"
    first = m["files"][0]
    assert first["url"] == f"https://modeli.example/2026.12.06/{DEMUCS_FILES[0]}"
    assert first["sha256"] == hashlib.sha256((out / DEMUCS_FILES[0]).read_bytes()).hexdigest()
    assert all(f["dozvola"] == "svi" for f in m["files"])  # becruily se ne objavljuje


def test_build_refuses_becruily(tmp_path):
    ck = tmp_path / "becruily_guitar.ckpt"
    ck.write_bytes(b"x")
    eng = tmp_path / "v4.json"
    eng.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="becruily"):
        build("https://m.example", tmp_path / "o", "1", [ck], eng, "0.1.0")


def test_latest_engine_by_number(tmp_path):
    for n in (1, 2, 10, 9):
        (tmp_path / f"v{n}.json").write_text("{}", encoding="utf-8")
    assert latest_engine(tmp_path).name == "v10.json"


@pytest.mark.parametrize("name", ["bs_roformer_karaoke_anvuew.ckpt", "config_bs_roformer_karaoke_anvuew.yaml",
                                  "BS-Roformer-SW.ckpt", "mvsep_mega_model_bs_roformer_53_stems_v1.ckpt"])
def test_build_refuses_admin_only_models(tmp_path, name):
    ck = tmp_path / name
    ck.write_bytes(b"x")
    eng = tmp_path / "v4.json"
    eng.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="samo admin"):
        build("https://m.example", tmp_path / "o", "1", [ck], eng, "0.1.0")
