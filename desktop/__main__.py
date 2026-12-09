"""python -m desktop [--port 47800|47801] [--admin-json admin.json] [--settings guitarlab.json] [--config cfg.json] [--no-browser] [--korisnik]

Pokrene GuitarLab za računar na 127.0.0.1 i otvori ga u pregledniku. Ako program već radi, samo otvori preglednik.
--korisnik (ili korisnik.json pored koda, u instalaciji): korisnička verzija, vidi desktop/runtime.py.
"""
import argparse
import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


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


def wait_port_free(port: int, timeout: float) -> bool:
    """Čekaj da niko ne sluša na portu (stari program se gasi poslije povlačenja koda)."""
    end = time.monotonic() + timeout
    while True:
        if port_owner(port) == "slobodan":
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(0.2)


def bring_running_to_front(port: int) -> bool:
    """Drugo pokretanje: zamoli program koji već radi da pokaže svoj prozor. False: nema prozora (preglednik)."""
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/prozor/naprijed", data=b"{}", method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return bool(json.loads(r.read()).get("ok"))
    except Exception:
        return False


def isolate_env(env=os.environ) -> None:
    """Korisnička verzija: poslovi nasljeđuju samo Python iz instalacije (ne PYTHONPATH ni korisnikove pakete)."""
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    env["PYTHONNOUSERSITE"] = "1"


def instance_lock(port: int):
    """Samo jedan proces po portu se pokreće (admin zna graditi frontend desetine sekundi prije nego zauzme port).
    Vrati ručku zaključavanja ili None ako ga drugi proces već drži. Van Windowsa nema zaključavanja."""
    if sys.platform != "win32":
        return True
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    handle = k32.CreateMutexW(None, False, f"Local\\GuitarLab-{port}")
    if not handle:
        return True  # bez zaključavanja radi kao ranije
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        k32.CloseHandle(ctypes.c_void_p(handle))
        return None
    return handle


def release_lock(handle) -> None:
    if sys.platform == "win32" and handle not in (None, True):
        import ctypes
        ctypes.WinDLL("kernel32").CloseHandle(ctypes.c_void_p(handle))


def main(argv=None) -> int:
    from desktop import logovi
    from desktop.runtime import MARKER, data_dir
    args = sys.argv[1:] if argv is None else argv
    user = "--korisnik" in args or (ROOT / MARKER).is_file()
    if user:
        isolate_env()
    try:
        logovi.setup_headless(data_dir(), "guitarlab.log" if user else "guitarlab-admin.log")  # pythonw: nema konzole
    except OSError:
        pass  # bez loga, ali poruka o grešci i dalje radi
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        return _run(args)
    except Exception:  # svaka greška pri pokretanju ide u log i u poruku na ekranu, i kod uvoza (npr. paket koji fali)
        import traceback
        logovi.fatal("GuitarLab se ne može pokrenuti:\n\n" + traceback.format_exc())
        return 1


def _run(args: list[str]) -> int:
    from desktop import logovi
    fatal = logovi.fatal
    ap = argparse.ArgumentParser(prog="python -m desktop", description="GuitarLab za računar")
    ap.add_argument("--port", type=int, help="zadano 47800 (korisnik) ili 47801 (admin)")
    ap.add_argument("--settings", type=Path, help="zadano guitarlab.json (admin) ili u folderu podataka (korisnik)")
    ap.add_argument("--config", type=Path)
    ap.add_argument("--no-browser", action="store_true", help="samo server, bez prozora i preglednika")
    ap.add_argument("--preglednik", action="store_true", help="otvori u pregledniku umjesto u vlastitom prozoru")
    ap.add_argument("--cekaj-port", action="store_true", help="sačekaj da stari program oslobodi port (restart)")
    ap.add_argument("--korisnik", action="store_true", help="korisnička verzija (modeli po manifestu, bez pregleda)")
    ap.add_argument("--admin-json", type=Path, help="admin instalacija: repo, server, web i port")
    a = ap.parse_args(args)

    from desktop.prozor import bring_front, identity, run_window, set_app_id, watch_window
    from desktop.runtime import data_dir, detect
    from desktop.server import create_app, launch_detached
    from desktop.settings import DEFAULT, USER_DEFAULT, load_settings
    from engine.config import load_config
    try:
        rt = detect(ROOT, force_user=a.korisnik, admin_json=a.admin_json)
    except ValueError as e:
        fatal(f"Greška: {e}")
        return 1
    port = a.port or rt.port
    url = f"http://127.0.0.1:{port}/"
    lock = instance_lock(port)
    if a.cekaj_port:  # restart: stari proces još drži port i zaključavanje
        end = time.monotonic() + 20
        wait_port_free(port, timeout=20)
        while lock is None and time.monotonic() < end:
            time.sleep(0.2)
            lock = instance_lock(port)
    elif lock is None:  # drugi proces se upravo pokreće (npr. gradi frontend): sačekaj ga i pokaži njegov prozor
        end = time.monotonic() + 300
        while port_owner(port) != "nas" and time.monotonic() < end:
            time.sleep(0.5)
    owner = port_owner(port)
    if owner == "nas":
        print(f"GuitarLab već radi: {url}")
        if not a.no_browser and (a.preglednik or not bring_running_to_front(port)):
            webbrowser.open(url)
        return 0
    if owner == "drugi":
        fatal(f"Port {port} je zauzet drugim programom; pokreni s --port <broj>")
        return 1

    if not rt.korisnik and (ROOT / "app" / "package.json").is_file():
        from desktop.frontend import build, needs_build
        if needs_build(ROOT / "app"):
            print("Gradim prikaz programa (npm run build)…", flush=True)
            try:
                build(ROOT / "app")
            except RuntimeError as e:
                fatal(f"Prikaz programa nije izgrađen, koristim zadnji izgrađeni.\n\n{e}")

    import uvicorn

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
    window = {}

    def shutdown():  # poslije pokretanja nove instalacije ili povlačenja koda: gasi server i zatvara prozor
        server.should_exit = True
        if "w" in window:
            window["w"].destroy()

    def restart():  # novi proces čeka da ovaj oslobodi port
        launch_detached([sys.executable, "-m", "desktop", *[x for x in args if x != "--cekaj-port"], "--cekaj-port"])
        shutdown()

    def on_window(w):
        window["w"] = w
        watch_window(w)
        app.state.show_window = lambda: bring_front(w)

    app.state.shutdown, app.state.restart = shutdown, restart
    app.state.sistem.refresh()  # manifest modela i nova verzija programa, u pozadini
    print(f"GuitarLab: {url}  (Ctrl+C za kraj)", flush=True)
    if a.no_browser:
        server.run()
        return 0
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started and not server.should_exit and thread.is_alive():
        threading.Event().wait(0.1)
    if not server.started:
        fatal(f"GuitarLab se nije pokrenuo na portu {port}")
        return 1
    who = identity(rt.korisnik)
    set_app_id(who.app_id)
    storage = data_dir() / ("webview" if rt.korisnik else "webview-admin")
    if a.preglednik or not run_window(url, who.title, on_ready=on_window, icon=who.icon, storage=storage):
        webbrowser.open(url)
        thread.join()
        return 0
    server.should_exit = True  # prozor zatvoren: program se gasi
    thread.join(timeout=15)
    return 0


if __name__ == "__main__":
    sys.exit(main())
