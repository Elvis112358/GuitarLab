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



# --- Pogled „Uz pjesmu“ (plan 2A, Task 2): rute za akord i riječ, vremena riječi u podacima editora ---

UZ_CHART = ("[Strofa 1]\nBm   F#   E   D\nprvi red teksta i jos dvije\n\n"
            "[Strofa 2]\nBm   F#   E   D\ndrugi red teksta i jos dvije\n")


def _uz_server(root):
    p, _ = make_song(root, chart=UZ_CHART)
    s = Settings([Source("training", "Trening", p.training, p.work, p.gt)], None)
    assert priprema.main([SONG, "--training", str(p.training), "--work", str(p.work), "--gt", str(p.gt)]) == 0
    return p, s


@pytest.fixture(scope="module")
def uz(tmp_path_factory):
    p, s = _uz_server(tmp_path_factory.mktemp("uz"))
    with make_client(s, dist=p.training / "nema") as c:
        yield c, p


def _real(data):
    return [ch["c"] for ch in data["chords"] if ch["c"] != "X"]


def _chart_rows(p):
    return (p.training / SONG / "akordi.txt").read_text(encoding="utf-8").split("\n")


@pytest.fixture
def restore(uz):
    _, p = uz
    chart = p.training / SONG / "akordi.txt"
    before = chart.read_text(encoding="utf-8")
    yield
    chart.write_text(before, encoding="utf-8")


def test_uz_move_isto_kao_pogled_tekst(uz, restore):
    c, p = uz
    data = _song_data(c)
    status, body = _post(c, "uz/move", {"data": data, "sec": 0, "li": 0, "ci": 3, "word": 3})
    assert status == 200, body
    assert _chart_rows(p)[1] == "Bm   F#   E     D"
    assert _real(body) == _real(data) and body["summary"]["zadrzano"] == len(_real(data))
    assert body["lines"][0]["lines"][0]["chords"][3] == [16, "D"]


def test_uz_delete(uz, restore):
    c, p = uz
    data = _song_data(c)
    status, body = _post(c, "uz/delete", {"data": data, "sec": 0, "li": 0, "ci": 3})
    assert status == 200, body
    assert _chart_rows(p)[1] == "Bm   F#   E"
    assert len(_real(body)) == len(_real(data)) - 1
    ch = body["chords"]
    assert all(abs(a["e"] - b["s"]) < 1e-6 for a, b in zip(ch, ch[1:]))  # bez rupe: susjed preuzme vrijeme obrisanog


def test_uz_word(uz, restore):
    c, p = uz
    status, body = _post(c, "uz/word", {"data": _song_data(c), "sec": 1, "li": 0, "word": 4, "text": "još"})
    assert status == 200, body
    assert _chart_rows(p)[6] == "drugi red teksta i još dvije"
    assert body["lines"][1]["lines"][0]["lyric"] == "drugi red teksta i još dvije"


def test_uz_greska_400(uz, restore):
    c, p = uz
    before = _chart_rows(p)
    status, body = _post(c, "uz/move", {"data": _song_data(c), "sec": 0, "li": 0, "ci": 1, "word": 0})
    assert status == 400 and "Iznad te riječi već je akord" in body["error"]
    assert _chart_rows(p) == before


def test_uz_bool_odbijen(uz, restore):
    c, _ = uz
    status, _ = _post(c, "uz/delete", {"data": _song_data(c), "sec": True, "li": 0, "ci": 0})
    assert status == 400
    status, _ = _post(c, "uz/add", {"data": _song_data(c), "sec": 0, "li": 0, "word": 4, "label": 7})
    assert status == 400


def test_uz_odbija_neuskladjen_tekst(uz, restore):
    c, _ = uz
    data = _song_data(c)
    data["lines"][0]["lines"][0]["lyric"] = "stari tekst sa stranice"
    status, body = _post(c, "uz/move", {"data": data, "sec": 0, "li": 0, "ci": 3, "word": 3})
    assert status == 400 and "osvježi" in body["error"]


def test_uz_add_u_tonalitetu_teksta(tmp_path):
    p, s = _uz_server(tmp_path)
    with make_client(s, dist=tmp_path / "nema") as c:
        status, body = _post(c, "chart/transpose", {"data": _song_data(c), "shift": 2})
        assert status == 200 and body["transpose"] == -2
        data = _song_data(c)
        status, body = _post(c, "uz/add", {"data": data, "sec": 0, "li": 0, "word": 4, "label": "A"})
        assert status == 200, body
        assert _chart_rows(p)[1].split()[-2:] == ["E", "B"]  # A na snimku je B u tekstu (tekst je 2 polutona više)
        assert body["summary"]["dodano"] == 1 and "A" in _real(body)


def test_review_get_ima_words(uz):
    c, p = uz
    data = c.get(BASE).json()
    assert data["words"] is None and data["words_notice"] is None
    from tools.groundtruth import TEKST
    from tools.rijeci import spremi
    from tools.tekst_pjesme import lyrics_sha, read_lyrics
    text = "prvi red teksta i jos dvije\ndrugi red teksta i jos dvije\n"
    (p.training / SONG / TEKST).write_text(text, encoding="utf-8")
    spremi(p.work / SONG, {"tekst_sha": lyrics_sha(read_lyrics(text)),
                           "words": [{"line": 0, "i": 1, "s": 1.0, "e": 1.4, "p": 0.9}]})
    try:
        data = c.get(BASE).json()
        assert data["words"][0][0][1] == {"s": 1.0, "e": 1.4, "p": 0.9, "izvor": "whisper"}
        assert data["words"][1][0] == [None] * 6
        status, body = _post(c, "uz/delete", {"data": _song_data(c), "sec": 1, "li": 0, "ci": 3})
        assert status == 200 and body["words"][0][0][1]["s"] == 1.0 and "words_notice" in body
    finally:
        (p.training / SONG / TEKST).unlink()
        (p.work / SONG / "rijeci.json").unlink()
        c.post(f"{BASE}/chart", json={"data": _song_data(c), "text": UZ_CHART})


UZ_TEKST = "prvi red teksta i jos dvije\ndrugi red teksta i jos dvije\n"


@pytest.fixture
def with_times(uz, restore):
    from tools.groundtruth import TEKST
    from tools.rijeci import spremi
    from tools.tekst_pjesme import lyrics_sha, read_lyrics
    c, p = uz
    (p.training / SONG / TEKST).write_text(UZ_TEKST, encoding="utf-8")
    words = [{"line": li, "i": i, "s": 10.0 * li + i, "e": 10.0 * li + i + 0.5, "p": 0.9}
             for li in range(2) for i in range(6)]
    spremi(p.work / SONG, {"tekst_sha": lyrics_sha(read_lyrics(UZ_TEKST)), "words": words})
    yield c, p
    (p.training / SONG / TEKST).unlink()
    (p.work / SONG / "rijeci.json").unlink()


def test_rijeci_rijec_ruta(with_times):
    c, _ = with_times
    status, body = _post(c, "rijeci/rijec", {"data": _song_data(c), "sec": 0, "li": 0, "word": 1, "s": 0.95, "e": 1.5})
    assert status == 200, body
    assert body["words"][0][0][1] == {"s": 0.95, "e": 1.5, "p": 0.9, "izvor": "rucno"} and "words_notice" in body
    status, body = _post(c, "rijeci/rijec", {"data": _song_data(c), "sec": 0, "li": 0, "word": 1, "s": -1, "e": 1.5})
    assert status == 400
    status, body = _post(c, "rijeci/rijec", {"data": _song_data(c), "sec": 0, "li": 0, "word": 1, "s": "1", "e": 1.5})
    assert status == 400


def test_uz_word_cuva_vremena(with_times):
    from tools.groundtruth import TEKST
    c, p = with_times
    before = c.get(BASE).json()["words"]
    status, body = _post(c, "uz/word", {"data": _song_data(c), "sec": 1, "li": 0, "word": 4, "text": "još"})
    assert status == 200, body
    assert body["words"] == before
    assert (p.training / SONG / TEKST).read_text(encoding="utf-8").split("\n")[1] == "drugi red teksta i još dvije"


def test_uz_word_neispravno_ne_dira_tekst(with_times):
    from tools.groundtruth import TEKST
    c, p = with_times
    status, _ = _post(c, "uz/word", {"data": _song_data(c), "sec": 1, "li": 0, "word": 4, "text": "dvije riječi"})
    assert status == 400
    assert (p.training / SONG / TEKST).read_text(encoding="utf-8") == UZ_TEKST


def test_uz_izmjene_akordi_txt_jedna_po_jedna(uz, restore, monkeypatch):
    """Čitanje, provjera i upis akordi.txt idu pod ključem pjesme: dva brza klika ne gube izmjenu."""
    from desktop import review
    c, p = uz
    seen = []

    def fake(text, *args):
        seen.append(review.chart_lock(p.training / SONG).locked())
        raise ValueError("stop")

    monkeypatch.setattr(review.uzpjesmu, "move_chord", fake)
    monkeypatch.setattr(review.uzpjesmu, "rename_word", fake)
    _post(c, "uz/move", {"data": _song_data(c), "sec": 0, "li": 0, "ci": 1, "word": 2})
    _post(c, "uz/word", {"data": _song_data(c), "sec": 0, "li": 0, "word": 1, "text": "x"})
    assert seen == [True, True]


# --- plan 2B: Poravnaj s vokalom iz pogleda Uz pjesmu ---

def test_tekst_pripremi_pise_tekst_txt(uz, restore):
    from tools.groundtruth import TEKST
    c, p = uz
    path = p.training / SONG / TEKST
    assert not path.exists()
    try:
        status, body = _post(c, "tekst/pripremi", {"data": _song_data(c)})
        assert status == 200, body
        assert body["tekst"] == "promijenjen" and "words" in body and "words_notice" in body
        assert path.read_text(encoding="utf-8") == ("[Strofa 1]\nprvi red teksta i jos dvije\n"
                                                   "[Strofa 2]\ndrugi red teksta i jos dvije\n")
        status, body = _post(c, "tekst/pripremi", {"data": _song_data(c)})
        assert status == 200 and body["tekst"] == "isti"
    finally:
        path.unlink(missing_ok=True)


def test_tekst_pripremi_odbija_neuskladjen_i_bez_teksta(uz, restore):
    from tools.groundtruth import TEKST
    c, p = uz
    data = _song_data(c)
    data["lines"][0]["lines"][0]["lyric"] = "stari tekst sa stranice"
    status, body = _post(c, "tekst/pripremi", {"data": data})
    assert status == 400 and "osvježi" in body["error"]
    data = _song_data(c)
    for sec in data["lines"]:
        for ln in sec["lines"]:
            ln["lyric"] = None
    status, body = _post(c, "tekst/pripremi", {"data": data})
    assert status == 400 and "Zalijepi tekst" in body["error"]
    assert not (p.training / SONG / TEKST).exists()


def test_tekst_lrc(with_times):
    c, p = with_times
    lrc = "[ti:x]\n[00:03.00]Prvi red teksta i jos dvije\n[00:40.00]nesto drugo\n[00:50.00]drugi red teksta i jos dvije\n"
    status, body = _post(c, "tekst/lrc", {"data": _song_data(c), "text": lrc})
    assert status == 200, body
    assert body["lrc"] == {"poklopljeno": 2, "stihova": 2}
    assert body["words"][0][0][0] == {"s": 3.0, "e": 10.833, "p": 1.0, "izvor": "lrc"}
    assert body["words"][0][0][1] is None and body["words"][1][0][0]["s"] == 50.0
    status, body = _post(c, "tekst/lrc", {"data": _song_data(c), "text": "[00:01.00]sasvim drugi tekst\n"})
    assert status == 400 and "Nijedan red" in body["error"]
    status, body = _post(c, "tekst/lrc", {"data": _song_data(c), "text": "obican tekst"})
    assert status == 400 and ".lrc" in body["error"]


# --- plan 2B: Zalijepi tekst u nacrt bez stihova (npr. nacrt iz GP-a) ---

INSTR_CHART = "[Intro]\n| Bm | F# | E | D |\n| Bm | F# | E | D |\n"


@pytest.fixture
def instr(tmp_path):
    p, s = _uz_server_with(tmp_path, INSTR_CHART)
    with make_client(s, dist=tmp_path / "nema") as c:
        yield c, p


def _uz_server_with(root, chart):
    p, _ = make_song(root, chart=chart)
    s = Settings([Source("training", "Trening", p.training, p.work, p.gt)], None)
    assert priprema.main([SONG, "--training", str(p.training), "--work", str(p.work), "--gt", str(p.gt)]) == 0
    return p, s


def test_zalijepi_odbija_nacrt_sa_stihovima(uz, restore):
    from tools.groundtruth import TEKST
    c, p = uz
    status, body = _post(c, "tekst/zalijepi", {"data": _song_data(c), "text": "novi tekst\n"})
    assert status == 400 and "već ima tekst" in body["error"]
    assert not (p.training / SONG / TEKST).exists()


def test_zalijepi_pa_akordi_iznad_rijeci(instr):
    from tools.groundtruth import TEKST
    from tools.rijeci import spremi
    from tools.tekst_pjesme import lyrics_sha, read_lyrics
    c, p = instr
    data = _song_data(c)
    status, body = _post(c, "tekst/zalijepi", {"data": data, "text": "[Strofa]\nprvi red\ndrugi red\n"})
    assert status == 200, body
    assert body == {"tekst": "ceka_poravnanje"}
    text = (p.training / SONG / TEKST).read_text(encoding="utf-8")
    assert read_lyrics(text).lines == ["prvi red", "drugi red"]
    assert "|" in (p.training / SONG / "akordi.txt").read_text(encoding="utf-8")  # akordi.txt još nije diran
    ch = [x for x in data["chords"] if x["c"] != "X"]
    words = [{"line": 0, "i": 0, "s": ch[0]["s"] + 0.05, "e": ch[0]["s"] + 0.4, "p": 0.9},
             {"line": 0, "i": 1, "s": ch[1]["s"] + 0.05, "e": ch[1]["s"] + 0.4, "p": 0.9},
             {"line": 1, "i": 0, "s": ch[2]["s"] + 0.05, "e": ch[2]["s"] + 0.4, "p": 0.9},
             {"line": 1, "i": 1, "s": ch[3]["s"] + 0.05, "e": ch[3]["s"] + 0.4, "p": 0.9}]
    spremi(p.work / SONG, {"tekst_sha": lyrics_sha(read_lyrics(text)), "words": words})
    status, body = _post(c, "tekst/akordi", {"data": _song_data(c)})
    assert status == 200, body
    lyr = [ln["lyric"] for sec in body["lines"] for ln in sec["lines"] if ln["lyric"]]
    assert lyr == ["prvi red", "drugi red"]
    first = next(ln for sec in body["lines"] for ln in sec["lines"] if ln["lyric"] == "prvi red")
    assert [lab for _, lab in first["chords"]] == [ch[0]["c"], ch[1]["c"]]
    assert body["words"] is not None


def test_zalijepi_lrc_odmah_stavlja_akorde(instr):
    from tools.groundtruth import TEKST
    c, p = instr
    data = _song_data(c)
    ch = [x for x in data["chords"] if x["c"] != "X"]
    lrc = f"[00:{ch[0]['s'] + 0.05:05.2f}]prvi red\n[00:{ch[2]['s'] + 0.05:05.2f}]drugi red\n"
    status, body = _post(c, "tekst/zalijepi", {"data": data, "text": lrc})
    assert status == 200, body
    assert [ln["lyric"] for sec in body["lines"] for ln in sec["lines"] if ln["lyric"]] == ["prvi red", "drugi red"]
    assert body["words"][0] is not None
    assert (p.training / SONG / TEKST).read_text(encoding="utf-8") == "prvi red\ndrugi red\n"


def test_tekst_akordi_bez_vremena(instr):
    c, _ = instr
    status, body = _post(c, "tekst/zalijepi", {"data": _song_data(c), "text": "prvi red\n"})
    assert status == 200
    status, body = _post(c, "tekst/akordi", {"data": _song_data(c)})
    assert status == 400 and "Poravnaj s vokalom" in body["error"]


def test_review_kaze_koji_je_vokal(with_times):
    import json as _json
    c, p = with_times
    assert c.get(BASE).json()["words_vokal"] is None
    path = p.work / SONG / "rijeci.json"
    d = _json.loads(path.read_text(encoding="utf-8"))
    path.write_text(_json.dumps({**d, "vokal_traka": "glavni"}), encoding="utf-8")
    assert c.get(BASE).json()["words_vokal"] == "glavni"


def test_rijeci_stih_ruta(with_times):
    c, _ = with_times
    status, body = _post(c, "rijeci/stih", {"data": _song_data(c), "sec": 1, "li": 0, "s": 9.0})
    assert status == 200, body
    assert body["words"][1][0][0] == {"s": 9.0, "e": 9.667, "p": 1.0, "izvor": "kucanje"}
    assert body["words"][1][0][1] is None and body["obrisano"] == 0
    status, body = _post(c, "rijeci/stih", {"data": _song_data(c), "sec": 1, "li": 0, "s": None})
    assert status == 200 and body["words"][1][0] == [None] * 6
    status, body = _post(c, "rijeci/stih", {"data": _song_data(c), "sec": 1, "li": 0, "s": 0.0})
    assert status == 400 and "prethodni stih" in body["error"]
