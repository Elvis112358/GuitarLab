"""Modeli po manifestu: provjera manifesta, šta fali, preuzimanje uz stanje.json, stanje za ekran."""
import hashlib
import json
import subprocess
import sys

import pytest

from desktop.modeli import (STATE, ManifestError, engine_config, install, missing, parse_manifest, read_state, status,
                            wanted)
from tests.desktop.httpfiles import serve

FILES = {"htdemucs_6s.yaml": b"models: ['5c90dfd2']\n", "5c90dfd2-34c22ccb.th": bytes(range(256)) * 300,
         "v4.json": b'{"chords": {}}', "becruily_guitar.ckpt": b"b" * 500}


def entry(name, base="https://modeli.example/v1", dozvola="svi"):
    data = FILES[name]
    return {"name": name, "url": f"{base}/{name}", "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
            "dozvola": dozvola}


def manifest(base="https://modeli.example/v1", model="2026.12.06", with_admin=True):
    files = [entry(n, base) for n in ("htdemucs_6s.yaml", "5c90dfd2-34c22ccb.th", "v4.json")]
    if with_admin:
        files.append(entry("becruily_guitar.ckpt", base, "admin"))
    return {"format": 1, "model": model, "engine": "v4.json", "min_program": "0.1.0", "files": files}


@pytest.fixture
def site(tmp_path):
    d = tmp_path / "site"
    d.mkdir()
    for n, b in FILES.items():
        (d / n).write_bytes(b)
    return d


def test_parse_accepts_valid_manifest():
    m = parse_manifest(manifest())
    assert m["model"] == "2026.12.06" and len(m["files"]) == 4


@pytest.mark.parametrize("change, msg", [
    (lambda m: m.update(format=2), "format"),
    (lambda m: m["files"][0].update(name="../x.th"), "naziv"),
    (lambda m: m["files"][0].update(name="a\\b.th"), "naziv"),
    (lambda m: m["files"][0].update(name=".skriven"), "naziv"),
    (lambda m: m["files"][0].update(sha256="xyz"), "sha256"),
    (lambda m: m["files"][0].update(size=-1), "size"),
    (lambda m: m["files"][0].update(dozvola="neko"), "dozvola"),
    (lambda m: m["files"][1].update(name="htdemucs_6s.yaml"), "dva puta"),
    (lambda m: m.update(engine="nema.json"), "engine"),
    (lambda m: m["files"][2].update(dozvola="admin"), "engine"),
    (lambda m: m.update(files=[]), "fajl"),
    (lambda m: m.update(model=""), "model"),
    (lambda m: m["files"][0].update(url="http://modeli.example/x"), "https"),
])
def test_parse_rejects_bad_manifest(change, msg):
    m = manifest()
    change(m)
    with pytest.raises(ManifestError, match=msg):
        parse_manifest(m)


def test_user_mode_never_wants_admin_files():
    m = parse_manifest(manifest())
    assert [f["name"] for f in wanted(m, "korisnik")] == ["htdemucs_6s.yaml", "5c90dfd2-34c22ccb.th", "v4.json"]
    assert len(wanted(m, "admin")) == 4


def test_install_downloads_missing_and_records_state(site, tmp_path):
    d = tmp_path / "models"
    with serve(site) as (url, log):
        m = parse_manifest(manifest(url))
        assert [f["name"] for f in missing(m, d, "korisnik")] == ["htdemucs_6s.yaml", "5c90dfd2-34c22ccb.th", "v4.json"]
        seen = []
        install(m, d, "korisnik", progress=seen.append)
        assert not (d / "becruily_guitar.ckpt").exists()
        assert missing(m, d, "korisnik") == []
        st = read_state(d)
        assert st["model"] == "2026.12.06" and st["engine"] == "v4.json" and set(st["files"]) == {
            "htdemucs_6s.yaml", "5c90dfd2-34c22ccb.th", "v4.json"}
        assert seen[-1] == 1.0 and seen == sorted(seen)
        n = len(log)
        install(m, d, "korisnik")  # sve je tu: ništa se ne skida
        assert len(log) == n
    assert engine_config(d) == d / "v4.json"


def test_changed_file_in_new_manifest_is_downloaded_and_old_one_removed(site, tmp_path):
    d = tmp_path / "models"
    with serve(site) as (url, _):
        install(parse_manifest(manifest(url)), d, "korisnik")
        FILES["v5.json"] = b'{"chords": {"key_penalty": 0.2}}'
        (site / "v5.json").write_bytes(FILES["v5.json"])
        m2 = manifest(url, model="2027.01.01")
        m2["files"][2] = entry("v5.json", url)
        m2["engine"] = "v5.json"
        m2 = parse_manifest(m2)
        assert [f["name"] for f in missing(m2, d, "korisnik")] == ["v5.json"]
        install(m2, d, "korisnik")
    assert read_state(d)["model"] == "2027.01.01"
    assert not (d / "v4.json").exists() and (d / "v5.json").exists()
    assert engine_config(d) == d / "v5.json"


def test_deleted_file_counts_as_missing(site, tmp_path):
    d = tmp_path / "models"
    with serve(site) as (url, _):
        m = parse_manifest(manifest(url))
        install(m, d, "korisnik")
        (d / "htdemucs_6s.yaml").unlink()
        assert [f["name"] for f in missing(m, d, "korisnik")] == ["htdemucs_6s.yaml"]


def test_status_for_screen(site, tmp_path):
    d = tmp_path / "models"
    with serve(site) as (url, _):
        m = parse_manifest(manifest(url))
        s = status(d, "korisnik", m, "0.1.0")
        assert s == {"spremno": False, "verzija": None, "dostupna": "2026.12.06", "za_preuzimanje": sum(
            len(FILES[n]) for n in ("htdemucs_6s.yaml", "5c90dfd2-34c22ccb.th", "v4.json")), "azurno": False,
            "treba_novi_program": False}
        install(m, d, "korisnik")
        s = status(d, "korisnik", m, "0.1.0")
        assert s["spremno"] and s["azurno"] and s["za_preuzimanje"] == 0
        assert status(d, "korisnik", None, "0.1.0")["spremno"]  # bez mreže: radi s onim što ima
        m["min_program"] = "0.2.0"
        assert status(d, "korisnik", m, "0.1.0")["treba_novi_program"]


def test_install_refuses_manifest_for_newer_program(site, tmp_path):
    m = manifest()
    m["min_program"] = "0.10.0"
    with pytest.raises(ManifestError, match="novij"):
        install(parse_manifest(m), tmp_path / "models", "korisnik", program="0.9.0")


def test_cli_installs_from_manifest_url(site, tmp_path):
    d = tmp_path / "models"
    with serve(site) as (url, _):
        (site / "manifest.json").write_text(json.dumps(manifest(url)), encoding="utf-8")
        p = subprocess.run([sys.executable, "-m", "desktop.modeli", "--manifest", f"{url}/manifest.json",
                            "--dir", str(d), "--mode", "korisnik", "--progress"],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout.strip().splitlines()[-1]) == {"korak": "modeli", "gotovo": 1.0}
    assert (d / STATE).is_file() and (d / "v4.json").is_file()


def test_state_write_waits_for_a_reader(tmp_path):
    """Windows: os.replace ne uspije dok drugi zahtjev (/api/info) čita stanje.json; upis pokuša ponovo."""
    import threading

    from desktop.modeli import STATE, _write_state, read_state
    _write_state(tmp_path, {"model": "v1", "files": {}})
    reader = open(tmp_path / STATE, encoding="utf-8")
    threading.Timer(0.2, reader.close).start()
    _write_state(tmp_path, {"model": "v2", "files": {}})
    assert read_state(tmp_path)["model"] == "v2"
