"""Objava korisničke verzije na GitHub Releases: koje gh komande, kojim redom, i provjera verzija prije ijedne."""
import hashlib
import json

import pytest

from tools.objavi_program import commands, ensure_kanal

REPO = "Elvis112358/GuitarLab"


def _files(tmp_path, version="0.2.0", program_version=None):
    setup = tmp_path / f"GuitarLab-{version}-setup.exe"
    setup.write_bytes(b"MZ")
    prog = tmp_path / "program.json"
    url = f"https://github.com/{REPO}/releases/download/v{version}/{setup.name}"
    prog.write_text(json.dumps({"verzija": program_version or version, "napomene": "", "windows": {
        "url": url, "sha256": hashlib.sha256(b"MZ").hexdigest(), "size": 2}}), encoding="utf-8")
    return setup, prog


def test_program_only(tmp_path):
    setup, prog = _files(tmp_path)
    cmds = commands("0.2.0", setup, prog, REPO, None, None)
    assert len(cmds) == 2
    assert cmds[0][:4] == ["gh", "release", "create", "v0.2.0"] and str(setup) in cmds[0] and "--latest" in cmds[0]
    assert cmds[0][cmds[0].index("--title") + 1] == "GuitarLab 0.2.0" and ["--repo", REPO] == cmds[0][-2:]
    assert cmds[1][:5] == ["gh", "release", "upload", "kanal", str(prog)] and "--clobber" in cmds[1]
    assert not any("modeli-" in " ".join(c) for c in cmds)


def test_models_go_first_and_manifest_into_kanal(tmp_path):
    setup, prog = _files(tmp_path)
    models = tmp_path / "objava-modela"
    models.mkdir()
    for name in ("htdemucs_6s.yaml", "5c90dfd2-34c22ccb.th", "v4.json", "manifest.json"):
        (models / name).write_text("x", encoding="utf-8")
    cmds = commands("0.2.0", setup, prog, REPO, models, "4")
    assert [c[2:4] for c in cmds] == [["create", "modeli-4"], ["upload", "kanal"], ["create", "v0.2.0"],
                                      ["upload", "kanal"]]
    assert "--prerelease" in cmds[0] and str(models / "manifest.json") not in cmds[0]
    assert str(models / "v4.json") in cmds[0]
    assert cmds[1][4] == str(models / "manifest.json") and "--clobber" in cmds[1]


def test_models_need_a_name(tmp_path):
    setup, prog = _files(tmp_path)
    with pytest.raises(ValueError):
        commands("0.2.0", setup, prog, REPO, tmp_path, None)


@pytest.mark.parametrize("setup_v, prog_v, v", [("0.2.0", "0.1.0", "0.2.0"), ("0.1.0", "0.2.0", "0.2.0"),
                                                 ("0.2.0", "0.2.0", "0.3.0")])
def test_version_mismatch_stops_before_any_command(tmp_path, setup_v, prog_v, v):
    setup, prog = _files(tmp_path, setup_v, prog_v)
    with pytest.raises(ValueError, match="verzij"):
        commands(v, setup, prog, REPO, None, None)


def test_kanal_is_created_only_when_missing():
    ran = []

    def run(cmd):
        ran.append(cmd)
        return cmd[2] != "view"  # view ne uspije: kanal ne postoji
    assert ensure_kanal(REPO, run) is True
    assert ran[0][:4] == ["gh", "release", "view", "kanal"]
    assert ran[1][:4] == ["gh", "release", "create", "kanal"] and "--prerelease" in ran[1]
    ran.clear()
    assert ensure_kanal(REPO, lambda cmd: ran.append(cmd) or True) is False and len(ran) == 1
