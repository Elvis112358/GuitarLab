"""Način rada: admin (repozitorij) ili korisnik (instalacija s korisnik.json); folderi i komande poslova."""
import json
import sys
from pathlib import Path

import pytest

from desktop.jobs import make_commands
from desktop.library import resolve
from desktop.runtime import NeedModels, Runtime, data_dir, detect
from desktop.settings import USER_DEFAULT, load_settings
from tests.desktop.conftest import write_wav


def test_data_dir_per_platform(tmp_path):
    home = tmp_path / "home"
    assert data_dir("win32", {"LOCALAPPDATA": str(tmp_path / "lad")}, home) == tmp_path / "lad" / "GuitarLab"
    assert data_dir("darwin", {}, home) == home / "Library" / "Application Support" / "GuitarLab"
    assert data_dir("linux", {}, home) == home / ".local" / "share" / "GuitarLab"
    assert data_dir("linux", {"GUITARLAB_DATA": str(tmp_path / "x")}, home) == tmp_path / "x"


def test_admin_when_running_from_repository(tmp_path):
    rt = detect(tmp_path, env={})
    assert rt.mode == "admin" and not rt.korisnik
    assert rt.models == tmp_path / ".venv-sep" / "models"
    assert rt.settings_path == tmp_path / "guitarlab.json" and rt.data == tmp_path


def test_user_mode_from_marker_file(tmp_path):
    root, data = tmp_path / "app", tmp_path / "data"
    (root / "ffmpeg").mkdir(parents=True)
    (root / "korisnik.json").write_text(json.dumps({"manifest_url": "https://m.example/manifest.json",
                                                    "program_url": "https://m.example/program.json"}),
                                        encoding="utf-8")
    rt = detect(root, env={"GUITARLAB_DATA": str(data)})
    assert rt.korisnik and rt.data == data and rt.models == data / "models"
    assert rt.settings_path == data / "guitarlab.json"
    assert rt.manifest_url == "https://m.example/manifest.json" and rt.program_url.endswith("program.json")
    assert rt.sep_python() == Path(sys.executable) and rt.path_dirs == (root / "ffmpeg",)


def test_user_mode_forced_by_flag(tmp_path):
    rt = detect(tmp_path, force_user=True, env={"GUITARLAB_DATA": str(tmp_path / "d")})
    assert rt.korisnik and rt.manifest_url is None


def test_bad_marker_file_is_an_error(tmp_path):
    (tmp_path / "korisnik.json").write_text('{"nesto": 1}', encoding="utf-8")
    with pytest.raises(ValueError, match="korisnik.json"):
        detect(tmp_path, env={})


def test_user_settings_have_only_my_songs(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    s = load_settings(tmp_path / "nema.json", tmp_path / "data", default=USER_DEFAULT)
    assert [x.key for x in s.sources] == ["moje"] and s.default_source == "moje"
    assert s.sources[0].training == tmp_path / "Documents" / "GuitarLab"


def _user_runtime(tmp_path) -> tuple[Runtime, object]:
    rt = detect(tmp_path / "app", force_user=True, env={"GUITARLAB_DATA": str(tmp_path / "data")})
    from desktop.settings import Settings, Source
    src = Source("moje", "Moje pjesme", tmp_path / "moje", tmp_path / "moje", tmp_path / "gt")
    write_wav(tmp_path / "moje" / "Pjesma" / "audio.wav")
    return rt, resolve(Settings([src], "moje"), "moje:Pjesma")


def test_user_commands_use_one_python_and_downloaded_models(tmp_path):
    rt, ref = _user_runtime(tmp_path)
    cmds = make_commands(rt)
    for kind in ("razdvajanje", "analiza"):  # bez modela nema ni razdvajanja (Demucs je u manifestu)
        with pytest.raises(NeedModels):
            cmds(kind, ref, rt.root)
    rt.models.mkdir(parents=True)
    (rt.models / "v4.json").write_text("{}", encoding="utf-8")
    (rt.models / "stanje.json").write_text(json.dumps({"model": "1", "engine": "v4.json", "files": {}}),
                                           encoding="utf-8")
    (name, cmd), = cmds("razdvajanje", ref, rt.root)
    assert cmd[:3] == [sys.executable, "-m", "tools.razdvoji"]
    assert cmd[cmd.index("--models") + 1] == str(rt.models)
    steps = cmds("analiza", ref, rt.root)
    assert [n for n, _ in steps] == ["razdvajanje", "akordi"]
    akordi = steps[1][1]
    assert akordi[akordi.index("--config") + 1] == str(rt.models / "v4.json")
    with pytest.raises(ValueError, match="korisni"):
        cmds("priprema", ref, rt.root)


def test_server_and_web_addresses(tmp_path):
    (tmp_path / "korisnik.json").write_text(json.dumps({"server_url": "https://api.example", "web_url": "https://w.example"}),
                                            encoding="utf-8")
    rt = detect(tmp_path, env={"GUITARLAB_DATA": str(tmp_path / "d")})
    assert rt.server_url == "https://api.example" and rt.web_url == "https://w.example"
    admin = detect(tmp_path / "repo", env={"GUITARLAB_SERVER": "http://127.0.0.1:8000", "GUITARLAB_WEB": "http://localhost:5173"})
    assert not admin.korisnik and admin.server_url == "http://127.0.0.1:8000" and admin.web_url == "http://localhost:5173"
    assert detect(tmp_path / "repo", env={}).server_url is None


def test_default_port_per_mode(tmp_path):
    admin = detect(tmp_path, env={})
    assert admin.port == 47801 and admin.repo == tmp_path
    user = detect(tmp_path, force_user=True, env={"GUITARLAB_DATA": str(tmp_path / "d")})
    assert user.port == 47800 and user.repo is None


def _admin_json(tmp_path, content) -> Path:
    p = tmp_path / "admin.json"
    p.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    return p


def test_admin_json_sets_server_web_and_port(tmp_path):
    p = _admin_json(tmp_path, {"repo": str(tmp_path), "server_url": "https://s", "web_url": "https://w",
                               "port": 47900})
    rt = detect(tmp_path, env={}, admin_json=p)
    assert rt.mode == "admin" and rt.server_url == "https://s" and rt.web_url == "https://w"
    assert rt.port == 47900 and rt.repo == tmp_path


def test_admin_json_env_still_wins(tmp_path):
    p = _admin_json(tmp_path, {"repo": str(tmp_path), "server_url": "https://s"})
    rt = detect(tmp_path, env={"GUITARLAB_SERVER": "http://127.0.0.1:8000"}, admin_json=p)
    assert rt.server_url == "http://127.0.0.1:8000" and rt.port == 47801


@pytest.mark.parametrize("content", [{"repo": "C:/nema/ovog/foldera"}, {"repo": ".", "x": 1}, "{", {"port": 1},
                                     {"repo": ".", "port": "47801"}])
def test_bad_admin_json_is_an_error(tmp_path, content):
    if isinstance(content, dict) and content.get("repo") == ".":
        content = {**content, "repo": str(tmp_path)}
    p = _admin_json(tmp_path, content)
    with pytest.raises(ValueError, match="admin.json"):
        detect(tmp_path, env={}, admin_json=p)
