"""Pakovanje korisničke verzije: šta ulazi u instalaciju, korisnik.json, Inno Setup skripta, program.json."""
import hashlib
import json

from desktop.azuriranje import parse_program
from desktop.runtime import detect
from tools.paket import CODE_PACKAGES, copy_code, iss_text, program_json, write_marker


def test_copy_code_takes_packages_without_caches_tests_or_private_data(tmp_path):
    repo, out = tmp_path / "repo", tmp_path / "out"
    for pkg in CODE_PACKAGES:
        (repo / pkg / "__pycache__").mkdir(parents=True)
        (repo / pkg / "__init__.py").write_text("", encoding="utf-8")
        (repo / pkg / "__pycache__" / "x.pyc").write_bytes(b"0")
    (repo / "engine" / "verzije").mkdir()
    (repo / "engine" / "verzije" / "v4.json").write_text("{}", encoding="utf-8")
    (repo / "tools" / "pregled.html").write_text("<p>", encoding="utf-8")
    (repo / "tools" / "pjesma.mp3").write_bytes(b"ID3")
    (repo / "tools" / "zbirka.gp5").write_bytes(b"GP")
    (repo / "app" / "dist" / "assets").mkdir(parents=True)
    (repo / "app" / "dist" / "index.html").write_text("<!doctype html>", encoding="utf-8")
    (repo / "app" / "src").mkdir()
    (repo / "app" / "src" / "App.svelte").write_text("", encoding="utf-8")
    copy_code(repo, out)
    assert (out / "engine" / "verzije" / "v4.json").is_file() and (out / "desktop" / "__init__.py").is_file()
    assert (out / "tools" / "pregled.html").is_file()
    assert not list(out.rglob("__pycache__")) and not list(out.rglob("*.mp3")) and not list(out.rglob("*.gp5"))
    assert (out / "app" / "dist" / "index.html").is_file() and not (out / "app" / "src").exists()


def test_marker_makes_the_bundle_start_in_user_mode(tmp_path):
    write_marker(tmp_path, "https://m.example/manifest.json", "https://m.example/program.json")
    rt = detect(tmp_path, env={"GUITARLAB_DATA": str(tmp_path / "d")})
    assert rt.korisnik and rt.manifest_url == "https://m.example/manifest.json" and rt.server_url is None


def test_marker_carries_server_and_web(tmp_path):
    write_marker(tmp_path, "https://m.example/manifest.json", "https://m.example/program.json",
                 server_url="https://api.example", web_url="https://w.example")
    rt = detect(tmp_path, env={"GUITARLAB_DATA": str(tmp_path / "d")})
    assert rt.server_url == "https://api.example" and rt.web_url == "https://w.example"


def test_iss_text_has_version_paths_and_no_admin(tmp_path):
    s = iss_text("0.1.0", tmp_path / "GuitarLab", tmp_path / "izlaz")
    assert '#define Version "0.1.0"' in s and str(tmp_path / "GuitarLab") in s
    assert "PrivilegesRequired=lowest" in s and "{localappdata}\\Programs\\GuitarLab" in s
    assert "OutputBaseFilename=GuitarLab-{#Version}-setup" in s


def test_program_json_for_installer(tmp_path):
    exe = tmp_path / "GuitarLab-0.1.0-setup.exe"
    exe.write_bytes(b"MZ" * 100)
    p = program_json("0.1.0", "Prva verzija.", windows=exe, mac=None, base_url="https://izdanja.example/v0.1.0/")
    assert parse_program(p) == p
    assert p["windows"] == {"url": "https://izdanja.example/v0.1.0/GuitarLab-0.1.0-setup.exe",
                            "sha256": hashlib.sha256(exe.read_bytes()).hexdigest(), "size": 200}
    assert "mac" not in p
    json.dumps(p)


def test_launcher_isolates_bundled_python_from_user_python():
    # Korisnikov `pip install --user` ili PYTHONPATH ne smiju ući u program ni u poslove (nasljeđuju okruženje).
    from tools.paket import LAUNCHER_CMD, LAUNCHER_MAC
    for text in (LAUNCHER_CMD, LAUNCHER_MAC):
        assert "PYTHONNOUSERSITE=1" in text and "PYTHONPATH" in text and "PYTHONHOME" in text


def test_user_installer_starts_without_console(tmp_path):
    s = iss_text("0.2.0", tmp_path / "GuitarLab", tmp_path / "izlaz")
    icons = s.split("[Icons]")[1].split("[Run]")[0]
    assert r"python\pythonw.exe" in icons and '"GuitarLab.cmd"' not in icons and "GuitarLab.cmd\"; WorkingDir" not in s
    assert "VersionInfoVersion={#Version}" in s and r"desktop\ikone\guitarlab.ico" in s
    assert "SetupIconFile=" in s and "-E -s -m desktop" in s  # bez PYTHONPATH/PYTHONHOME i korisnikovih paketa


def test_admin_installer_is_a_separate_program(tmp_path):
    from tools.paket import ADMIN_APP_ID, APP_ID, iss_admin_text
    s = iss_admin_text("0.2.0", tmp_path / "repo", tmp_path / "admin.json", tmp_path / "izlaz")
    assert ADMIN_APP_ID in s and APP_ID not in s and ADMIN_APP_ID != APP_ID
    assert "AppName=GuitarLab Admin" in s and r"{localappdata}\Programs\GuitarLab Admin" in s
    assert str(tmp_path / "repo" / ".venv" / "Scripts" / "pythonw.exe") in s and "--admin-json" in s
    assert f'WorkingDir: "{tmp_path / "repo"}"' in s and "OutputBaseFilename=GuitarLab-Admin-{#Version}-setup" in s
    run = s.split("[Run]")[1].split("[UninstallDelete]")[0]
    # venv pokretač iz Setupa ne pokrene Python; Explorer otvori prečicu kao kad je korisnik klikne
    assert "explorer.exe" in run and "GuitarLab Admin.lnk" in run and "pythonw.exe" not in run


def test_admin_json_starts_admin_on_its_port(tmp_path):
    from tools.paket import admin_json
    data = admin_json(tmp_path, "https://api.example", "https://w.example")
    assert data == {"repo": str(tmp_path), "server_url": "https://api.example", "web_url": "https://w.example",
                    "port": 47801}
    f = tmp_path / "admin.json"
    f.write_text(json.dumps(data), encoding="utf-8")
    rt = detect(tmp_path, env={"GUITARLAB_DATA": str(tmp_path / "d")}, admin_json=f)
    assert not rt.korisnik and rt.port == 47801 and rt.server_url == "https://api.example"


def test_icon_has_all_sizes(tmp_path):
    from PIL import Image

    from tools.ikone import make
    make(tmp_path / "g.ico", "#FF8A3D")
    with Image.open(tmp_path / "g.ico") as im:
        assert {(16, 16), (32, 32), (48, 48), (256, 256)} <= set(im.info["sizes"])


def test_admin_shortcut_points_at_installed_admin_json(tmp_path):
    from tools.paket import iss_admin_text
    s = iss_admin_text("0.2.0", tmp_path / "repo", tmp_path / "admin.json", tmp_path / "izlaz")
    assert r'--admin-json ""{app}\admin.json""' in s and chr(7) not in s  # "\a" u f-stringu je znak zvona


def test_iss_scripts_have_no_control_characters(tmp_path):
    # obrnuta kosa crta u običnom f-stringu pravi tab ili zvono umjesto putanje ({app}\tools, {app}\app)
    from tools.paket import iss_admin_text
    for s in (iss_text("0.2.0", tmp_path / "GuitarLab", tmp_path / "izlaz"),
              iss_admin_text("0.2.0", tmp_path / "repo", tmp_path / "admin.json", tmp_path / "izlaz")):
        assert not any(ord(c) < 32 and c not in "\n\r" for c in s)
    assert 'Name: "{app}' + chr(92) + 'tools"' in iss_text("0.2.0", tmp_path, tmp_path)


def _pe(path, gui: bool, extra=b""):
    import struct
    b = bytearray(0x200)
    b[0:2] = b"MZ"
    struct.pack_into("<I", b, 0x3C, 0x80)
    b[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", b, 0x80 + 0x5C, 2 if gui else 3)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(b) + extra)


def test_console_pythonw_in_venv_is_replaced_by_gui_launcher(tmp_path):
    # uv je u .venv napravio pythonw.exe kao kopiju konzolnog python.exe: prečica bi otvorila konzolu
    from tools.paket import fix_venv_pythonw, pe_is_gui
    home, repo = tmp_path / "py311", tmp_path / "repo"
    _pe(home / "Lib" / "venv" / "scripts" / "nt" / "pythonw.exe", gui=True, extra=b"gui")
    _pe(repo / ".venv" / "Scripts" / "pythonw.exe", gui=False)
    (repo / ".venv" / "pyvenv.cfg").write_text(f"home = {home}\nversion_info = 3.11\n", encoding="utf-8")
    assert not pe_is_gui(repo / ".venv" / "Scripts" / "pythonw.exe")
    assert fix_venv_pythonw(repo) is True
    assert pe_is_gui(repo / ".venv" / "Scripts" / "pythonw.exe")
    assert fix_venv_pythonw(repo) is False  # već ispravan: ništa se ne mijenja


def test_shortcuts_carry_program_identity_and_desktop_icon(tmp_path):
    """Prečica i prozor imaju isti AppUserModelID, pa traka zadataka pokazuje ikonu programa, a ne Pythonovu."""
    from desktop.prozor import identity
    from tools.paket import iss_admin_text
    user = iss_text("0.2.0", tmp_path / "GuitarLab", tmp_path / "izlaz")
    admin = iss_admin_text("0.2.0", tmp_path, tmp_path / "admin.json", tmp_path / "izlaz")
    for s, korisnik in ((user, True), (admin, False)):
        icons = [line for line in s.splitlines() if line.startswith('Name: "{auto')]
        assert len(icons) == 2
        assert all(f'AppUserModelID: "{identity(korisnik).app_id}"' in line for line in icons)
        assert "Flags: unchecked" not in s  # prečica na radnoj površini je uključena


def test_prune_removes_dev_files_and_unused_packages(tmp_path):
    """Instalacija ne nosi zaglavlja i .lib PyTorcha ni pakete koje program nikad ne učita; ostalo ostaje."""
    from tools.paket import prune

    site = tmp_path / "Lib" / "site-packages"
    for f in ("torch/include/ATen/a.h", "torch/lib/torch_cpu.lib", "torch/lib/torch_cpu.dll", "torch/__init__.py",
              "sympy/__init__.py", "networkx/__init__.py", "torchvision/__init__.py", "PIL/Image.py",
              "sklearn/__init__.py", "librosa/__init__.py", "sympy-1.14.0.dist-info/METADATA"):
        (site / f).parent.mkdir(parents=True, exist_ok=True)
        (site / f).write_bytes(b"x" * 10)
    assert prune(tmp_path) == 60  # šest fajlova po 10 bajtova
    left = sorted(str(p.relative_to(site)).replace("\\", "/") for p in site.rglob("*") if p.is_file())
    assert left == ["librosa/__init__.py", "sklearn/__init__.py", "sympy-1.14.0.dist-info/METADATA",
                    "torch/__init__.py", "torch/lib/torch_cpu.dll"]


def test_bundle_has_no_ffmpeg():
    """Trake piše soundfile, a mp3 čita libsndfile: instalacija nema ffmpeg (ni GPL build od 440 MB)."""
    from tools import paket

    assert "--ffmpeg" not in paket.main.__code__.co_consts and "ffmpeg" not in paket.__doc__.split("\n")[0]
