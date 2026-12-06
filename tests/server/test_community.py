"""Zajednica: komentari, glasovi za komentare, kolekcije (privatna, javna, zajednička), obavještenja."""
from tests.server.conftest import auth
from tests.server.helpers import new_version


def test_comments_and_votes(client):
    owner = auth(client)
    other = auth(client, "u2", "bojan@example.com", "Bojan")
    vid = new_version(client, owner)
    c = client.post(f"/api/versions/{vid}/comments", json={"dio": 1, "takt": 0, "tekst": "Ovdje je A7"}, headers=other)
    assert c.status_code == 201
    cid = c.json()["id"]
    assert client.put("/api/votes", json={"vrsta": "komentar", "id": cid}, headers=other).status_code == 400  # svoje
    assert client.put("/api/votes", json={"vrsta": "komentar", "id": cid}, headers=owner).json() == {"glasova": 1, "moj_glas": True}
    assert client.put("/api/votes", json={"vrsta": "komentar", "id": cid}, headers=owner).json()["glasova"] == 1  # jednom
    lst = client.get(f"/api/versions/{vid}/comments").json()["komentari"]
    assert lst[0]["tekst"] == "Ovdje je A7" and lst[0]["glasova"] == 1 and lst[0]["autor"]["ime"] == "Bojan"
    assert client.delete(f"/api/votes/komentar/{cid}", headers=owner).json()["glasova"] == 0
    assert client.post(f"/api/versions/{vid}/comments", json={"tekst": ""}, headers=other).status_code == 400
    assert client.post(f"/api/versions/{vid}/comments", json={"tekst": "x"}).status_code == 401
    kinds = [n["vrsta"] for n in client.get("/api/notifications", headers=owner).json()["obavjestenja"]]
    assert "komentar" in kinds
    stranger = auth(client, "u3", "cica@example.com", "Cica")
    assert client.delete(f"/api/comments/{cid}", headers=stranger).status_code == 404
    assert client.delete(f"/api/comments/{cid}", headers=owner).status_code == 200  # vlasnik verzije može


def test_no_comments_or_votes_on_private_version_of_others(client):
    owner = auth(client)
    vid = new_version(client, owner, javno=False)
    other = auth(client, "u2", "bojan@example.com", "Bojan")
    assert client.post(f"/api/versions/{vid}/comments", json={"tekst": "x"}, headers=other).status_code == 404
    assert client.put("/api/votes", json={"vrsta": "verzija", "id": vid}, headers=other).status_code == 404


def test_collections_visibility(client):
    a = auth(client)
    b = auth(client, "u2", "bojan@example.com", "Bojan")
    c3 = auth(client, "u3", "cica@example.com", "Cica")
    vid = new_version(client, a)
    priv = client.post("/api/collections", json={"naziv": "Za probu"}, headers=a).json()
    pub = client.post("/api/collections", json={"naziv": "Najbolje", "vidljivost": "javna"}, headers=a).json()
    shared = client.post("/api/collections", json={"naziv": "Bend", "vidljivost": "zajednicka"}, headers=a).json()
    assert client.post("/api/collections", json={"naziv": "X", "vidljivost": "tajna"}, headers=a).status_code == 400
    for col in (priv, pub, shared):
        assert client.post(f"/api/collections/{col['id']}/items", json={"verzija": vid}, headers=a).status_code == 200
    assert client.get(f"/api/collections/{priv['id']}", headers=b).status_code == 404
    assert client.get(f"/api/collections/{pub['id']}").json()["verzije"][0]["id"] == vid
    assert client.get(f"/api/collections/{shared['id']}", headers=b).status_code == 404
    assert client.post(f"/api/collections/{shared['id']}/members", json={"email": "bojan@example.com"}, headers=a).status_code == 200
    assert client.get(f"/api/collections/{shared['id']}", headers=b).status_code == 200
    vb = new_version(client, b, "Druga", "Neko")
    assert client.post(f"/api/collections/{shared['id']}/items", json={"verzija": vb}, headers=b).status_code == 200
    assert client.post(f"/api/collections/{pub['id']}/items", json={"verzija": vb}, headers=b).status_code == 403
    assert client.get(f"/api/collections/{shared['id']}", headers=c3).status_code == 404
    assert [x["naziv"] for x in client.get("/api/collections", headers=b).json()["kolekcije"]] == ["Bend"]
    assert client.delete(f"/api/collections/{priv['id']}", headers=a).status_code == 200


def test_notifications_mark_read(client):
    owner = auth(client)
    other = auth(client, "u2", "bojan@example.com", "Bojan")
    vid = new_version(client, owner)
    client.put("/api/votes", json={"vrsta": "verzija", "id": vid}, headers=other)
    n = client.get("/api/notifications", headers=owner).json()
    assert n["neprocitano"] == 1 and n["obavjestenja"][0]["vrsta"] == "glas"
    client.post("/api/notifications/procitano", json={}, headers=owner)
    assert client.get("/api/notifications", headers=owner).json()["neprocitano"] == 0
    assert client.get("/api/notifications", headers=other).json()["obavjestenja"] == []
