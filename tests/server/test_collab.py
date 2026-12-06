"""Saradnja: poziv, prijedlozi po taktu, usvajanje (nova revizija), sukobi, zastarjeli prijedlog, obavještenja."""
from tests.server.conftest import auth
from tests.server.helpers import doc, new_version


def setup(client):
    owner = auth(client)
    collab = auth(client, "u2", "bojan@example.com", "Bojan")
    collab2 = auth(client, "u3", "cica@example.com", "Cica")
    vid = new_version(client, owner, javno=False)
    for email, h in (("bojan@example.com", collab), ("CICA@example.com ", collab2)):
        assert client.post(f"/api/versions/{vid}/collaborators", json={"email": email}, headers=owner).status_code == 200
        assert client.post(f"/api/versions/{vid}/collaborators/prihvati", headers=h).status_code == 200
    return owner, collab, collab2, vid


def test_invite_needs_existing_account_and_owner(client):
    owner = auth(client)
    vid = new_version(client, owner)
    assert client.post(f"/api/versions/{vid}/collaborators", json={"email": "niko@example.com"}, headers=owner).status_code == 404
    other = auth(client, "u2", "bojan@example.com", "Bojan")
    assert client.post(f"/api/versions/{vid}/collaborators", json={"email": "ana@example.com"}, headers=other).status_code == 403
    assert client.post(f"/api/versions/{vid}/collaborators/prihvati", headers=other).status_code == 404


def test_invited_collaborator_sees_private_version_and_owner_is_notified(client):
    owner, collab, _, vid = setup(client)
    v = client.get(f"/api/versions/{vid}", headers=collab).json()
    assert v["uloga"] == "kolaborator"
    kinds = [n["vrsta"] for n in client.get("/api/notifications", headers=owner).json()["obavjestenja"]]
    assert kinds.count("kolaborator_prihvatio") == 2
    names = [k["ime"] for k in client.get(f"/api/versions/{vid}/collaborators", headers=owner).json()["kolaboratori"]]
    assert sorted(names) == ["Bojan", "Cica"]


def test_proposal_accepted_creates_revision_and_rejects_rival(client):
    owner, collab, collab2, vid = setup(client)
    p1 = client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 1, "novi": ["C", "Em"],
                                                              "obrazlozenje": "bas ide na E"}, headers=collab)
    assert p1.status_code == 201 and p1.json()["stari"] == ["C", "G"]
    p2 = client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 1, "novi": ["C", "G7"]}, headers=collab2)
    other_bar = client.post(f"/api/versions/{vid}/proposals", json={"dio": 1, "takt": 0, "novi": ["A7"]}, headers=collab2)
    assert client.post(f"/api/proposals/{p1.json()['id']}/usvoji", headers=collab).status_code == 403
    r = client.post(f"/api/proposals/{p1.json()['id']}/usvoji", headers=owner)
    assert r.status_code == 200 and r.json()["revizija"] == 2
    v = client.get(f"/api/versions/{vid}", headers=owner).json()
    assert v["doc"]["dijelovi"][0]["taktovi"][1]["akordi"] == ["C", "Em"]
    mine = client.get(f"/api/versions/{vid}/proposals", headers=collab2).json()["prijedlozi"]
    status = {p["id"]: p["status"] for p in mine}
    assert status == {p2.json()["id"]: "odbijen", other_bar.json()["id"]: "na_cekanju"}
    assert len(client.get(f"/api/versions/{vid}/proposals", headers=owner).json()["prijedlozi"]) == 3
    assert client.post(f"/api/proposals/{p1.json()['id']}/usvoji", headers=owner).status_code == 409  # već odlučeno
    kinds = [n["vrsta"] for n in client.get("/api/notifications", headers=collab2).json()["obavjestenja"]]
    assert "prijedlog_odbijen" in kinds


def test_stale_proposal_after_owner_edit_is_409(client):
    owner, collab, _, vid = setup(client)
    p = client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 0, "novi": ["A7"]}, headers=collab).json()
    client.put(f"/api/versions/{vid}/doc", json={"doc": doc("Dm"), "osnova": 1}, headers=owner)
    r = client.post(f"/api/proposals/{p['id']}/usvoji", headers=owner)
    assert r.status_code == 409 and "zastario" in r.json()["error"]
    v = client.get(f"/api/versions/{vid}", headers=owner).json()
    assert v["doc"]["dijelovi"][0]["taktovi"][0]["akordi"] == ["Dm"] and v["revizija"] == 2


def test_proposal_rules(client):
    owner, collab, _, vid = setup(client)
    assert client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 0, "novi": ["Dm"]}, headers=owner).status_code == 403
    assert client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 9, "novi": ["Dm"]}, headers=collab).status_code == 400
    assert client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 0, "novi": ["Am"]}, headers=collab).status_code == 400
    assert client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 0, "novi": ["A m"]}, headers=collab).status_code == 400
    p = client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 0, "novi": ["Dm"]}, headers=collab).json()
    r = client.post(f"/api/proposals/{p['id']}/odbij", json={"razlog": "uho kaže Am"}, headers=owner)
    assert r.status_code == 200 and r.json()["status"] == "odbijen" and r.json()["razlog"] == "uho kaže Am"
    stranger = auth(client, "u4", "dado@example.com", "Dado")
    assert client.get(f"/api/versions/{vid}/proposals", headers=stranger).status_code == 404  # privatna verzija


def test_collaborator_can_leave_and_owner_can_remove(client):
    owner, collab, collab2, vid = setup(client)
    ids = {k["ime"]: k["id"] for k in client.get(f"/api/versions/{vid}/collaborators", headers=owner).json()["kolaboratori"]}
    assert client.delete(f"/api/versions/{vid}/collaborators/{ids['Bojan']}", headers=collab).status_code == 200
    assert client.delete(f"/api/versions/{vid}/collaborators/{ids['Cica']}", headers=owner).status_code == 200
    assert client.get(f"/api/versions/{vid}", headers=collab).status_code == 404


def test_proposal_is_stale_when_bars_shift_even_if_chords_match(client):
    owner, collab, _, vid = setup(client)
    p = client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 1, "novi": ["Em"]}, headers=collab).json()
    d = doc()
    d["dijelovi"][0]["taktovi"].insert(1, {"akordi": ["C", "G"]})  # takt 1 je sad drugi takt, s istim akordima
    assert client.put(f"/api/versions/{vid}/doc", json={"doc": d, "osnova": 1}, headers=owner).status_code == 200
    r = client.post(f"/api/proposals/{p['id']}/usvoji", headers=owner)
    assert r.status_code == 409 and "zastario" in r.json()["error"]


def test_proposal_survives_unrelated_edit_elsewhere(client):
    owner, collab, _, vid = setup(client)
    p = client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 1, "novi": ["Em"]}, headers=collab).json()
    d = doc()
    d["dijelovi"][1]["taktovi"][0]["akordi"] = ["Dm"]  # drugi dio
    assert client.put(f"/api/versions/{vid}/doc", json={"doc": d, "osnova": 1}, headers=owner).status_code == 200
    assert client.post(f"/api/proposals/{p['id']}/usvoji", headers=owner).status_code == 200


def test_my_proposals_lists_waiting_on_my_versions_and_my_own(client):
    owner, collab, _, vid = setup(client)
    p = client.post(f"/api/versions/{vid}/proposals", json={"dio": 0, "takt": 1, "novi": ["Em"]}, headers=collab).json()
    mine = client.get("/api/my/proposals", headers=owner).json()
    assert [x["id"] for x in mine["na_cekanju"]] == [p["id"]] and mine["moji"] == []
    assert mine["na_cekanju"][0]["pjesma"] == {"naziv": "Godine prolaze", "izvodjac": "Bajaga i Instruktori"}
    theirs = client.get("/api/my/proposals", headers=collab).json()
    assert theirs["na_cekanju"] == [] and [x["status"] for x in theirs["moji"]] == ["na_cekanju"]
    client.post(f"/api/proposals/{p['id']}/odbij", json={}, headers=owner)
    assert client.get("/api/my/proposals", headers=owner).json()["na_cekanju"] == []
    assert client.get("/api/my/proposals").status_code == 401
