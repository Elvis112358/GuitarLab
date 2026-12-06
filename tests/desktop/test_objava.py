"""Objava verzije: taktovi po 4 dobe, akordi i dijelovi po taktu, tekst iz nacrta, slanje na server bez audija."""
import json
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from desktop.izvor import write_izvor
from desktop.library import SongRef
from desktop.objava import ObjavaError, bar_starts, build_doc, song_payload
from desktop.oblak import Oblak
from desktop.runtime import Runtime
from desktop.settings import Settings, Source
from server.main import create_app as server_app
from tests.desktop.conftest import make_client
from tests.desktop.test_oblak import SRV, bridge, program_token
from tests.server.conftest import fake_google, fake_youtube, login
from tests.server.conftest import settings as server_settings

BEATS = [i * 0.5 for i in range(32)]  # 8 taktova po 2 s
CHORDS = [{"c": "Am", "s": 0, "e": 4}, {"c": "C", "s": 4, "e": 5}, {"c": "G", "s": 5, "e": 8},
          {"c": "X", "s": 8, "e": 10}, {"c": "F", "s": 10, "e": 13}, {"c": "D", "s": 13, "e": 16}]
SECTIONS = [{"name": "Uvod", "s": 0, "e": 4, "instrumental": True},
            {"name": "Strofa 1", "s": 4, "e": 8, "instrumental": False},
            {"name": "Refren", "s": 10, "e": 16, "instrumental": False}]
LINES = [{"name": "Uvod", "lines": [{"chords": [[0, "Am"]], "lyric": None}]},
         {"name": "Strofa 1", "lines": [{"chords": [[0, "C"], [6, "G"]], "lyric": "Jedan dva tri"}]},
         {"name": "Refren", "lines": [{"chords": [[3, "F"], [8, "D"]], "lyric": "La la la la la"},
                                      {"chords": [], "lyric": "bez akorda"}]}]


def bars(doc):
    return [(p["naziv"], b["akordi"], b["tekst"]) for p in doc["dijelovi"] for b in p["taktovi"]]


def test_bar_starts_every_four_beats():
    assert bar_starts(BEATS) == [0, 2, 4, 6, 8, 10, 12, 14]
    assert bar_starts([]) == []


def test_chords_per_bar_without_sections():
    doc, beat_map, warn = build_doc(CHORDS, BEATS, "Am")
    assert doc["tonalitet"] == "Am" and [p["naziv"] for p in doc["dijelovi"]] == ["Pjesma"]
    assert [b[1] for b in bars(doc)] == [["Am"], ["Am"], ["C", "G"], ["G"], [], ["F"], ["F", "D"], ["D"]]
    assert beat_map == {"taktovi": [0, 2, 4, 6, 8, 10, 12, 14]} and warn == []
    assert all(b[2] == "" for b in bars(doc))


def test_sections_become_parts():
    doc, _, _ = build_doc(CHORDS, BEATS, "Am", sections=SECTIONS)
    assert [(p["naziv"], p["instrumental"], len(p["taktovi"])) for p in doc["dijelovi"]] == [
        ("Uvod", True, 2), ("Strofa 1", False, 3), ("Refren", False, 3)]  # takt u X praznini ide prethodnom dijelu


def test_bars_before_first_section_are_intro():
    doc, _, _ = build_doc(CHORDS, BEATS, "Am", sections=[{"name": "Strofa 1", "s": 4, "e": 8, "instrumental": False}])
    assert [p["naziv"] for p in doc["dijelovi"]][:2] == ["Uvod", "Strofa 1"]
    assert doc["dijelovi"][0]["instrumental"] is True


def test_lyrics_go_to_the_bar_of_their_chord():
    doc, _, warn = build_doc(CHORDS, BEATS, "Am", sections=SECTIONS, lines=LINES)
    b = bars(doc)
    assert b[2] == ("Strofa 1", ["C", "G"], "Jedan dva tri")
    assert b[5][2] == "La la la" and b[6][2] == "la la bez akorda"
    assert warn == []


def test_lyrics_skipped_when_chart_does_not_match():
    lines = [{"name": "Strofa 1", "lines": [{"chords": [[0, "C"]], "lyric": "samo jedan"}]}]
    doc, _, warn = build_doc(CHORDS, BEATS, "Am", sections=SECTIONS, lines=lines)
    assert all(t == "" for _, _, t in bars(doc)) and warn and "tekst" in warn[0].lower()


def test_no_beats_is_an_error():
    with pytest.raises(ObjavaError):
        build_doc(CHORDS, [], "Am")


# --- pjesma iz biblioteke i ruta ---
def make_song(tmp_path, analysis=True):
    src = Source("moje", "Moje pjesme", tmp_path / "pjesme", tmp_path / "work", tmp_path / "gt")
    folder = "Smak - Ljudi nije fer"
    (src.training / folder).mkdir(parents=True)
    (src.training / folder / "audio.mp3").write_bytes(b"ID3")
    (src.work / folder).mkdir(parents=True)
    if analysis:
        (src.work / folder / "analysis.json").write_text(json.dumps(
            {"tempo": 120.0, "key": "Am", "duration": 16.0, "beats": BEATS, "chords": CHORDS}), encoding="utf-8")
    return src, folder


def test_payload_from_analysis_has_no_audio_or_seconds_besides_beat_map(tmp_path):
    from desktop.library import SongRef
    src, folder = make_song(tmp_path)
    p = song_payload(SongRef("moje:" + folder, src, folder))
    assert p["naziv"] == "Ljudi nije fer" and p["izvodjac"] == "Smak" and p["bpm"] == 120.0
    assert p["tonalitet"] == "Am" and p["beat_map"]["taktovi"][1] == 2
    assert set(p) == {"naziv", "izvodjac", "doc", "tonalitet", "bpm", "beat_map", "upozorenja", "youtube"}
    with pytest.raises(ObjavaError):
        src2, f2 = make_song(tmp_path / "b", analysis=False)
        song_payload(SongRef("moje:" + f2, src2, f2))


@pytest.fixture
def srv():
    with TestClient(server_app(server_settings(), verify_google=fake_google, verify_youtube=fake_youtube)) as c:
        yield c


@pytest.fixture
def app(tmp_path, srv):
    src, folder = make_song(tmp_path)
    write_izvor(SongRef("moje:" + folder, src, folder), youtube="https://youtu.be/dQw4w9WgXcQ")
    rt = Runtime("korisnik", tmp_path, tmp_path / "data", tmp_path / "models", tmp_path / "g.json",
                 server_url=SRV, web_url="https://w.example")
    oblak = Oblak(SRV, tmp_path / "data" / "nalog.json", bridge(srv))
    with make_client(Settings([src], "moje"), dist=tmp_path / "nema", runtime=rt, oblak=oblak) as c:
        c.song = "/api/songs/" + quote("moje:" + folder, safe="")
        c.work = src.work / folder
        yield c


def test_publish_needs_login(app):
    r = app.post(app.song + "/objavi", json={})
    assert r.status_code == 401 and "prijav" in r.json()["error"]


def test_publish_creates_then_revises(app, srv):
    app.post("/api/nalog", json={"refresh": program_token(srv)})
    r = app.post(app.song + "/objavi", json={"javno": True})
    assert r.status_code == 200, r.text
    vid = r.json()["version_id"]
    assert r.json()["revizija"] == 1 and r.json()["url"] == f"https://w.example/#/verzija/{vid}"
    assert json.loads((app.work / "objava.json").read_text(encoding="utf-8"))["version_id"] == vid
    assert app.get(app.song + "/objava").json()["version_id"] == vid
    web = {"Authorization": f"Bearer {login(srv)['access']}"}
    v = srv.get(f"/api/versions/{vid}", headers=web).json()
    assert v["javno"] is True and v["doc"]["dijelovi"][0]["taktovi"][2]["akordi"] == ["C", "G"]
    assert v["song"]["naziv"] == "Ljudi nije fer"
    r2 = app.post(app.song + "/objavi", json={"javno": True})
    assert r2.status_code == 200 and r2.json()["version_id"] == vid and r2.json()["revizija"] == 2


def test_publish_never_overwrites_newer_server_revision(app, srv):
    app.post("/api/nalog", json={"refresh": program_token(srv)})
    vid = app.post(app.song + "/objavi", json={}).json()["version_id"]
    web = {"Authorization": f"Bearer {login(srv)['access']}"}
    d = srv.get(f"/api/versions/{vid}", headers=web).json()["doc"]
    d["dijelovi"][0]["taktovi"][0]["akordi"] = ["E7"]
    assert srv.put(f"/api/versions/{vid}/doc", json={"doc": d, "osnova": 1}, headers=web).status_code == 200
    r = app.post(app.song + "/objavi", json={})
    assert r.status_code == 409 and "novij" in r.json()["error"]
    assert srv.get(f"/api/versions/{vid}", headers=web).json()["doc"]["dijelovi"][0]["taktovi"][0]["akordi"] == ["E7"]


def test_publish_bad_body(app):
    assert app.post(app.song + "/objavi", json={"audio": "x"}).status_code == 400
    assert app.post(app.song + "/objavi", json={"javno": "da"}).status_code == 400


def test_lyrics_are_cut_only_between_words():
    lines = [{"name": "Uvod", "lines": [{"chords": [[0, "Am"]], "lyric": None}]},
             {"name": "Strofa 1", "lines": [{"chords": [[0, "C"], [3, "G"]], "lyric": "Jedan dva tri"}]},
             {"name": "Refren", "lines": [{"chords": [[0, "F"], [4, "D"]], "lyric": "La la la la la"}]}]
    doc, _, _ = build_doc(CHORDS, BEATS, "Am", sections=SECTIONS, lines=lines)
    b = bars(doc)
    assert b[2][2] == "Jedan dva tri"  # isti takt: dijelovi reda se spajaju bez razmaka
    assert b[5][2] == "La" and b[6][2] == "la la la la"  # rez usred riječi ide na početak riječi


def test_publish_remembers_visibility(app, srv):
    app.post("/api/nalog", json={"refresh": program_token(srv)})
    app.post(app.song + "/objavi", json={"javno": True, "tekst_javno": False})
    st = app.get(app.song + "/objava").json()
    assert st["javno"] is True and st["tekst_javno"] is False


class FlakyCloud:
    """Server koji primi novu reviziju, ali PATCH (javno, beat_map) jednom ne uspije."""
    server = SRV

    def __init__(self):
        self.rev, self.fail_patch = 0, True

    def status(self):
        return {"server": SRV, "prijavljen": True, "ime": "Ana", "email": "ana@example.com"}

    def request(self, method, path, body=None):
        from desktop.oblak import OblakError
        if method == "POST":
            self.rev = 1
            return {"id": 5, "revizija": 1}
        if method == "PUT":
            if body["osnova"] != self.rev:
                raise OblakError(409, "zastario")
            self.rev += 1
            return {"revizija": self.rev}
        if self.fail_patch:
            self.fail_patch = False
            raise OblakError(503, "Server nije dostupan")
        return {}


def test_failure_after_new_revision_does_not_lock_the_song(tmp_path):
    from desktop.library import SongRef
    from desktop.objava import publish
    from desktop.oblak import OblakError
    src, folder = make_song(tmp_path)
    ref, cloud = SongRef("moje:" + folder, src, folder), FlakyCloud()
    write_izvor(ref, youtube="https://youtu.be/dQw4w9WgXcQ")
    cloud.fail_patch = False
    assert publish(cloud, ref, True, True, None)["revizija"] == 1
    cloud.fail_patch = True
    with pytest.raises(OblakError):
        publish(cloud, ref, True, True, None)  # revizija 2 je primljena, PATCH nije
    assert json.loads((ref.work_dir / "objava.json").read_text(encoding="utf-8"))["revizija"] == 2
    assert publish(cloud, ref, True, True, None)["revizija"] == 3  # nije zaključano


def test_other_account_is_not_published(tmp_path):
    from desktop.library import SongRef
    from desktop.objava import published
    src, folder = make_song(tmp_path)
    ref = SongRef("moje:" + folder, src, folder)
    (ref.work_dir / "objava.json").write_text(json.dumps({"server": SRV, "email": "drugi@example.com",
                                                          "version_id": 5, "revizija": 1}), encoding="utf-8")
    assert published(ref, FlakyCloud()) is None
