import json
import threading
import urllib.error
import urllib.request

import pytest

from engine.config import AnalysisConfig
from tests.test_groundtruth import SONG, make_song
from tools.pregled import make_server


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    root = tmp_path_factory.mktemp("pregled")
    p, _ = make_song(root)
    srv = make_server(SONG, p, AnalysisConfig())
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", p
    srv.shutdown()


def _get(url, headers=None):
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}))


def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req)
        return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_index_served(server):
    html = _get(server[0] + "/").read().decode("utf-8")
    assert "<title>" in html and "Pregled" in html


def test_get_song(server):
    data = json.loads(_get(server[0] + "/api/song").read())
    assert data["chords"] and data["lines"]


def test_audio_supports_range(server):
    r = _get(server[0] + "/audio", {"Range": "bytes=0-99"})
    assert r.status == 206
    assert len(r.read()) == 100
    assert r.headers["Content-Range"].startswith("bytes 0-99/")


def test_save_draft_then_confirm(server):
    url, _ = server
    data = json.loads(_get(url + "/api/song").read())
    for c in data["chords"]:
        c["confirmed"] = True
    data["chords"][0]["flag"], data["chords"][0]["confirmed"] = True, False
    status, body = _post(url + "/api/save", {"data": data, "confirm": False})
    assert status == 200 and body["reviewed"] is False
    status, body = _post(url + "/api/save", {"data": data, "confirm": True})
    assert status == 400 and "nepotvrđen" in body["error"]
    data["chords"][0]["confirmed"] = True
    status, body = _post(url + "/api/save", {"data": data, "confirm": True})
    assert status == 200 and body["reviewed"] is True


def test_realign_bad_chart(server):
    url, p = server
    chart = p.training / SONG / "akordi.txt"
    good = chart.read_text(encoding="utf-8")
    chart.write_text("Bm Fxx D\n", encoding="utf-8")
    try:
        status, body = _post(url + "/api/realign", {})
        assert status == 400 and "red 1" in body["error"]
    finally:
        chart.write_text(good, encoding="utf-8")


def _raw_post(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers=headers)
    try:
        r = urllib.request.urlopen(req)
        return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _song_data(url):
    data = json.loads(_get(url + "/api/song").read())
    for c in data["chords"]:
        c["confirmed"] = True
    return data


def test_save_ignores_client_song_name(server):
    url, p = server
    data = _song_data(url)
    data["song"] = "../escaped"
    status, body = _post(url + "/api/save", {"data": data, "confirm": False})
    assert status == 200
    assert not (p.gt.parent / "escaped.json").exists()
    assert (p.gt / f"{SONG}.json").exists()


@pytest.mark.parametrize("headers,code", [
    ({"Content-Type": "text/plain"}, 415),
    ({"Content-Type": "application/json", "Origin": "https://evil.example"}, 403),
    ({"Content-Type": "application/json", "Host": "evil.example"}, 403),
])
def test_save_rejects_foreign_requests(server, headers, code):
    url, _ = server
    status, _ = _raw_post(url + "/api/save", {"data": _song_data(url), "confirm": False}, headers)
    assert status == code


@pytest.mark.parametrize("bad", [
    {"c": "Qx"}, {"s": 99.0}, {"e": None},
])
def test_save_validates_chords(server, bad):
    url, _ = server
    data = _song_data(url)
    data["chords"][1].update(bad)
    status, body = _post(url + "/api/save", {"data": data, "confirm": True})
    assert status == 400 and "error" in body


def test_save_rejects_gap_between_chords(server):
    url, _ = server
    data = _song_data(url)
    data["chords"][1]["s"] += 0.5
    status, body = _post(url + "/api/save", {"data": data, "confirm": False})
    assert status == 400 and "akord" in body["error"].lower()


def test_logic_script_served(server):
    r = _get(server[0] + "/pregled.js")
    assert r.status == 200 and "javascript" in r.headers["Content-Type"]
    assert b"pushBoundary" in r.read()


def test_chart_text_route_returns_file(server):
    url, p = server
    status, body = _post(url + "/api/chart/text", {"data": _song_data(url)})
    assert status == 200
    assert body["text"] == (p.training / SONG / "akordi.txt").read_text(encoding="utf-8")


def test_chart_apply_writes_and_merges(server):
    url, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    try:
        status, body = _post(url + "/api/chart", {"data": _song_data(url), "text": before.replace("drugi red teksta", "nov")})
        assert status == 200 and body["summary"]["dodano"] == 0 and body["summary"]["zadrzano"] > 0
        assert "nov" in chart.read_text(encoding="utf-8")
        status, body = _post(url + "/api/chart", {"data": _song_data(url), "text": "[S]\nBm Fxx\n"})
        assert status == 400 and "red 2" in body["error"]
    finally:
        chart.write_text(before, encoding="utf-8")


def test_chart_apply_rejects_foreign_and_huge(server):
    url, p = server
    status, _ = _raw_post(url + "/api/chart", {"data": {}, "text": "Bm"},
                          {"Content-Type": "application/json", "Origin": "https://evil.example"})
    assert status == 403
    status, _ = _post(url + "/api/chart", {"data": {}, "text": "Bm\n" * 200_000})
    assert status == 413


def test_chart_check_route(server):
    url, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    status, body = _post(url + "/api/chart/check", {"data": _song_data(url), "text": before})
    assert status == 200 and body["changes"] == [] and body["empty"] == []
    status, body = _post(url + "/api/chart/check", {"data": _song_data(url), "text": "[S]\nBm Fxx\n"})
    assert status == 200 and body["line"] == 2
    assert chart.read_text(encoding="utf-8") == before
    status, _ = _raw_post(url + "/api/chart/check", {"data": {}, "text": "Bm"},
                          {"Content-Type": "application/json", "Origin": "https://evil.example"})
    assert status == 403


def test_chart_fill_route_places_pasted_lyrics_without_writing(server):
    url, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    text = before.replace("drugi red teksta", "…")
    status, body = _post(url + "/api/chart/fill", {"text": text, "lyrics": "prvi red teksta\nizmisljen novi stih\n"})
    assert status == 200
    assert body["report"] == {"prepoznato": 1, "popunjeno": 1, "prazno": 0, "visak": [], "podijeljeno": 0}
    assert "izmisljen novi stih" in body["text"] and "…" not in body["text"]
    assert chart.read_text(encoding="utf-8") == before
    status, _ = _post(url + "/api/chart/fill", {"text": text, "lyrics": "x\n" * 200_000})
    assert status == 413


def test_section_routes(server):
    url, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    status, body = _post(url + "/api/sections/solo", {"data": _song_data(url), "sec": 1, "solo": True})
    assert status == 200 and "[Solo · Strofa 2]" in body["text"] and body["report"]["naziv"] == "Solo · Strofa 2"
    status, body = _post(url + "/api/sections/boundary", {"data": _song_data(url), "sec": 1, "k": 0})
    assert status == 400
    status, body = _post(url + "/api/sections/vocal", {"data": _song_data(url)})
    assert status == 200 and isinstance(body["suggest"], list)
    assert chart.read_text(encoding="utf-8") == before


def test_chord_route_changes_label(server):
    url, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    try:
        data = _song_data(url)
        real = [c for c in data["chords"] if c["c"] != "X"]
        new = next(lab for lab in ("C#m", "G#", "D#m") if lab not in {c["c"] for c in real[:3]})
        status, body = _post(url + "/api/chord", {"data": data, "k": 1, "label": new})
        assert status == 200 and [c for c in body["chords"] if c["c"] != "X"][1]["c"] == new
        assert new in chart.read_text(encoding="utf-8")
        status, body = _post(url + "/api/chord", {"data": _song_data(url), "k": 1, "label": "Hxx"})
        assert status == 400 and "Hxx" in body["error"]
    finally:
        chart.write_text(before, encoding="utf-8")


def test_transpose_route_changes_text_not_track(server):
    url, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    try:
        data = _song_data(url)
        status, body = _post(url + "/api/chart/transpose", {"data": data, "shift": 2})
        assert status == 200 and body["transpose"] == -2
        assert [c["c"] for c in body["chords"]] == [c["c"] for c in data["chords"]]
        assert chart.read_text(encoding="utf-8") != before
        status, _ = _raw_post(url + "/api/chart/transpose", {"data": {}, "shift": 2},
                              {"Content-Type": "application/json", "Origin": "https://evil.example"})
        assert status == 403
        status, _ = _post(url + "/api/chart/transpose", {"data": _song_data(url), "shift": "dva"})
        assert status == 400
    finally:
        chart.write_text(before, encoding="utf-8")
