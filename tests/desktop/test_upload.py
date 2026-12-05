"""Dodavanje pjesme: ime foldera, duplikati, tip i veličina."""
import pytest

from desktop.library import safe_folder_name, unique_folder
from tests.desktop.conftest import make_client, make_library

MP3 = {"Content-Type": "audio/mpeg"}


@pytest.mark.parametrize("name,want", [("AC/DC: Back?.mp3", "ACDC Back"), ("  .mp3", "Pjesma"),
                                       ("Đurđevdan.wav", "Đurđevdan"), ("a<b>|c*.mp3", "abc"),
                                       ("pjesma. .mp3", "pjesma"), ("x\x01y.wav", "xy"), ("a\\b.mp3", "ab"), ("CON.mp3", "CON_"), ("bez ekstenzije", "bez ekstenzije")])
def test_safe_folder_name(name, want):
    assert safe_folder_name(name) == want


def test_unique_folder(tmp_path):
    assert unique_folder(tmp_path, "X") == "X"
    (tmp_path / "X").mkdir()
    (tmp_path / "X (2)").mkdir()
    assert unique_folder(tmp_path, "X") == "X (3)"


@pytest.fixture
def lib(tmp_path):
    s = make_library(tmp_path)
    with make_client(s, dist=tmp_path / "nema", max_upload=1000) as c:
        yield c, tmp_path


def test_upload_writes_audio(lib):
    c, root = lib
    r = c.post("/api/songs/upload", params={"name": "Moja pjesma.mp3"}, content=b"ID3" + bytes(500), headers=MP3)
    assert r.status_code == 200, r.text
    assert r.json()["id"] == "moje:Moja pjesma"
    assert (root / "moje" / "Moja pjesma" / "audio.mp3").read_bytes()[:3] == b"ID3"
    assert "moje:Moja pjesma" in [x["id"] for x in c.get("/api/songs").json()["songs"]]
    r = c.post("/api/songs/upload", params={"name": "Moja pjesma.wav"}, content=bytes(100),
               headers={"Content-Type": "audio/wav"})
    assert r.json()["id"] == "moje:Moja pjesma (2)"
    assert (root / "moje" / "Moja pjesma (2)" / "audio.wav").exists()
    assert not list((root / "moje").rglob("*.part"))


def test_upload_rejects_type(lib):
    c, root = lib
    r = c.post("/api/songs/upload", params={"name": "a.mp3"}, content=b"x", headers={"Content-Type": "text/plain"})
    assert r.status_code == 415
    r = c.post("/api/songs/upload", params={"name": "a.exe"}, content=b"x", headers=MP3)
    assert r.status_code == 400 and "error" in r.json()
    assert list((root / "moje").iterdir()) == []


def test_upload_too_big(lib):
    c, root = lib
    r = c.post("/api/songs/upload", params={"name": "velika.mp3"}, content=bytes(1001), headers=MP3)
    assert r.status_code == 413
    assert list((root / "moje").iterdir()) == []


def test_upload_without_default_source(tmp_path):
    s = make_library(tmp_path)
    s.default_source = None
    with make_client(s, dist=tmp_path / "nema") as c:
        r = c.post("/api/songs/upload", params={"name": "a.mp3"}, content=b"x", headers=MP3)
        assert r.status_code == 400 and "error" in r.json()
