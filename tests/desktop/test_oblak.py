"""Program kao klijent servera: preuzimanje naloga od weba, rotacija tokena, odjava, istekla prijava."""
import json

import pytest
from fastapi.testclient import TestClient

from desktop.oblak import Oblak, OblakError
from server.main import create_app as server_app
from tests.server.conftest import fake_google, fake_youtube, login
from tests.server.conftest import settings as server_settings

SRV = "https://srv.example"


@pytest.fixture
def srv():
    with TestClient(server_app(server_settings(), verify_google=fake_google, verify_youtube=fake_youtube)) as c:
        yield c


def bridge(c: TestClient):
    """Transport programa preko TestClienta servera (bez mreže)."""
    def transport(method, url, headers, body):
        assert url.startswith(SRV + "/api/")
        r = c.request(method, url.removeprefix(SRV), content=body, headers=headers)
        return r.status_code, r.json()
    return transport


def program_token(srv) -> str:
    t = login(srv)
    r = srv.post("/api/auth/program", headers={"Authorization": f"Bearer {t['access']}"})
    return r.json()["refresh"]


def test_connect_rotates_and_stores_only_in_file(srv, tmp_path):
    o = Oblak(SRV, tmp_path / "nalog.json", bridge(srv))
    given = program_token(srv)
    st = o.connect(given)
    assert st == {"server": SRV, "prijavljen": True, "ime": "Ana", "email": "ana@example.com"}
    saved = json.loads((tmp_path / "nalog.json").read_text(encoding="utf-8"))
    assert saved["refresh"] != given  # odmah zamijenjen
    assert srv.post("/api/auth/refresh", json={"refresh": given}).status_code == 401  # predani više ne vrijedi
    assert "refresh" not in o.status()


def test_request_refreshes_expired_access(srv, tmp_path):
    o = Oblak(SRV, tmp_path / "nalog.json", bridge(srv))
    o.connect(program_token(srv))
    o._access = "istekao.token"
    assert o.request("GET", "/api/me")["email"] == "ana@example.com"
    # novi program (npr. poslije ponovnog pokretanja) čita nalog iz fajla
    o2 = Oblak(SRV, tmp_path / "nalog.json", bridge(srv))
    assert o2.request("GET", "/api/me")["ime"] == "Ana"


def test_logout_revokes_and_forgets(srv, tmp_path):
    o = Oblak(SRV, tmp_path / "nalog.json", bridge(srv))
    o.connect(program_token(srv))
    saved = json.loads((tmp_path / "nalog.json").read_text(encoding="utf-8"))["refresh"]
    o.logout()
    assert not (tmp_path / "nalog.json").exists() and o.status()["prijavljen"] is False
    assert srv.post("/api/auth/refresh", json={"refresh": saved}).status_code == 401


def test_revoked_on_server_means_logged_out(srv, tmp_path):
    o = Oblak(SRV, tmp_path / "nalog.json", bridge(srv))
    o.connect(program_token(srv))
    saved = json.loads((tmp_path / "nalog.json").read_text(encoding="utf-8"))["refresh"]
    srv.post("/api/auth/logout", json={"refresh": saved})
    o._access = None
    with pytest.raises(OblakError) as e:
        o.request("GET", "/api/me")
    assert e.value.status == 401 and "prijavi" in str(e.value)
    assert o.status()["prijavljen"] is False


def test_bad_token_and_disabled_server(srv, tmp_path):
    o = Oblak(SRV, tmp_path / "nalog.json", bridge(srv))
    with pytest.raises(OblakError) as e:
        o.connect("nije-token")
    assert e.value.status == 401 and not (tmp_path / "nalog.json").exists()
    off = Oblak(None, tmp_path / "nalog.json")
    assert off.status() == {"server": None, "prijavljen": False}
    with pytest.raises(OblakError):
        off.connect("x")


def test_server_errors_pass_through(srv, tmp_path):
    o = Oblak(SRV, tmp_path / "nalog.json", bridge(srv))
    o.connect(program_token(srv))
    with pytest.raises(OblakError) as e:
        o.request("GET", "/api/versions/999")
    assert e.value.status == 404 and str(e.value) == "Nema te verzije"


def test_unreachable_server_is_503(tmp_path):
    o = Oblak("http://127.0.0.1:9", tmp_path / "nalog.json")
    with pytest.raises(OblakError) as e:
        o.connect("x")
    assert e.value.status == 503


def test_token_kept_in_memory_if_file_write_fails(srv, tmp_path, monkeypatch):
    import desktop.oblak as ob
    real, calls = ob.replace_file, {"n": 0}

    def locked_once(src, dst):
        calls["n"] += 1
        if calls["n"] == 1:
            raise PermissionError("fajl je zaključan")
        real(src, dst)
    monkeypatch.setattr(ob, "replace_file", locked_once)
    o = Oblak(SRV, tmp_path / "nalog.json", bridge(srv))
    assert o.connect(program_token(srv))["prijavljen"] is True  # rotiran token nije izgubljen
    o._access = None
    assert o.request("GET", "/api/me")["ime"] == "Ana"
    assert json.loads((tmp_path / "nalog.json").read_text(encoding="utf-8"))["refresh"]


def test_redirect_is_refused_and_token_not_forwarded(tmp_path):
    import http.server
    import threading

    from desktop.oblak import urllib_transport
    seen = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.path, self.headers.get("Authorization")))
            if self.path == "/api/me":
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/drugdje")
                self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with pytest.raises(OblakError):
            urllib_transport("GET", f"http://127.0.0.1:{srv.server_port}/api/me", {"Authorization": "Bearer t"}, None)
    finally:
        srv.shutdown()
    assert [p for p, _ in seen] == ["/api/me"]
