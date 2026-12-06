"""„Iz zajednice“ (admin program): povlačenje izvoza sa servera u keš, lista sa stanjima, uvoz u training/, odbacivanje."""
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from desktop.izvor import read_izvor, write_izvor
from desktop.library import SongRef
from desktop.settings import Settings, Source
from desktop.zajednica import dismiss, import_version, items, pull
from tests.desktop.test_objava import SRV, srv  # noqa: F401 (fixture)
from tests.server.helpers import doc as server_doc

YT = "https://youtu.be/dQw4w9WgXcQ"


def version(vid, naziv="Godine prolaze", izvodjac="Bajaga i Instruktori", revizija=1, trusted=False, glasova=0,
            doc=None, azurirano="2026-12-06T10:00:00+00:00"):
    return {"id": vid, "song": {"id": vid, "naziv": naziv, "izvodjac": izvodjac, "kljuc": f"{izvodjac}|{naziv}"},
            "vlasnik": {"id": 100 + vid, "ime": f"Korisnik {vid}", "trusted": trusted}, "javno": True,
            "tekst_javno": True, "tonalitet": "Am", "bpm": 120.0, "youtube": YT, "youtube_id": "dQw4w9WgXcQ",
            "youtube_naslov": f"Video {vid}", "revizija": revizija, "glasova": glasova, "azurirano": azurirano,
            "doc": doc or server_doc(), "beat_map": {"taktovi": [0, 2, 4]}, "ispravke": []}


class Cloud:
    """Lažni server: izvoz po stranicama; `pages[od]` je lista stranica za taj „od“."""
    server = SRV

    def __init__(self, pages):
        self.pages, self.calls = pages, []

    def status(self):
        return {"server": SRV, "prijavljen": True, "ime": "Elvis", "email": "elvis@example.com"}

    def request(self, method, path, body=None):
        assert method == "GET"
        u = urlsplit(path)
        assert u.path == "/api/admin/izvoz"
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        self.calls.append(q)
        pages = self.pages[q.get("od")]
        i = int(q.get("kursor", 0))
        page = dict(pages[i])
        page["kursor"] = str(i + 1) if i + 1 < len(pages) else None
        return page


def page(verzije, do="2026-12-06T12:00:00+00:00", ispravke=()):
    return {"verzije": verzije, "ispravke": list(ispravke), "do": do}


def setup(tmp_path):
    tr = Source("training", "Trening", tmp_path / "training", tmp_path / "work", tmp_path / "gt")
    tr.training.mkdir(parents=True)
    return Settings([tr], "training"), tr, tmp_path / "data" / "work" / "zajednica"


def test_pull_pages_and_remembers_do(tmp_path):
    _, _, d = setup(tmp_path)
    ispravka = {"id": 7, "version_id": 1, "user": {"id": 101, "ime": "K", "trusted": False}, "akordi": [],
                "otisak": {}, "status": "na_pregledu"}
    cloud = Cloud({None: [page([version(1)]), page([version(2, naziv="Druga")], ispravke=[ispravka])],
                   "2026-12-06T12:00:00+00:00": [page([version(1, revizija=2)], do="2026-12-07T09:00:00+00:00")]})
    assert pull(cloud, d) == {"nove": 2, "ukupno": 2}
    assert json.loads((d / "ispravke" / "7.json").read_text(encoding="utf-8"))["version_id"] == 1
    assert json.loads((d / "stanje.json").read_text(encoding="utf-8"))[SRV]["do"] == "2026-12-06T12:00:00+00:00"
    assert pull(cloud, d) == {"nove": 1, "ukupno": 2}
    assert cloud.calls[-1]["od"] == "2026-12-06T12:00:00+00:00"
    assert json.loads((d / "verzije" / "1.json").read_text(encoding="utf-8"))["revizija"] == 2


def test_items_states_and_order(tmp_path):
    settings, tr, d = setup(tmp_path)
    cloud = Cloud({None: [page([version(1, glasova=1), version(2, naziv="Druga", trusted=True),
                                version(3, naziv="Treća", revizija=3), version(4, naziv="Ljudi nije fer", izvodjac="Smak",
                                                                             revizija=2)])]})
    pull(cloud, d)
    import_version(settings, d, 1)
    import_version(settings, d, 3)
    write_izvor(SongRef("training:Bajaga i Instruktori - Treća", tr, "Bajaga i Instruktori - Treća"), revizija=2)
    own = tr.training / "Smak - Ljudi nije fer"  # svoja pjesma, objavljena iz programa (revizija 1 lokalno)
    own.mkdir()
    (own / "audio.mp3").write_bytes(b"ID3")
    (tr.work / "Smak - Ljudi nije fer").mkdir(parents=True)
    (tr.work / "Smak - Ljudi nije fer" / "objava.json").write_text(json.dumps(
        {"server": SRV, "email": "elvis@example.com", "version_id": 4, "revizija": 1}), encoding="utf-8")
    got = items(settings, cloud, d)
    assert [i["version_id"] for i in got] == [2, 1, 3, 4]  # TRUSTED prvo, pa glasovi
    by = {i["version_id"]: i for i in got}
    assert by[2]["stanje"] == "novo" and by[2]["song_id_lokalno"] is None and by[2]["vlasnik"]["trusted"] is True
    assert by[1]["stanje"] == "uvezeno" and by[1]["song_id_lokalno"] == "training:Bajaga i Instruktori - Godine prolaze"
    assert by[3]["stanje"] == "izmijenjeno"
    assert by[4]["stanje"] == "izmijenjeno" and by[4]["song_id_lokalno"] == "training:Smak - Ljudi nije fer"
    assert by[1]["youtube_naslov"] == "Video 1" and by[1]["ispravki"] == 0
    assert by[1]["audio"] is False and by[4]["audio"] is True and by[2]["audio"] is False  # uvezena čeka mp3


def test_items_hide_sinan(tmp_path):
    settings, _, d = setup(tmp_path)
    cloud = Cloud({None: [page([version(1), version(9, naziv="Još uvek seća me sve na tebe", izvodjac="Sinan Sakić")])]})
    pull(cloud, d)
    assert [i["version_id"] for i in items(settings, cloud, d)] == [1]
    with pytest.raises(ValueError, match="mjern"):
        import_version(settings, d, 9)


def test_import_writes_chart_and_izvor_without_names(tmp_path):
    settings, tr, d = setup(tmp_path)
    cloud = Cloud({None: [page([version(1)])]})
    pull(cloud, d)
    ref = import_version(settings, d, 1)
    assert ref.id == "training:Bajaga i Instruktori - Godine prolaze"
    chart = (ref.dir / "akordi.txt").read_text(encoding="utf-8")
    assert "[Strofa 1]" in chart and "Godine prolaze" in chart
    iz = read_izvor(ref)
    assert iz == {"server": SRV, "version_id": 1, "revizija": 1, "youtube": YT, "youtube_id": "dQw4w9WgXcQ",
                  "youtube_naslov": "Video 1", "vlasnik_id": 101}
    assert "Korisnik" not in (ref.dir / "izvor.json").read_text(encoding="utf-8")


def test_import_existing_folder(tmp_path):
    settings, tr, d = setup(tmp_path)
    pull(Cloud({None: [page([version(1), version(2)])]}), d)  # dvije verzije iste pjesme
    first = import_version(settings, d, 1)
    assert import_version(settings, d, 1) == first  # ista verzija: isti folder, ništa novo
    second = import_version(settings, d, 2)
    assert second.folder == "Bajaga i Instruktori - Godine prolaze (2)"
    mine = tr.training / "Smak - Ljudi nije fer"  # postojeći folder bez izvor.json (Elvisova pjesma)
    mine.mkdir()
    (mine / "akordi.txt").write_text("Am\n", encoding="utf-8")
    pull(Cloud({"2026-12-06T12:00:00+00:00": [page([version(3, naziv="Ljudi nije fer", izvodjac="Smak")])]}), d)
    third = import_version(settings, d, 3)
    assert third.folder == "Smak - Ljudi nije fer (2)" and (mine / "akordi.txt").read_text(encoding="utf-8") == "Am\n"


def test_import_bad_doc_explains(tmp_path):
    settings, tr, d = setup(tmp_path)
    bad = {"format": 1, "tonalitet": "Am", "dijelovi": [
        {"naziv": "Strofa", "instrumental": False, "taktovi": [{"akordi": ["Am"], "tekst": "A E"}]}]}
    pull(Cloud({None: [page([version(1, doc=bad)])]}), d)
    with pytest.raises(ValueError, match="Red"):
        import_version(settings, d, 1)
    assert not (tr.training / "Bajaga i Instruktori - Godine prolaze").exists()


def test_dismiss_persists(tmp_path):
    settings, _, d = setup(tmp_path)
    cloud = Cloud({None: [page([version(1)])]})
    pull(cloud, d)
    dismiss(d, SRV, 1)
    assert items(settings, cloud, d)[0]["stanje"] == "odbaceno"
    assert json.loads((d / "stanje.json").read_text(encoding="utf-8"))[SRV]["odbaceno"] == [1]


def program(tmp_path, srv, mode="admin"):
    from desktop.oblak import Oblak
    from desktop.runtime import Runtime
    from tests.desktop.conftest import make_client
    from tests.desktop.test_oblak import bridge
    settings, tr, _ = setup(tmp_path)
    rt = Runtime(mode, tmp_path, tmp_path / "data", tmp_path / "models", tmp_path / "g.json", server_url=SRV,
                 web_url="https://w.example")
    oblak = Oblak(SRV, tmp_path / "data" / "nalog.json", bridge(srv))
    return make_client(settings, dist=tmp_path / "nema", runtime=rt, oblak=oblak), tr


def connect(c, srv, email):
    from tests.server.conftest import login
    t = login(srv, email.split("@")[0], email, email.split("@")[0].title())
    refresh = srv.post("/api/auth/program", headers={"Authorization": f"Bearer {t['access']}"}).json()["refresh"]
    assert c.post("/api/nalog", json={"refresh": refresh}).status_code == 200


def test_routes_pull_list_import_dismiss(tmp_path, srv):
    from tests.server.conftest import auth
    from tests.server.helpers import new_version
    vid = new_version(srv, auth(srv))  # Ana objavi javnu verziju
    c, tr = program(tmp_path, srv)
    with c:
        assert c.post("/api/zajednica/povuci", json={}).status_code == 409
        connect(c, srv, "elvis@example.com")
        assert c.post("/api/zajednica/povuci", json={}).json() == {"nove": 1, "ukupno": 1}
        lista = c.get("/api/zajednica").json()
        assert lista["prijavljen"] is True and [s["stanje"] for s in lista["stavke"]] == ["novo"]
        r = c.post(f"/api/zajednica/{vid}/uvezi", json={})
        assert r.status_code == 200 and r.json()["song_id"] == "training:Bajaga i Instruktori - Godine prolaze"
        assert r.json()["folder"] == str(tr.training / "Bajaga i Instruktori - Godine prolaze")
        assert (tr.training / "Bajaga i Instruktori - Godine prolaze" / "akordi.txt").is_file()
        assert c.get("/api/zajednica").json()["stavke"][0]["stanje"] == "uvezeno"
        assert c.post(f"/api/zajednica/{vid}/odbaci", json={}).status_code == 200
        assert c.get("/api/zajednica").json()["stavke"][0]["stanje"] == "odbaceno"
        assert c.post("/api/zajednica/999/uvezi", json={}).status_code == 404


def test_routes_non_admin_account(tmp_path, srv):
    c, _ = program(tmp_path, srv)
    with c:
        connect(c, srv, "ana@example.com")
        r = c.post("/api/zajednica/povuci", json={})
        assert r.status_code == 403 and "admin" in r.json()["error"]


def test_routes_hidden_in_user_version(tmp_path, srv):
    c, _ = program(tmp_path, srv, "korisnik")
    with c:
        assert c.get("/api/zajednica").status_code == 404
