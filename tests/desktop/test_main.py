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


def test_main_user_flag_starts_user_mode(tmp_path):
    # Korisnička verzija iz repozitorija (--korisnik): podaci u GUITARLAB_DATA, /api/info kaže „korisnik“.
    import json
    import os
    import subprocess
    import sys
    import urllib.request
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    port = _free_port()
    env = dict(os.environ, GUITARLAB_DATA=str(tmp_path / "data"), HOME=str(tmp_path), USERPROFILE=str(tmp_path),
               PYTHONIOENCODING="utf-8")
    p = subprocess.Popen([sys.executable, "-m", "desktop", "--korisnik", "--no-browser", "--port", str(port)],
                         cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        end = time.time() + 30
        info = None
        while time.time() < end and info is None:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/info", timeout=2) as r:
                    info = json.loads(r.read())
            except OSError:
                time.sleep(0.2)
        assert info and info["nacin"] == "korisnik" and info["modeli"]["spremno"] is False, p.stderr
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/songs", timeout=5) as r:
            assert json.loads(r.read())["songs"] == []
    finally:
        p.kill()
        p.wait(timeout=10)


def test_bad_admin_json_stops_with_error(tmp_path, capsys):
    from desktop.__main__ import main
    bad = tmp_path / "admin.json"
    bad.write_text("{", encoding="utf-8")
    assert main(["--admin-json", str(bad), "--no-browser"]) == 1
    assert "admin.json" in capsys.readouterr().err


def test_user_mode_isolates_child_environment():
    from desktop.__main__ import isolate_env
    env = {"PYTHONPATH": "C:/tudje", "PYTHONHOME": "C:/py", "PATH": "x"}
    isolate_env(env)
    assert env == {"PATH": "x", "PYTHONNOUSERSITE": "1"}
