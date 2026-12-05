"""Pokretanje: ko drži port (naš server, drugi program, niko)."""
import socket
import threading
import time

import uvicorn

from desktop.__main__ import port_owner
from desktop.server import create_app
from desktop.settings import Settings
from tests.desktop.conftest import idle_queue


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_port_owner_free():
    assert port_owner(_free_port()) == "slobodan"


def test_port_owner_ours(tmp_path):
    port = _free_port()
    app = create_app(Settings(), None, port, tmp_path / "nema", jobs=idle_queue(tmp_path))
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    try:
        end = time.time() + 10
        while not srv.started and time.time() < end:
            time.sleep(0.05)
        assert port_owner(port) == "nas"
    finally:
        srv.should_exit = True
        t.join(timeout=10)


def test_port_owner_other():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen()
    port = s.getsockname()[1]

    def serve():
        try:
            conn, _ = s.accept()
            conn.sendall(b"nije http\r\n\r\n")
            conn.close()
        except OSError:
            pass
    threading.Thread(target=serve, daemon=True).start()
    try:
        assert port_owner(port) == "drugi"
    finally:
        s.close()
