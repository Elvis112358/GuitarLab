"""Ispravke korisnika kao podaci za trening: slanje, TRUSTED, isključivanje, admin pregled (404 za ostale)."""
from tests.server.conftest import auth
from tests.server.helpers import new_version

ADMIN = ("adm", "elvis@example.com", "Elvis")


def ispravka(**kw):
    body = {"model_verzija": "v4", "otisak_verzija": 1,
            "akordi": [{"od": 0.0, "do": 2.5, "akord": "Am"}, {"od": 2.5, "do": 5.0, "akord": "E7"}],
            "otisak": {"korak": 0.1, "chroma": [[0.1] * 12] * 50, "bas": [4] * 25 + [None] * 25},
            "youtube": "https://youtu.be/dQw4w9WgXcQ"}
    body.update(kw)
    return body


def test_ordinary_user_correction_waits_for_review(client):
    h = auth(client)
    r = client.post("/api/ispravke", json=ispravka(youtube="https://www.youtube.com/watch?v=dQw4w9WgXcQ"), headers=h)
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "na_pregledu"


def test_trusted_user_correction_is_reference_at_once(client):
    h, adm = auth(client), auth(client, *ADMIN)
    me = client.get("/api/me", headers=h).json()
    r = client.post(f"/api/admin/korisnici/{me['id']}", json={"trusted": True}, headers=adm)
    assert r.status_code == 200 and r.json()["trusted"] is True
    assert client.get("/api/me", headers=h).json()["trusted"] is True
    assert client.post("/api/ispravke", json=ispravka(), headers=h).json()["status"] == "referenca"


def test_user_who_turned_sending_off_is_refused(client):
    h = auth(client)
    assert client.patch("/api/me", json={"salje_ispravke": False}, headers=h).status_code == 200
    r = client.post("/api/ispravke", json=ispravka(), headers=h)
    assert r.status_code == 403 and "isključ" in r.json()["error"]


def test_correction_needs_login(client):
    assert client.post("/api/ispravke", json=ispravka()).status_code == 401


def test_correction_for_others_private_version_is_404(client):
    owner, other = auth(client), auth(client, "u2", "bojan@example.com", "Bojan")
    vid = new_version(client, owner, javno=False)
    assert client.post("/api/ispravke", json=ispravka(version_id=vid), headers=other).status_code == 404
    assert client.post("/api/ispravke", json=ispravka(version_id=vid), headers=owner).status_code == 201


def test_bad_corrections_are_400(client):
    h = auth(client)
    bad = [
        ispravka(akordi=[]),
        ispravka(akordi=[{"od": 3.0, "do": 2.0, "akord": "Am"}]),  # kraj prije početka
        ispravka(akordi=[{"od": 0, "do": 2, "akord": "Am"}, {"od": 1, "do": 3, "akord": "C"}]),  # preklapanje
        ispravka(akordi=[{"od": 0, "do": 2, "akord": ""}]),
        ispravka(otisak={"korak": 0.1, "chroma": [[0.1] * 11], "bas": [None]}),  # 11 brojeva
        ispravka(otisak={"korak": 0.1, "chroma": [[0.1] * 12] * 3, "bas": [1, 2]}),  # bas kraći
        ispravka(otisak={"korak": 0.1, "chroma": [[0.1] * 12], "bas": [12]}),  # bas je tonska klasa 0–11
        ispravka(otisak={"korak": 0, "chroma": [[0.1] * 12], "bas": [None]}),
        ispravka(otisak={"korak": 0.1, "chroma": [[0.1] * 12], "bas": [None], "audio": "UklGRg=="}),
        ispravka(otisak_verzija=0),
        ispravka(model_verzija=""),
        ispravka(youtube="https://example.com/x"),
        ispravka(zvuk="..."),
    ]
    for body in bad:
        r = client.post("/api/ispravke", json=body, headers=h)
        assert r.status_code == 400, (body, r.text)


def test_nan_in_fingerprint_is_400(client):
    h = auth(client)
    r = client.post("/api/ispravke", content=b'{"model_verzija": "v4", "otisak_verzija": 1, '
                    b'"akordi": [{"od": 0, "do": 1, "akord": "Am"}], '
                    b'"otisak": {"korak": 0.1, "chroma": [[NaN,0,0,0,0,0,0,0,0,0,0,0]], "bas": [null]}}',
                    headers={**h, "Content-Type": "application/json"})
    assert r.status_code == 400


def test_nan_in_beat_map_is_400(client):
    h = auth(client)
    vid = new_version(client, h)
    r = client.patch(f"/api/versions/{vid}", content=b'{"beat_map": {"taktovi": [0, 2], '
                     b'"chroma": [[NaN,0,0,0,0,0,0,0,0,0,0,0], [0,0,0,0,0,0,0,0,0,0,0,0]]}}',
                     headers={**h, "Content-Type": "application/json"})
    assert r.status_code == 400


def test_admin_routes_are_404_for_others(client):
    h = auth(client)
    assert client.get("/api/admin/ispravke", headers=h).status_code == 404
    assert client.post("/api/admin/korisnici/1", json={"trusted": True}, headers=h).status_code == 404
    assert client.get("/api/admin/ispravke").status_code == 401


def test_admin_reviews_corrections(client):
    h, adm = auth(client), auth(client, *ADMIN)
    cid = client.post("/api/ispravke", json=ispravka(), headers=h).json()["id"]
    lista = client.get("/api/admin/ispravke?status=na_pregledu", headers=adm).json()["ispravke"]
    assert [i["id"] for i in lista] == [cid]
    assert lista[0]["korisnik"]["email"] == "ana@example.com" and lista[0]["akorda"] == 2
    assert "otisak" not in lista[0]  # lista je lagana; otisak je u detalju
    full = client.get(f"/api/admin/ispravke/{cid}", headers=adm).json()
    assert len(full["otisak"]["chroma"]) == 50 and full["akordi"][1]["akord"] == "E7"
    r = client.post(f"/api/admin/ispravke/{cid}", json={"status": "referenca"}, headers=adm)
    assert r.status_code == 200 and r.json()["status"] == "referenca"
    assert client.get("/api/admin/ispravke?status=na_pregledu", headers=adm).json()["ispravke"] == []
    assert len(client.get("/api/admin/ispravke?status=referenca", headers=adm).json()["ispravke"]) == 1
    assert client.post(f"/api/admin/ispravke/{cid}", json={"status": "nesto"}, headers=adm).status_code == 400
    assert client.get("/api/admin/ispravke/999", headers=adm).status_code == 404
    assert client.get("/api/admin/ispravke?status=nesto", headers=adm).status_code == 400
