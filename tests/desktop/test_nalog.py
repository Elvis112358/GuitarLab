"""Lokalni API naloga: web stranica (samo s web_url) predaje nalog programu; sve ostalo ostaje samo za program."""
import json

import pytest
from fastapi.testclient import TestClient

from desktop import __version__
from desktop.oblak import Oblak
from desktop.runtime import Runtime
from server.main import create_app as server_app
from tests.desktop.conftest import make_client
from tests.desktop.test_oblak import SRV, bridge, program_token
from tests.server.conftest import fake_google, fake_youtube
from tests.server.conftest import settings as server_settings

WEB = "https://guitarlab.example"


@pytest.fixture
def srv():
    with TestClient(server_app(server_settings(), verify_google=fake_google, verify_youtube=fake_youtube)) as c:
        yield c


@pytest.fixture
def app(tmp_path, srv):
    rt = Runtime("admin", tmp_path, tmp_path, tmp_path / "models", tmp_path / "g.json", server_url=SRV, web_url=WEB)
    oblak = Oblak(SRV, tmp_path / "nalog.json", bridge(srv))
    with make_client(dist=tmp_path / "nema", runtime=rt, oblak=oblak) as c:
        yield c


def test_web_sees_ping_with_cors(app):
    r = app.get("/api/ping", headers={"Origin": WEB})
    assert r.status_code == 200 and r.json() == {"app": "guitarlab", "verzija": __version__}
    assert r.headers["access-control-allow-origin"] == WEB and "Origin" in r.headers["vary"]


def test_preflight_allows_private_network_only_for_web(app):
    h = {"Origin": WEB, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type",
         "Access-Control-Request-Private-Network": "true"}
    r = app.options("/api/nalog", headers=h)
    assert r.status_code == 204
    assert r.headers["access-control-allow-origin"] == WEB
    assert r.headers["access-control-allow-private-network"] == "true"
    assert "POST" in r.headers["access-control-allow-methods"]
    assert app.options("/api/nalog", headers={**h, "Origin": "https://evil.example"}).status_code == 403
    assert app.options("/api/songs", headers=h).status_code == 403


def test_web_hands_account_to_program(app, srv, tmp_path):
    r = app.post("/api/nalog", json={"refresh": program_token(srv)}, headers={"Origin": WEB})
    assert r.status_code == 200, r.text
    assert r.json()["prijavljen"] is True and r.json()["ime"] == "Ana" and "refresh" not in r.text
    assert r.headers["access-control-allow-origin"] == WEB
    st = app.get("/api/nalog").json()
    assert st["prijavljen"] and st["web"] == WEB and st["server"] == SRV and "refresh" not in json.dumps(st)


def test_other_origins_and_other_routes_are_refused(app, srv):
    token = program_token(srv)
    assert app.post("/api/nalog", json={"refresh": token}, headers={"Origin": "https://evil.example"}).status_code == 403
    assert app.get("/api/songs", headers={"Origin": WEB}).status_code == 403
    assert app.post("/api/nalog/odjava", json={}, headers={"Origin": WEB}).status_code == 403
    assert app.get("/api/nalog").json()["prijavljen"] is False


def test_program_page_logs_out(app, srv):
    app.post("/api/nalog", json={"refresh": program_token(srv)}, headers={"Origin": WEB})
    assert app.post("/api/nalog/odjava", json={}).json()["prijavljen"] is False


def test_bad_token_is_401_with_error(app):
    r = app.post("/api/nalog", json={"refresh": "nije"}, headers={"Origin": WEB})
    assert r.status_code == 401 and "error" in r.json()
    assert app.post("/api/nalog", json={"nesto": 1}).status_code == 400


def test_without_web_url_no_cors(tmp_path):
    with make_client(dist=tmp_path / "nema") as c:
        assert c.get("/api/ping", headers={"Origin": WEB}).status_code == 403
        assert c.get("/api/nalog").json()["server"] is None


def test_web_url_with_path_still_matches_browser_origin(tmp_path):
    rt = Runtime("admin", tmp_path, tmp_path, tmp_path / "m", tmp_path / "g.json", server_url=SRV,
                 web_url="https://Elvis.github.io:443/guitarlab/")
    with make_client(dist=tmp_path / "nema", runtime=rt) as c:
        r = c.get("/api/ping", headers={"Origin": "https://elvis.github.io"})
        assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "https://elvis.github.io"
        assert c.get("/api/ping", headers={"Origin": "https://elvis.github.io.evil.example"}).status_code == 403
