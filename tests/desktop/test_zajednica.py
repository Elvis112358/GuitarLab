"""„Iz zajednice“ (admin program): povlačenje izvoza sa servera u keš, lista sa stanjima, uvoz u training/, odbacivanje."""
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from desktop.izvor import read_izvor, write_izvor
from desktop.library import SongRef
from desktop.settings import Settings, Source
from desktop.zajednica import cache_dir, dismiss, import_version, items, pull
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
    """Lažni server: izvoz kao lista stranica redom izmjena; kursor stranice n je "k<n>", a sljedeće povlačenje
    nastavlja od zadnjeg kursora (add dodaje nove stranice). Zadnja stranica nosi „aktivne“ (sve dosad, ili zadate)."""

    def __init__(self, pages, server=SRV, aktivne=None):
        self.pages, self.calls, self.server, self.aktivne = list(pages), [], server, aktivne

    def add(self, *pages, aktivne=None):
        self.pages += pages
        self.aktivne = aktivne

    def status(self):
        return {"server": self.server, "prijavljen": True, "ime": "Elvis", "email": "elvis@example.com"}

    def request(self, method, path, body=None):
        assert method == "GET"
        u = urlsplit(path)
        assert u.path == "/api/admin/izvoz"
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        self.calls.append(q)
        i = int(q["kursor"][1:]) + 1 if "kursor" in q else 0
        if i >= len(self.pages):
            return {"verzije": [], "ispravke": [], "kursor": q.get("kursor"), "vise": False, "aktivne": self._active()}
        out = {**self.pages[i], "kursor": f"k{i}", "vise": i + 1 < len(self.pages)}
        if not out["vise"]:
            out["aktivne"] = self._active()
        return out

    def _active(self):
        if self.aktivne is not None:
            return self.aktivne
        vs = {v["id"]: v for p in self.pages for v in p["verzije"]}
        return {"verzije": [{"id": v["id"], "revizija": v["revizija"], "glasova": v["glasova"],
                             "trusted": v["vlasnik"]["trusted"]} for v in vs.values()],
                "ispravke": [c["id"] for p in self.pages for c in p["ispravke"]]}


def page(verzije, ispravke=()):
    return {"verzije": verzije, "ispravke": list(ispravke)}


def setup(tmp_path):
    tr = Source("training", "Trening", tmp_path / "training", tmp_path / "work", tmp_path / "gt")
    tr.training.mkdir(parents=True)
    return Settings([tr], "training"), tr, tmp_path / "data" / "work" / "zajednica"


ISPRAVKA = {"id": 7, "version_id": 1, "user": {"id": 101, "ime": "K", "trusted": False}, "akordi": [],
            "otisak": {}, "status": "na_pregledu"}


def test_pull_pages_and_remembers_kursor(tmp_path):
    _, _, d = setup(tmp_path)
    cloud = Cloud([page([version(1)]), page([version(2, naziv="Druga")], ispravke=[ISPRAVKA])])
    assert pull(cloud, d) == {"nove": 2, "ukupno": 2}
    c = cache_dir(d, SRV)
    assert json.loads((c / "ispravke" / "7.json").read_text(encoding="utf-8"))["version_id"] == 1
    assert json.loads((d / "stanje.json").read_text(encoding="utf-8"))[SRV]["kursor"] == "k1"
    cloud.add(page([version(1, revizija=2)]))
    assert pull(cloud, d) == {"nove": 1, "ukupno": 2}
    assert cloud.calls[-1] == {"kursor": "k1"}
    assert json.loads((c / "verzije" / "1.json").read_text(encoding="utf-8"))["revizija"] == 2


def test_pull_old_state_with_do_continues_from_it(tmp_path):
    _, _, d = setup(tmp_path)
    d.mkdir(parents=True)
    (d / "stanje.json").write_text(json.dumps({SRV: {"do": "2026-12-06T12:00:00+00:00"}}), encoding="utf-8")
    cloud = Cloud([page([version(1)])])
    pull(cloud, d)
    assert cloud.calls[0] == {"od": "2026-12-06T12:00:00+00:00"}


def test_pull_drops_what_left_the_export_and_refreshes_votes(tmp_path):
    """I2: korisnik isključio trening ili sakrio verziju → nestaje iz keša; glasovi i TRUSTED se osvježe."""
    settings, _, d = setup(tmp_path)
    cloud = Cloud([page([version(1), version(2, naziv="Druga")], ispravke=[ISPRAVKA])])
    pull(cloud, d)
    cloud.add(aktivne={"verzije": [{"id": 1, "revizija": 1, "glasova": 5, "trusted": True}], "ispravke": []})
    pull(cloud, d)
    got = items(settings, cloud, d)
    assert [(i["version_id"], i["glasova"], i["vlasnik"]["trusted"], i["ispravki"]) for i in got] == [(1, 5, True, 0)]
    assert not (cache_dir(d, SRV) / "verzije" / "2.json").exists()
    assert not (cache_dir(d, SRV) / "ispravke" / "7.json").exists()


def test_cache_is_per_server(tmp_path):
    """I5: probni i pravi server imaju iste id-ove; keš i lista se ne miješaju."""
    settings, tr, d = setup(tmp_path)
    test = Cloud([page([version(1, naziv="Proba")])], server="http://127.0.0.1:8000")
    prod = Cloud([page([version(1)])])
    pull(test, d)
    pull(prod, d)
    assert [i["naziv"] for i in items(settings, test, d)] == ["Proba"]
    assert [i["naziv"] for i in items(settings, prod, d)] == ["Godine prolaze"]
    ref = import_version(settings, d, SRV, 1)
    assert read_izvor(ref)["server"] == SRV and ref.folder == "Bajaga i Instruktori - Godine prolaze"


def test_items_states_and_order(tmp_path):
    settings, tr, d = setup(tmp_path)
    cloud = Cloud([page([version(1, glasova=1), version(2, naziv="Druga", trusted=True),
                                version(3, naziv="Treća", revizija=3), version(4, naziv="Ljudi nije fer", izvodjac="Smak",
                                                                             revizija=2)])])
    pull(cloud, d)
    import_version(settings, d, SRV, 1)
    import_version(settings, d, SRV, 3)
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
    cloud = Cloud([page([version(1), version(9, naziv="Još uvek seća me sve na tebe", izvodjac="Sinan Sakić")])])
    pull(cloud, d)
    assert [i["version_id"] for i in items(settings, cloud, d)] == [1]
    with pytest.raises(ValueError, match="mjern"):
        import_version(settings, d, SRV, 9)


def test_import_writes_chart_and_izvor_without_names(tmp_path):
    settings, tr, d = setup(tmp_path)
    cloud = Cloud([page([version(1)])])
    pull(cloud, d)
    ref = import_version(settings, d, SRV, 1)
    assert ref.id == "training:Bajaga i Instruktori - Godine prolaze"
    chart = (ref.dir / "akordi.txt").read_text(encoding="utf-8")
    assert "[Strofa 1]" in chart and "Godine prolaze" in chart
    iz = read_izvor(ref)
    assert iz == {"server": SRV, "version_id": 1, "revizija": 1, "youtube": YT, "youtube_id": "dQw4w9WgXcQ",
                  "youtube_naslov": "Video 1", "vlasnik_id": 101}
    assert "Korisnik" not in (ref.dir / "izvor.json").read_text(encoding="utf-8")


def test_import_existing_folder(tmp_path):
    settings, tr, d = setup(tmp_path)
    cloud = Cloud([page([version(1), version(2)])])  # dvije verzije iste pjesme
    pull(cloud, d)
    first = import_version(settings, d, SRV, 1)
    assert import_version(settings, d, SRV, 1) == first  # ista verzija: isti folder, ništa novo
    second = import_version(settings, d, SRV, 2)
    assert second.folder == "Bajaga i Instruktori - Godine prolaze (2)"
    mine = tr.training / "Smak - Ljudi nije fer"  # postojeći folder bez izvor.json (Elvisova pjesma)
    mine.mkdir()
    (mine / "akordi.txt").write_text("Am\n", encoding="utf-8")
    cloud.add(page([version(3, naziv="Ljudi nije fer", izvodjac="Smak")]))
    pull(cloud, d)
    third = import_version(settings, d, SRV, 3)
    assert third.folder == "Smak - Ljudi nije fer (2)" and (mine / "akordi.txt").read_text(encoding="utf-8") == "Am\n"


def test_import_bad_doc_explains(tmp_path):
    settings, tr, d = setup(tmp_path)
    bad = {"format": 1, "tonalitet": "Am", "dijelovi": [
        {"naziv": "Strofa", "instrumental": False, "taktovi": [{"akordi": ["Am"], "tekst": "A E"}]}]}
    pull(Cloud([page([version(1, doc=bad)])]), d)
    with pytest.raises(ValueError, match="Red"):
        import_version(settings, d, SRV, 1)
    assert not (tr.training / "Bajaga i Instruktori - Godine prolaze").exists()


def test_dismiss_persists(tmp_path):
    settings, _, d = setup(tmp_path)
    cloud = Cloud([page([version(1)])])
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
