"""python -m desktop [--port 47800|47801] [--admin-json admin.json] [--settings guitarlab.json] [--config cfg.json] [--no-browser] [--korisnik]

Pokrene GuitarLab za računar na 127.0.0.1 i otvori ga u pregledniku. Ako program već radi, samo otvori preglednik.
--korisnik (ili korisnik.json pored koda, u instalaciji): korisnička verzija, vidi desktop/runtime.py.
"""
import argparse
import json
import logging
import socket
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path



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
    from desktop.logovi import fatal, setup_headless
    from desktop.runtime import MARKER, data_dir
    from desktop.server import ROOT
    args = sys.argv[1:] if argv is None else argv
    user = "--korisnik" in args or (ROOT / MARKER).is_file()
    setup_headless(data_dir(), "guitarlab.log" if user else "guitarlab-admin.log")  # pythonw: nema konzole
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m desktop", description="GuitarLab za računar")
    ap.add_argument("--port", type=int, help="zadano 47800 (korisnik) ili 47801 (admin)")
    ap.add_argument("--settings", type=Path, help="zadano guitarlab.json (admin) ili u folderu podataka (korisnik)")
    ap.add_argument("--config", type=Path)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--korisnik", action="store_true", help="korisnička verzija (modeli po manifestu, bez pregleda)")
    ap.add_argument("--admin-json", type=Path, help="admin instalacija: repo, server, web i port")
    a = ap.parse_args(argv)

    from desktop.runtime import detect
    from desktop.settings import DEFAULT, USER_DEFAULT, load_settings
    from engine.config import load_config
    try:
        rt = detect(ROOT, force_user=a.korisnik, admin_json=a.admin_json)
    except ValueError as e:
        fatal(f"Greška: {e}")
        return 1
    port = a.port or rt.port
    url = f"http://127.0.0.1:{port}/"
    owner = port_owner(port)
    if owner == "nas":
        print(f"GuitarLab već radi: {url}")
        if not a.no_browser:
            webbrowser.open(url)
        return 0
    if owner == "drugi":
        fatal(f"Port {port} je zauzet drugim programom; pokreni s --port <broj>")
        return 1

    import uvicorn

    from desktop.server import create_app
    try:
        if rt.korisnik:
            settings = load_settings(a.settings or rt.settings_path, rt.data, default=USER_DEFAULT)
        else:
            settings = load_settings(a.settings or rt.settings_path, ROOT, default=DEFAULT)
        cfg = load_config(a.config)
    except (ValueError, FileNotFoundError) as e:
        fatal(f"Greška: {e}")
        return 1
    app = create_app(settings, cfg, port, runtime=rt)
    logging.basicConfig(stream=sys.stderr, level=logging.WARNING)  # i bez konzole (log_config=None)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=None))
    app.state.shutdown = lambda: setattr(server, "should_exit", True)  # poslije pokretanja nove instalacije
    app.state.sistem.refresh()  # manifest modela i nova verzija programa, u pozadini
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
