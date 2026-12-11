"""Korisnička verzija na serveru: /api/info, preuzimanje modela i nove verzije, instalacija; bez pregleda akorada."""
import hashlib
import json
import sys
import time
from urllib.parse import quote

import pytest

from desktop import __version__, izmjene
from desktop.jobs import JobQueue, make_commands
from desktop.runtime import detect
from desktop.settings import Settings, Source
from tests.desktop.conftest import make_client, write_wav
from tests.desktop.httpfiles import serve
from tests.desktop.test_modeli import FILES, manifest

INSTALLER = b"MZ" + bytes(5000)


def wait_for(cond, timeout=20.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture
def site(tmp_path):
    d = tmp_path / "site"
    d.mkdir()
    for n, b in FILES.items():
        (d / n).write_bytes(b)
    (d / "GuitarLab-9.0.0-setup.exe").write_bytes(INSTALLER)
    with serve(d) as (url, log):
        (d / "manifest.json").write_text(json.dumps(manifest(url, with_admin=True)), encoding="utf-8")
        (d / "program.json").write_text(json.dumps({
            "verzija": "9.0.0", "napomene": "Nova verzija.",
            "windows": {"url": f"{url}/GuitarLab-9.0.0-setup.exe", "sha256": hashlib.sha256(INSTALLER).hexdigest(),
                        "size": len(INSTALLER)},
            "mac": {"url": f"{url}/GuitarLab-9.0.0-setup.exe", "sha256": hashlib.sha256(INSTALLER).hexdigest(),
                    "size": len(INSTALLER)}}), encoding="utf-8")
        yield url, log


@pytest.fixture
def user(tmp_path, site):
    url, _ = site
    root = tmp_path / "app"
    root.mkdir()
    (root / "korisnik.json").write_text(json.dumps({"manifest_url": f"{url}/manifest.json",
                                                    "program_url": f"{url}/program.json"}), encoding="utf-8")
    rt = detect(root, env={"GUITARLAB_DATA": str(tmp_path / "data")})
    src = Source("moje", "Moje pjesme", tmp_path / "moje", tmp_path / "moje", tmp_path / "data" / "ground_truth")
    write_wav(tmp_path / "moje" / "Pjesma" / "audio.wav")
    (tmp_path / "moje" / "Pjesma" / "akordi.txt").write_text("[Strofa]\nAm\nla\n", encoding="utf-8")
    launched = []
    # pravi posao preuzimanja, ali iz repozitorija (kod je u ROOT, ne u privremenom folderu)
    from desktop.server import ROOT
    jobs = JobQueue(ROOT, commands=make_commands(rt))
    with make_client(Settings([src], "moje"), dist=tmp_path / "nema", jobs=jobs, runtime=rt,
                     launcher=launched.append) as c:
        c.app.state.sistem.refresh(wait=True)
        yield c, rt, launched


def test_admin_info(client):
    info = client.get("/api/info").json()
    kod = info.pop("kod")  # admin: stanje repoa za „O programu“
    assert {"grana", "commit", "iza", "ispred", "cisto", "moze_povuci", "poruka"} == set(kod)
    assert info == {"nacin": "admin", "verzija": __version__, "modeli": None, "program": None, "izmjene": izmjene()}
    assert info["izmjene"][0]["verzija"] == __version__


def test_user_info_before_models(user):
    c, rt, _ = user
    info = c.get("/api/info").json()
    assert info["nacin"] == "korisnik" and info["verzija"] == __version__
    assert info["izmjene"] == izmjene()
    m = info["modeli"]
    assert not m["spremno"] and m["dostupna"] == "2026.12.06" and m["za_preuzimanje"] > 0 and m["posao"] is None
    assert info["program"]["verzija"] == "9.0.0" and info["program"]["napomene"] == "Nova verzija."
    assert info["program"]["preuzeto"] is False


def test_user_mode_has_no_review_and_no_prepare(user):
    c, _, _ = user
    sid = quote("moje:Pjesma", safe="")
    assert c.get(f"/api/songs/{sid}/review").status_code == 404
    r = c.post(f"/api/songs/{sid}/jobs", json={"vrsta": "priprema"})
    assert r.status_code == 400


def test_analysis_without_models_is_409(user):
    c, _, _ = user
    r = c.post(f"/api/songs/{quote('moje:Pjesma', safe='')}/jobs", json={"vrsta": "analiza"})
    assert r.status_code == 409 and "modele" in r.json()["error"]


def test_download_models_job_then_ready(user):
    c, rt, _ = user
    r = c.post("/api/modeli/preuzmi", json={})
    assert r.status_code == 200 and r.json()["kind"] == "modeli"
    assert wait_for(lambda: c.get("/api/info").json()["modeli"]["posao"]["state"] not in ("ceka", "radi"))
    assert c.get("/api/info").json()["modeli"]["posao"]["error"] is None, c.get("/api/info").json()
    assert c.get("/api/info").json()["modeli"]["spremno"]
    m = c.get("/api/info").json()["modeli"]
    assert m["azurno"] and m["verzija"] == "2026.12.06" and m["posao"]["state"] == "gotovo"
    assert not (rt.models / "becruily_guitar.ckpt").exists()  # dozvola "admin": korisnik ga nikad ne skida


def test_program_update_download_and_install(user):
    c, rt, launched = user
    assert c.post("/api/program/instaliraj", json={}).status_code == 409  # još nije preuzeta
    r = c.post("/api/program/preuzmi", json={})
    assert r.status_code == 200 and r.json()["kind"] == "program"
    assert wait_for(lambda: c.get("/api/info").json()["program"]["preuzeto"])
    r = c.post("/api/program/instaliraj", json={})
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert len(launched) == 1 and launched[0][0].endswith("GuitarLab-9.0.0-setup.exe")


def test_tampered_installer_is_not_started(user):
    c, rt, launched = user
    c.post("/api/program/preuzmi", json={})
    assert wait_for(lambda: c.get("/api/info").json()["program"]["preuzeto"])
    path = rt.data / "azuriranje" / "GuitarLab-9.0.0-setup.exe"
    path.write_bytes(b"MZ" + b"\x01" * 5000)
    r = c.post("/api/program/instaliraj", json={})
    assert r.status_code == 409 and launched == [] and not path.exists()


def test_admin_has_no_model_or_program_routes(client):
    for route in ("/api/modeli/preuzmi", "/api/program/preuzmi", "/api/program/instaliraj"):
        assert client.post(route, json={}).status_code == 400


def test_new_routes_are_guarded(user):
    c, _, _ = user
    r = c.post("/api/modeli/preuzmi", json={}, headers={"Origin": "http://zlo.example"})
    assert r.status_code == 403


def test_nivoi_analize_samo_admin(user):
    c, _, _ = user
    assert c.get("/api/analiza/nivoi").status_code == 404
    assert all("dodaci" not in x for x in c.get("/api/songs").json()["songs"])


def test_aktivna_ruta_korisnik_403(user):
    c, _, _ = user
    assert c.post("/api/songs/moje%3APjesma/aktivna", json={"nivo": "brza"}).status_code == 403
    d = c.get("/api/songs/moje%3APjesma/player").json()
    assert d["analize"] == [] and d["aktivna"] is None
