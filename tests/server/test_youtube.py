"""YouTube link verzije: obavezan, provjeren preko oEmbed (lažni provjerivač), ID i naslov se čuvaju."""
from server.youtube import video_id
from tests.server.conftest import auth
from tests.server.helpers import doc, new_version

ID = "dQw4w9WgXcQ"


def body(**kw):
    return {"naziv": "Godine prolaze", "izvodjac": "Bajaga", "doc": doc(), "javno": True, **kw}


def test_video_id_variants():
    for url in (f"https://youtu.be/{ID}?si=abc", f"https://www.youtube.com/shorts/{ID}",
                f"https://m.youtube.com/watch?v={ID}&t=30", f"https://music.youtube.com/watch?v={ID}&list=PL1",
                f"https://www.youtube.com/embed/{ID}", f"https://www.youtube.com/watch?feature=share&v={ID}"):
        assert video_id(url) == ID, url
    assert video_id("https://www.youtube.com/playlist?list=PL1") is None
    assert video_id("https://example.com/watch?v=dQw4w9WgXcQ") is None
    assert video_id(f"https://youtu.be/{ID}x") is None


def test_create_requires_youtube(client):
    r = client.post("/api/versions", json=body(), headers=auth(client))
    assert r.status_code == 400 and "YouTube" in r.json()["error"]


def test_create_saves_id_and_title(client):
    h = auth(client)
    r = client.post("/api/versions", json=body(youtube=f"https://youtu.be/{ID}?si=x"), headers=h)
    assert r.status_code == 201, r.text
    v = client.get(f"/api/versions/{r.json()['id']}", headers=h).json()
    assert v["youtube_id"] == ID and v["youtube_naslov"] == f"Naslov {ID}"


def test_missing_video_400(client):
    r = client.post("/api/versions", json=body(youtube="https://youtu.be/nepostoji01"), headers=auth(client))
    assert r.status_code == 400 and r.json()["error"] == "Video ne postoji ili nije javan"


def test_unavailable_503_creates_nothing(client):
    r = client.post("/api/versions", json=body(youtube="https://youtu.be/padaservis1"), headers=auth(client))
    assert r.status_code == 503 and "pokušaj ponovo" in r.json()["error"]
    assert client.get("/api/songs").json() == {"pjesme": []}


def test_patch_rechecks(client):
    h = auth(client)
    vid = new_version(client, h)
    r = client.patch(f"/api/versions/{vid}", json={"youtube": "https://youtu.be/nepostoji01"}, headers=h)
    assert r.status_code == 400
    assert client.get(f"/api/versions/{vid}", headers=h).json()["youtube_id"] == ID
    r = client.patch(f"/api/versions/{vid}", json={"youtube": "https://youtu.be/abcdefghijk"}, headers=h)
    assert r.status_code == 200 and r.json()["youtube_naslov"] == "Naslov abcdefghijk"


def test_patch_cannot_remove_youtube(client):
    h = auth(client)
    vid = new_version(client, h)
    assert client.patch(f"/api/versions/{vid}", json={"youtube": None}, headers=h).status_code == 400


def test_ispravka_requires_youtube(client):
    from tests.server.test_ispravke import ispravka

    h = auth(client)
    bez = {k: v for k, v in ispravka().items() if k != "youtube"}
    assert client.post("/api/ispravke", json=bez, headers=h).status_code == 400
    r = client.post("/api/ispravke", json=ispravka(youtube=f"https://youtu.be/{ID}"), headers=h)
    assert r.status_code == 201, r.text


def _oembed_error(monkeypatch, code):
    import urllib.error
    import urllib.request

    def fake(req, timeout):
        raise urllib.error.HTTPError(req.full_url, code, "x", {}, None)
    monkeypatch.setattr(urllib.request, "urlopen", fake)


def test_verifier_accepts_video_with_embedding_disabled(monkeypatch):
    """oEmbed vraća 401 kad izdavač isključi ugrađivanje (npr. Bajaga, Godine prolaze): video postoji."""
    from server.youtube import youtube_verifier
    _oembed_error(monkeypatch, 401)
    assert youtube_verifier(f"https://www.youtube.com/watch?v={ID}") == ID


def test_verifier_missing_on_404(monkeypatch):
    import pytest
    from server.youtube import YoutubeMissing, youtube_verifier
    _oembed_error(monkeypatch, 404)
    with pytest.raises(YoutubeMissing):
        youtube_verifier(f"https://www.youtube.com/watch?v={ID}")
