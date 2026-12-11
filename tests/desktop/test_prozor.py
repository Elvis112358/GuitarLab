"""Vlastiti prozor (pywebview): bez pywebviewa program pada nazad na preglednik; čekanje porta pri restartu."""
import socket
import sys

from fastapi.testclient import TestClient

from desktop.__main__ import wait_port_free
from desktop.prozor import run_window
from desktop.server import create_app
from desktop.settings import Settings
from tests.desktop.conftest import idle_queue


def test_without_webview_falls_back(monkeypatch):
    monkeypatch.setitem(sys.modules, "webview", None)  # uvoz diže ImportError
    assert run_window("http://127.0.0.1:1/", "GuitarLab") is False


def test_wait_port_free():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        free = s.getsockname()[1]
    assert wait_port_free(free, timeout=0.3) is True
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        assert wait_port_free(busy.getsockname()[1], timeout=0.3) is False


def test_bring_window_to_front_route(tmp_path):
    app = create_app(Settings(), None, 47801, tmp_path / "nema", jobs=idle_queue(tmp_path))
    c = TestClient(app, base_url="http://127.0.0.1:47801")
    assert c.post("/api/prozor/naprijed", json={}).json() == {"ok": False}
    shown = []
    app.state.show_window = lambda: shown.append(1)
    assert c.post("/api/prozor/naprijed", json={}).json() == {"ok": True} and shown == [1]


class FakeWebview:
    def __init__(self):
        self.started = {}

    def create_window(self, title, url, **kw):
        return object()

    def start(self, func=None, args=None, **kw):
        self.started = kw


def test_window_has_program_icon_and_keeps_storage(monkeypatch, tmp_path):
    fake = FakeWebview()
    monkeypatch.setitem(sys.modules, "webview", fake)
    icon = tmp_path / "g.ico"
    assert run_window("http://127.0.0.1:1/", "GuitarLab", icon=icon, storage=tmp_path / "wv") is True
    assert fake.started["icon"] == str(icon)
    assert fake.started["private_mode"] is False  # miks traka i izbor sloja vrata ostaju poslije zatvaranja
    assert fake.started["storage_path"] == str(tmp_path / "wv")


def test_identity_differs_per_program():
    from desktop.prozor import identity
    user, admin = identity(korisnik=True), identity(korisnik=False)
    assert user.app_id != admin.app_id
    assert user.icon.name == "guitarlab.ico" and admin.icon.name == "guitarlab-admin.ico"
    assert user.icon.is_file() and admin.icon.is_file()
    assert user.title == "GuitarLab" and admin.title == "GuitarLab Admin"


def test_set_app_id_never_raises(monkeypatch):
    from desktop import prozor
    monkeypatch.setattr(prozor.sys, "platform", "linux")
    prozor.set_app_id("GuitarLab.Admin")  # van Windowsa ne radi ništa
