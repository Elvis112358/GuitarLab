"""Server sluša samo našu stranicu: Host/Origin, tip i veličina tijela."""
import pytest

from tests.desktop.conftest import make_client


def test_ping(client):
    assert client.get("/api/ping").json() == {"app": "guitarlab"}


@pytest.mark.parametrize("headers", [{"Host": "evil.example"}, {"Origin": "https://evil.example"},
                                     {"Origin": "http://127.0.0.1:9999"}, {"Host": "127.0.0.1:9999"}])
def test_foreign_requests_get_403(client, headers):
    r = client.get("/api/ping", headers=headers)
    assert r.status_code == 403 and "error" in r.json()


def test_localhost_host_and_origin_allowed(client):
    r = client.get("/api/ping", headers={"Host": "localhost:47800", "Origin": "http://localhost:47800"})
    assert r.status_code == 200


def test_post_json_ok(client):
    assert client.post("/api/ping", json={}).json() == {"ok": True}


def test_post_requires_json(client):
    r = client.post("/api/ping", content=b"x", headers={"Content-Type": "text/plain"})
    assert r.status_code == 415


def test_post_too_big(client):
    r = client.post("/api/ping", content=b"{}", headers={"Content-Type": "application/json",
                                                         "Content-Length": "8000001"})
    assert r.status_code == 413


def test_index_without_build_explains(client):
    r = client.get("/")
    assert r.status_code == 200 and "npm run build" in r.text


def test_index_served_from_dist(tmp_path):
    (tmp_path / "index.html").write_text("<title>GuitarLab</title>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "a.js").write_text("x=1", encoding="utf-8")
    with make_client(dist=tmp_path) as c:
        assert "GuitarLab" in c.get("/").text
        assert c.get("/assets/a.js").text == "x=1"
        assert c.get("/api/nema").status_code == 404


def test_index_not_cached_after_rebuild(tmp_path):
    """Poslije novog builda preglednik mora uzeti novi index.html (imena assets fajlova se mijenjaju)."""
    (tmp_path / "index.html").write_text("<title>GuitarLab</title>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "a-123.js").write_text("x=1", encoding="utf-8")
    with make_client(dist=tmp_path) as c:
        assert c.get("/").headers["cache-control"] == "no-cache"
        assert c.get("/index.html").headers["cache-control"] == "no-cache"
        assert "no-cache" not in c.get("/assets/a-123.js").headers.get("cache-control", "")
