"""Pjesme i verzije: objava, vidljivost, tekst, revizije, jedna kartica po pjesmi u Zajednici."""
from tests.server.conftest import auth
from tests.server.helpers import doc, new_version


def test_create_and_read_version(client):
    h = auth(client)
    vid = new_version(client, h, bpm=120.5, youtube="https://www.youtube.com/watch?v=dQw4w9WgXcQ", tonalitet="Am",
                      beat_map={"taktovi": [0.5, 2.5, 4.5], "chroma": [[0.1] * 12] * 3})
    v = client.get(f"/api/versions/{vid}", headers=h).json()
    assert v["song"]["naziv"] == "Godine prolaze" and v["uloga"] == "vlasnik" and v["revizija"] == 1
    assert v["doc"]["dijelovi"][1]["taktovi"][0]["tekst"] == "Godine prolaze"
    assert v["bpm"] == 120.5 and v["glasova"] == 0 and v["beat_map"]["taktovi"] == [0.5, 2.5, 4.5]


def test_create_validates(client):
    h = auth(client)
    bad = [{"naziv": "", "izvodjac": "X", "doc": doc()},
           {"naziv": "A", "izvodjac": "X", "doc": {"format": 1}},
           {"naziv": "A", "izvodjac": "X", "doc": doc(), "youtube": "https://zlo.example/v"},
           {"naziv": "A", "izvodjac": "X", "doc": doc(), "beat_map": {"taktovi": [2, 1]}},
           {"naziv": "A", "izvodjac": "X", "doc": doc(), "audio": "abc"}]
    for body in bad:
        assert client.post("/api/versions", json=body, headers=h).status_code == 400, body
    assert client.post("/api/versions", json={"naziv": "A", "izvodjac": "X", "doc": doc()}).status_code == 401


def test_private_version_is_404_for_others(client):
    h = auth(client)
    vid = new_version(client, h, javno=False)
    other = auth(client, "u2", "bojan@example.com", "Bojan")
    assert client.get(f"/api/versions/{vid}", headers=other).status_code == 404
    assert client.get(f"/api/versions/{vid}").status_code == 404
    assert client.get(f"/api/versions/{vid}", headers=h).status_code == 200


def test_lyrics_hidden_when_not_public(client):
    h = auth(client)
    vid = new_version(client, h, tekst_javno=False)
    anon = client.get(f"/api/versions/{vid}").json()
    assert anon["doc"]["dijelovi"][1]["taktovi"][0] == {"akordi": ["Am"], "tekst": ""}
    assert anon["uloga"] is None
    assert client.get(f"/api/versions/{vid}", headers=h).json()["doc"]["dijelovi"][1]["taktovi"][0]["tekst"]


def test_only_owner_edits_doc_and_stale_base_is_409(client):
    h = auth(client)
    vid = new_version(client, h)
    other = auth(client, "u2", "bojan@example.com", "Bojan")
    assert client.put(f"/api/versions/{vid}/doc", json={"doc": doc("Dm"), "osnova": 1}, headers=other).status_code == 403
    r = client.put(f"/api/versions/{vid}/doc", json={"doc": doc("Dm"), "osnova": 1, "poruka": "uvod u d-molu"}, headers=h)
    assert r.status_code == 200 and r.json()["revizija"] == 2
    assert client.put(f"/api/versions/{vid}/doc", json={"doc": doc("Em"), "osnova": 1}, headers=h).status_code == 409
    revs = client.get(f"/api/versions/{vid}/revisions", headers=h).json()["revizije"]
    assert [x["broj"] for x in revs] == [2, 1] and revs[0]["poruka"] == "uvod u d-molu"


def test_revert_makes_new_revision(client):
    h = auth(client)
    vid = new_version(client, h)
    client.put(f"/api/versions/{vid}/doc", json={"doc": doc("Dm"), "osnova": 1}, headers=h)
    r = client.post(f"/api/versions/{vid}/revert", json={"broj": 1}, headers=h)
    assert r.status_code == 200 and r.json()["revizija"] == 3
    v = client.get(f"/api/versions/{vid}", headers=h).json()
    assert v["doc"]["dijelovi"][0]["taktovi"][0]["akordi"] == ["Am"]
    assert client.get(f"/api/versions/{vid}/revisions/2", headers=h).json()["doc"]["dijelovi"][0]["taktovi"][0]["akordi"] == ["Dm"]
    assert client.post(f"/api/versions/{vid}/revert", json={"broj": 9}, headers=h).status_code == 404


def test_patch_and_delete(client):
    h = auth(client)
    vid = new_version(client, h)
    r = client.patch(f"/api/versions/{vid}", json={"javno": False, "bpm": 99}, headers=h)
    assert r.status_code == 200 and r.json()["javno"] is False and r.json()["bpm"] == 99
    assert client.patch(f"/api/versions/{vid}", json={"owner_id": 5}, headers=h).status_code == 400
    assert client.delete(f"/api/versions/{vid}", headers=h).status_code == 200
    assert client.get(f"/api/versions/{vid}", headers=h).status_code == 404


def test_community_one_card_per_song_ranked_by_best_version(client):
    a = auth(client)
    b = auth(client, "u2", "bojan@example.com", "Bojan")
    c3 = auth(client, "u3", "cica@example.com", "Cica")
    v1 = new_version(client, a, "Godine prolaze", "Bajaga i Instruktori")
    v2 = new_version(client, b, "godine  prolaze", "bajaga i instruktori")  # ista pjesma, drugačije napisana
    v3 = new_version(client, b, "Ljudi nije fer", "Smak")
    new_version(client, c3, "Tajna", "Neko", javno=False)  # privatna se ne vidi
    for h in (a, c3):
        assert client.put("/api/votes", json={"vrsta": "verzija", "id": v2}, headers=h).status_code == 200
    client.put("/api/votes", json={"vrsta": "verzija", "id": v3}, headers=c3)
    songs = client.get("/api/songs").json()["pjesme"]
    assert [(s["naziv"], s["verzija"], s["glasova"], s["verzija_id"]) for s in songs] == [
        ("Godine prolaze", 2, 2, v2), ("Ljudi nije fer", 1, 1, v3)]
    assert [s["naziv"] for s in client.get("/api/songs?q=SMAK").json()["pjesme"]] == ["Ljudi nije fer"]
    detail = client.get(f"/api/songs/{songs[0]['id']}").json()
    assert [v["id"] for v in detail["verzije"]] == [v2, v1]


def test_my_versions(client):
    h = auth(client)
    vid = new_version(client, h, javno=False)
    mine = client.get("/api/my/versions", headers=h).json()["verzije"]
    assert [v["id"] for v in mine] == [vid] and mine[0]["uloga"] == "vlasnik"


def test_new_version_after_deleting_the_newest_one(client):
    h = auth(client)
    vid = new_version(client, h)
    assert client.delete(f"/api/versions/{vid}", headers=h).status_code == 200
    new_version(client, h, naziv="Druga pjesma")


def test_malformed_body_is_400_with_error(client):
    h = auth(client)
    r = client.post("/api/versions", content=b"[1, 2]", headers={**h, "Content-Type": "application/json"})
    assert r.status_code == 400 and set(r.json()) == {"error"}
    r = client.post("/api/versions", content=b"{nije json", headers={**h, "Content-Type": "application/json"})
    assert r.status_code == 400 and set(r.json()) == {"error"}
