"""python -m desktop [--port 47800] [--settings guitarlab.json] [--config cfg.json] [--no-browser]

Pokrene GuitarLab za računar na 127.0.0.1 i otvori ga u pregledniku. Ako program već radi, samo otvori preglednik.
"""
import argparse
import json
import socket
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

PORT = 47800


def port_owner(port: int) -> str:
    """„nas“ (GuitarLab već radi), „drugi“ (port drži drugi program) ili „slobodan“."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            pass
    except OSError:
        return "slobodan"
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=2) as r:
            return "nas" if json.loads(r.read()).get("app") == "guitarlab" else "drugi"
    except Exception:
        return "drugi"


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    from desktop.server import ROOT
    ap = argparse.ArgumentParser(prog="python -m desktop", description="GuitarLab za računar")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--settings", type=Path, default=ROOT / "guitarlab.json")
    ap.add_argument("--config", type=Path)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    url = f"http://127.0.0.1:{a.port}/"
    owner = port_owner(a.port)
    if owner == "nas":
        print(f"GuitarLab već radi: {url}")
        if not a.no_browser:
            webbrowser.open(url)
        return 0
    if owner == "drugi":
        print(f"Port {a.port} je zauzet drugim programom; pokreni s --port <broj>", file=sys.stderr)
        return 1

    import uvicorn

    from desktop.server import create_app
    from desktop.settings import load_settings
    from engine.config import load_config
    try:
        settings, cfg = load_settings(a.settings, ROOT), load_config(a.config)
    except (ValueError, FileNotFoundError) as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    server = uvicorn.Server(uvicorn.Config(create_app(settings, cfg, a.port), host="127.0.0.1", port=a.port,
                                           log_level="warning"))
    if not a.no_browser:
        def open_when_ready():
            while not server.started and not server.should_exit:
                threading.Event().wait(0.1)
            if server.started:
                webbrowser.open(url)
        threading.Thread(target=open_when_ready, daemon=True).start()
    print(f"GuitarLab: {url}  (Ctrl+C za kraj)", flush=True)
    server.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
