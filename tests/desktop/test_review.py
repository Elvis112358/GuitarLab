"""Rute pregleda u programu (preneseno iz testova starog pregleda): bez stanja na serveru, data u svakom POST-u."""
import json
from urllib.parse import quote

import pytest

from desktop import priprema
from desktop.review import KANDIDAT
from desktop.settings import Settings, Source
from tests.desktop.conftest import make_client
from tests.test_groundtruth import SONG, make_song

SID = f"training:{SONG}"
BASE = f"/api/songs/{quote(SID, safe='')}/review"


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    root = tmp_path_factory.mktemp("pregled")
    p, _ = make_song(root)
    s = Settings([Source("training", "Trening", p.training, p.work, p.gt)], None)
    with make_client(s, dist=root / "nema") as c:
        assert c.get(BASE).status_code == 409
        assert priprema.main([SONG, "--training", str(p.training), "--work", str(p.work), "--gt", str(p.gt)]) == 0
        yield c, p


def _post(c, route, body, headers=None):
    r = c.post(f"{BASE}/{route}", json=body, headers=headers or {})
    return r.status_code, r.json()


def _song_data(c):
    data = c.get(BASE).json()
    for ch in data["chords"]:
        ch["confirmed"] = True
    return data


def test_review_409_before_priprema(tmp_path):
    p, _ = make_song(tmp_path)
    s = Settings([Source("training", "Trening", p.training, p.work, p.gt)], None)
    with make_client(s, dist=tmp_path / "nema") as c:
        r = c.get(BASE)
        assert r.status_code == 409 and r.json()["priprema"] is True


def test_review_without_chart_asks_for_lyrics(tmp_path):
    p, _ = make_song(tmp_path, chart=False)
    s = Settings([Source("training", "Trening", p.training, p.work, p.gt)], None)
    with make_client(s, dist=tmp_path / "nema") as c:
        r = c.get(BASE)
        assert r.status_code == 409 and r.json()["tekst"] is True
        assert _post(c, "realign", {"data": {}})[0] == 404  # ostale rute i dalje traže akordi.txt
        assert _post(c, "tekst", {"text": "Bm   F#\nprvi red\n"})[0] == 400  # s akordima: ne ovdje
        assert _post(c, "tekst", {"text": "\n[Dio]\n"})[0] == 400
        code, body = _post(c, "tekst", {"text": "﻿[Strofa]\r\nprvi red\r\ndrugi red\r\n"})
        assert code == 200 and body == {"stihova": 2}
        chart = p.training / SONG / "akordi.txt"
        assert chart.read_text(encoding="utf-8") == "[Strofa]\nprvi red\ndrugi red\n"
        r = c.get(BASE)
        assert r.status_code == 409 and "tekst" not in r.json()  # sad treba Pripremi pregled
        code, _ = _post(c, "tekst", {"text": "novi red\n"})  # tekst bez akorada se smije zamijeniti
        assert code == 200 and list((p.training / SONG / ".arhiva").glob("akordi-*.txt"))


def test_paste_lyrics_never_overwrites_chords(server):
    c, p = server
    before = (p.training / SONG / "akordi.txt").read_text(encoding="utf-8")
    assert _post(c, "tekst", {"text": "samo tekst\n"})[0] == 409
    assert (p.training / SONG / "akordi.txt").read_text(encoding="utf-8") == before


def test_review_get(server):
    c, p = server
    data = c.get(BASE).json()
    assert data["chords"] and data["lines"]
    assert (p.work / SONG / KANDIDAT).exists()


def test_realign_bad_chart(server):
    c, p = server
    chart = p.training / SONG / "akordi.txt"
    good = chart.read_text(encoding="utf-8")
    data = _song_data(c)
    chart.write_text("Bm Fxx D\n", encoding="utf-8")
    try:
        status, body = _post(c, "realign", {"data": data})
        assert status == 400 and "red 1" in body["error"]
    finally:
        chart.write_text(good, encoding="utf-8")


def test_review_post_requires_data(server):
    c, _ = server
    for route in ("save", "realign", "chart/text", "chord", "chart/check"):
        status, body = _post(c, route, {"confirm": False, "text": "x"})
        assert status == 400 and "error" in body, route


def test_review_unknown_route_404(server):
    c, _ = server
    assert _post(c, "brisi", {"data": {}})[0] == 404


def test_save_ignores_client_song_name(server):
    c, p = server
    data = _song_data(c)
    data["song"] = "../escaped"
    status, body = _post(c, "save", {"data": data, "confirm": False})
    assert status == 200
    assert not (p.gt.parent / "escaped.json").exists()
    assert (p.gt / f"{SONG}.json").exists()


def test_save_removes_candidate_and_get_reads_disk_every_time(server):
    c, p = server
    assert not (p.work / SONG / KANDIDAT).exists()  # spremljen nacrt (test iznad) briše kandidata
    gt_path = p.gt / f"{SONG}.json"
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    real = [i for i, ch in enumerate(gt["chords"]) if ch["c"] != "X"]
    old = gt["chords"][real[0]]["e"]
    gt["chords"][real[0]]["e"] = gt["chords"][real[1]]["s"] = round(old - 0.25, 3)
    gt_path.write_text(json.dumps(gt), encoding="utf-8")  # izmjena izvana (npr. stari pregled)
    assert c.get(BASE).json()["chords"][real[0]]["e"] == round(old - 0.25, 3)


def test_save_draft_then_confirm(server):
    c, _ = server
    data = c.get(BASE).json()
    for ch in data["chords"]:
        ch["confirmed"] = True
    data["chords"][0]["flag"], data["chords"][0]["confirmed"] = True, False
    status, body = _post(c, "save", {"data": data, "confirm": False})
    assert status == 200 and body["reviewed"] is False
    status, body = _post(c, "save", {"data": data, "confirm": True})
    assert status == 400 and "nepotvrđen" in body["error"]
    data["chords"][0]["confirmed"] = True
    status, body = _post(c, "save", {"data": data, "confirm": True})
    assert status == 200 and body["reviewed"] is True


@pytest.mark.parametrize("headers,code", [
    ({"Content-Type": "text/plain"}, 415),
    ({"Origin": "https://evil.example"}, 403),
    ({"Host": "evil.example"}, 403),
])
def test_save_rejects_foreign_requests(server, headers, code):
    c, _ = server
    r = c.post(f"{BASE}/save", content=json.dumps({"data": _song_data(c), "confirm": False}),
               headers={"Content-Type": "application/json", **headers})
    assert r.status_code == code


@pytest.mark.parametrize("bad", [{"c": "Qx"}, {"s": 99.0}, {"e": None}])
def test_save_validates_chords(server, bad):
    c, _ = server
    data = _song_data(c)
    data["chords"][1].update(bad)
    status, body = _post(c, "save", {"data": data, "confirm": True})
    assert status == 400 and "error" in body


def test_save_rejects_gap_between_chords(server):
    c, _ = server
    data = _song_data(c)
    data["chords"][1]["s"] += 0.5
    status, body = _post(c, "save", {"data": data, "confirm": False})
    assert status == 400 and "akord" in body["error"].lower()


def test_chart_text_route_returns_file(server):
    c, p = server
    status, body = _post(c, "chart/text", {"data": _song_data(c)})
    assert status == 200
    assert body["text"] == (p.training / SONG / "akordi.txt").read_text(encoding="utf-8")


def test_chart_apply_writes_and_merges(server):
    c, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    try:
        status, body = _post(c, "chart", {"data": _song_data(c), "text": before.replace("drugi red teksta", "nov")})
        assert status == 200 and body["summary"]["dodano"] == 0 and body["summary"]["zadrzano"] > 0
        assert "nov" in chart.read_text(encoding="utf-8")
        status, body = _post(c, "chart", {"data": _song_data(c), "text": "[S]\nBm Fxx\n"})
        assert status == 400 and "red 2" in body["error"]
    finally:
        chart.write_text(before, encoding="utf-8")


def test_chart_apply_rejects_foreign_and_huge(server):
    c, _ = server
    status, _ = _post(c, "chart", {"data": {}, "text": "Bm"}, {"Origin": "https://evil.example"})
    assert status == 403
    status, _ = _post(c, "chart", {"data": {}, "text": "Bm\n" * 200_000})
    assert status == 413


def test_chart_check_route(server):
    c, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    status, body = _post(c, "chart/check", {"data": _song_data(c), "text": before})
    assert status == 200 and body["changes"] == [] and body["empty"] == []
    status, body = _post(c, "chart/check", {"data": _song_data(c), "text": "[S]\nBm Fxx\n"})
    assert status == 200 and body["line"] == 2
    assert chart.read_text(encoding="utf-8") == before


def test_chart_fill_route_places_pasted_lyrics_without_writing(server):
    c, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    text = before.replace("drugi red teksta", "…")
    status, body = _post(c, "chart/fill", {"text": text, "lyrics": "prvi red teksta\nizmisljen novi stih\n"})
    assert status == 200
    assert body["report"] == {"prepoznato": 1, "popunjeno": 1, "prazno": 0, "visak": [], "podijeljeno": 0}
    assert "izmisljen novi stih" in body["text"] and "…" not in body["text"]
    assert chart.read_text(encoding="utf-8") == before
    status, _ = _post(c, "chart/fill", {"text": text, "lyrics": "x\n" * 200_000})
    assert status == 413


def test_section_routes(server):
    c, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    status, body = _post(c, "sections/solo", {"data": _song_data(c), "sec": 1, "solo": True})
    assert status == 200 and "[Solo · Strofa 2]" in body["text"] and body["report"]["naziv"] == "Solo · Strofa 2"
    status, body = _post(c, "sections/boundary", {"data": _song_data(c), "sec": 1, "k": 0})
    assert status == 400
    status, body = _post(c, "sections/vocal", {"data": _song_data(c)})
    assert status == 200 and isinstance(body["suggest"], list)
    assert chart.read_text(encoding="utf-8") == before


def test_chord_route_changes_label(server):
    c, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    try:
        data = _song_data(c)
        real = [ch for ch in data["chords"] if ch["c"] != "X"]
        new = next(lab for lab in ("C#m", "G#", "D#m") if lab not in {ch["c"] for ch in real[:3]})
        status, body = _post(c, "chord", {"data": data, "k": 1, "label": new})
        assert status == 200 and [ch for ch in body["chords"] if ch["c"] != "X"][1]["c"] == new
        assert new in chart.read_text(encoding="utf-8")
        status, body = _post(c, "chord", {"data": _song_data(c), "k": 1, "label": "Hxx"})
        assert status == 400 and "Hxx" in body["error"]
    finally:
        chart.write_text(before, encoding="utf-8")


def test_chord_route_can_leave_unconfirmed(server):
    c, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    try:
        data = _song_data(c)
        real = [ch for ch in data["chords"] if ch["c"] != "X"]
        new = next(lab for lab in ("C#m", "G#", "D#m") if lab not in {ch["c"] for ch in real[:3]})
        status, body = _post(c, "chord", {"data": data, "k": 1, "label": new, "potvrdi": False})
        assert status == 200, body
        changed = [ch for ch in body["chords"] if ch["c"] != "X"][1]
        assert status == 200 and changed["c"] == new and changed["confirmed"] is False
    finally:
        chart.write_text(before, encoding="utf-8")


def test_transpose_route_changes_text_not_track(server):
    c, p = server
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    try:
        data = _song_data(c)
        status, body = _post(c, "chart/transpose", {"data": data, "shift": 2})
        assert status == 200 and body["transpose"] == -2
        assert [ch["c"] for ch in body["chords"]] == [ch["c"] for ch in data["chords"]]
        assert chart.read_text(encoding="utf-8") != before
        status, _ = _post(c, "chart/transpose", {"data": _song_data(c), "shift": "dva"})
        assert status == 400
    finally:
        chart.write_text(before, encoding="utf-8")


def test_transpose_without_draft_keeps_candidate_in_sync(tmp_path):
    # Bez spremljenog nacrta: transpozicija se pamti u kandidatu, a ponovljen izbor (stari data u drugoj kartici) ne pomjera tekst dalje.
    p, _ = make_song(tmp_path)
    s = Settings([Source("training", "Trening", p.training, p.work, p.gt)], None)
    assert priprema.main([SONG, "--training", str(p.training), "--work", str(p.work), "--gt", str(p.gt)]) == 0
    chart = p.training / SONG / "akordi.txt"
    with make_client(s, dist=tmp_path / "nema") as c:
        stale = c.get(BASE).json()
        status, body = _post(c, "chart/transpose", {"data": stale, "shift": 2})
        assert status == 200 and body["transpose"] == -2
        once = chart.read_text(encoding="utf-8")
        assert c.get(BASE).json()["transpose"] == -2
        status, body = _post(c, "chart/transpose", {"data": stale, "shift": 2})
        assert status == 200 and body["transpose"] == -2
        assert chart.read_text(encoding="utf-8") == once
        assert not (p.gt / f"{SONG}.json").exists()


def test_slow_review_post_does_not_block_server(server, monkeypatch):
    # Spora ruta (poravnanje iznova, vokal) ne smije zaustaviti ostale zahtjeve: zvuk, poslove, Otkaži.
    import threading
    import time

    import desktop.review as review

    c, _ = server
    data = _song_data(c)

    def slow(text, old):
        time.sleep(1.5)
        return {"changes": [], "empty": []}

    monkeypatch.setattr(review, "check_chart_text", slow)
    t = threading.Thread(target=lambda: _post(c, "chart/check", {"data": data, "text": "x"}))
    t.start()
    time.sleep(0.3)
    start = time.perf_counter()
    assert c.get("/api/jobs").status_code == 200
    waited = time.perf_counter() - start
    t.join()
    assert waited < 0.8

