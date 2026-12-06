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
