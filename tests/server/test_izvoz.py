"""Admin izvoz javnih verzija i ispravki za trening: samo admin, bez opt-out korisnika, od, redoslijed, kursor."""
import time

from tests.server.conftest import auth
from tests.server.helpers import new_version
from tests.server.test_ispravke import ispravka

IZVOZ = "/api/admin/izvoz"


def admin(c):
    return auth(c, "adm", "elvis@example.com", "Elvis")


def ids(r):
    return [v["id"] for v in r.json()["verzije"]]


def test_izvoz_only_admin(client):
    new_version(client, auth(client))
    assert client.get(IZVOZ, headers=auth(client)).status_code == 404  # kao ostale admin rute: ne otkriva se
    assert client.get(IZVOZ).status_code == 401
    r = client.get(IZVOZ, headers=admin(client))
    assert r.status_code == 200 and len(r.json()["verzije"]) == 1


def test_izvoz_since(client):
    h, a = auth(client), admin(client)
    stara = new_version(client, h)
    do = client.get(IZVOZ, headers=a).json()["do"]
    time.sleep(0.01)
    nova = new_version(client, h, naziv="Druga")
    assert ids(client.get(IZVOZ, params={"od": do}, headers=a)) == [nova]
    assert stara in ids(client.get(IZVOZ, headers=a))
    assert client.get(IZVOZ, params={"od": "nije vrijeme"}, headers=a).status_code == 400


def test_izvoz_skips_private_and_opted_out(client):
    ana, marko, a = auth(client), auth(client, "u2", "marko@example.com", "Marko"), admin(client)
    javna = new_version(client, ana)
    new_version(client, ana, naziv="Privatna", javno=False)
    markova = new_version(client, marko, naziv="Markova")
    assert client.post("/api/ispravke", json=ispravka(version_id=markova), headers=marko).status_code == 201
    od = "2000-01-01T00:00:00+00:00"
    r = client.get(IZVOZ, params={"od": od}, headers=a).json()
    assert sorted(v["id"] for v in r["verzije"]) == sorted([javna, markova]) and len(r["ispravke"]) == 1
    assert client.patch("/api/me", json={"salje_ispravke": False}, headers=marko).status_code == 200
    r = client.get(IZVOZ, params={"od": od}, headers=a).json()
    assert [v["id"] for v in r["verzije"]] == [javna] and r["ispravke"] == []


def test_izvoz_order(client):
    ana, marko, a = auth(client), auth(client, "u2", "marko@example.com", "Marko"), admin(client)
    jedna = new_version(client, ana, naziv="Jedna")
    popularna = new_version(client, ana, naziv="Popularna")
    markova = new_version(client, marko, naziv="Markova")
    assert client.put("/api/votes", json={"vrsta": "verzija", "id": popularna}, headers=marko).status_code == 200
    assert ids(client.get(IZVOZ, headers=a)) == [popularna, markova, jedna]
    uid = client.get("/api/me", headers=marko).json()["id"]
    assert client.post(f"/api/admin/korisnici/{uid}", json={"trusted": True}, headers=a).status_code == 200
    r = client.get(IZVOZ, headers=a).json()
    assert [v["id"] for v in r["verzije"]] == [markova, popularna, jedna]
    assert r["verzije"][0]["vlasnik"]["trusted"] is True and r["verzije"][1]["glasova"] == 1


def test_izvoz_paging(client):
    h, a = auth(client), admin(client)
    prva, druga = new_version(client, h), new_version(client, h, naziv="Druga")
    p1 = client.get(IZVOZ, params={"limit": 1}, headers=a).json()
    assert len(p1["verzije"]) == 1 and p1["kursor"]
    p2 = client.get(IZVOZ, params={"limit": 1, "kursor": p1["kursor"]}, headers=a).json()
    assert {p1["verzije"][0]["id"], p2["verzije"][0]["id"]} == {prva, druga}
    assert p2["kursor"] is None and p1["do"] == p2["do"]
    assert client.get(IZVOZ, params={"limit": 0}, headers=a).status_code == 400
    assert client.get(IZVOZ, params={"kursor": "x"}, headers=a).status_code == 400


def test_izvoz_doc_has_lyrics_and_details(client):
    h, a = auth(client), admin(client)
    vid = new_version(client, h, tekst_javno=False)
    v = client.get(IZVOZ, headers=a).json()["verzije"][0]
    assert v["id"] == vid and v["doc"]["dijelovi"][1]["taktovi"][0]["tekst"] == "Godine prolaze"
    assert v["song"]["kljuc"] and v["youtube_id"] == "dQw4w9WgXcQ" and v["youtube_naslov"] == "Naslov dQw4w9WgXcQ"
    assert "uloga" not in v and "moj_glas" not in v and "email" not in v["vlasnik"]


def test_izvoz_corrections_full(client):
    h, a = auth(client), admin(client)
    vid = new_version(client, h)
    assert client.post("/api/ispravke", json=ispravka(version_id=vid), headers=h).status_code == 201
    r = client.get(IZVOZ, headers=a).json()
    c = r["ispravke"][0]
    assert c["version_id"] == vid and c["akordi"] and c["otisak"]["chroma"] and c["youtube_id"] == "dQw4w9WgXcQ"
    assert c["status"] == "na_pregledu" and "email" not in c["user"]
    assert r["verzije"][0]["ispravke"] == [c["id"]]
