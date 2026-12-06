"""Ažuriranje programa: verzije, program.json, provjera najviše jednom dnevno, pokretanje instalacije."""
import hashlib
import json

import pytest

from desktop.azuriranje import (CHECK_EVERY, ProgramError, check, install_command, newer, parse_program,
                                platform_key, version_key)
from tests.desktop.httpfiles import serve


def test_versions_compare_as_numbers():
    assert version_key("0.10.0") > version_key("0.9.0")
    assert version_key("1.0") == version_key("1.0.0")
    assert newer("0.2.0", "0.1.9") and not newer("0.1.0", "0.1.0") and not newer("0.1.0", "0.2.0")
    with pytest.raises(ValueError):
        version_key("1.x")


def program(url="https://izdanja.example", ver="0.2.0"):
    return {"verzija": ver, "napomene": "Brže razdvajanje.",
            "windows": {"url": f"{url}/GuitarLab-{ver}-setup.exe", "sha256": "a" * 64, "size": 1000},
            "mac": {"url": f"{url}/GuitarLab-{ver}.dmg", "sha256": "b" * 64, "size": 2000}}


def test_parse_program():
    p = parse_program(program())
    assert p["verzija"] == "0.2.0" and p["windows"]["size"] == 1000


@pytest.mark.parametrize("change", [
    lambda p: p.update(verzija="nova"),
    lambda p: p["windows"].update(sha256="x"),
    lambda p: p["windows"].update(url="http://izdanja.example/a.exe"),
    lambda p: p["mac"].update(size=0),
    lambda p: p.update(napomene=5),
])
def test_parse_program_rejects(change):
    p = program()
    change(p)
    with pytest.raises(ProgramError):
        parse_program(p)


def test_platform_key():
    assert platform_key("win32") == "windows" and platform_key("darwin") == "mac" and platform_key("linux") is None


def test_check_finds_newer_version_and_caches_for_a_day(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    cache = tmp_path / "program.json"
    with serve(site) as (url, log):
        (site / "program.json").write_text(json.dumps(program(url)), encoding="utf-8")
        found = check(f"{url}/program.json", "0.1.0", cache, now=1000.0, platform="win32")
        assert found["verzija"] == "0.2.0" and found["fajl"]["url"].endswith("setup.exe")
        assert check(f"{url}/program.json", "0.1.0", cache, now=1000.0 + CHECK_EVERY - 1, platform="win32") == found
        assert len(log) == 1  # drugi put iz keša
        assert check(f"{url}/program.json", "0.2.0", cache, now=1001.0, platform="win32") is None  # već najnovija
        check(f"{url}/program.json", "0.1.0", cache, now=1000.0 + CHECK_EVERY + 1, platform="win32")
        assert len(log) == 2


def test_check_without_network_uses_cache_or_nothing(tmp_path):
    cache = tmp_path / "program.json"
    assert check("https://127.0.0.1:1/program.json", "0.1.0", cache, now=5.0, platform="win32") is None
    cache.write_text(json.dumps({"provjereno": 0, "program": program()}), encoding="utf-8")
    assert check("http://127.0.0.1:1/program.json", "0.1.0", cache, now=CHECK_EVERY * 2, platform="win32")[
        "verzija"] == "0.2.0"


def test_check_ignores_platform_without_installer(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    p = program()
    del p["mac"]
    (site / "program.json").write_text(json.dumps(p), encoding="utf-8")
    with serve(site) as (url, _):
        assert check(f"{url}/program.json", "0.1.0", tmp_path / "c.json", now=1.0, platform="darwin") is None


def test_install_command(tmp_path):
    exe = tmp_path / "GuitarLab-0.2.0-setup.exe"
    assert install_command(exe, "win32") == [str(exe), "/SILENT", "/SP-", "/NOCANCEL", "/CLOSEAPPLICATIONS"]
    assert install_command(tmp_path / "GuitarLab-0.2.0.dmg", "darwin") == ["open", str(tmp_path / "GuitarLab-0.2.0.dmg")]
    with pytest.raises(ProgramError):
        install_command(exe, "linux")


def test_program_json_with_bom_is_read(tmp_path):
    # Notepad i PowerShell 5 pišu UTF-8 s BOM-om; provjera nove verzije ne smije tiho prestati raditi.
    site = tmp_path / "site"
    site.mkdir()
    (site / "program.json").write_bytes(b"\xef\xbb\xbf" + json.dumps(program()).encode("utf-8"))
    with serve(site) as (url, _):
        assert check(f"{url}/program.json", "0.1.0", tmp_path / "c.json", now=1.0, platform="win32")["verzija"] == "0.2.0"
