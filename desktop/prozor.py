"""Vlastiti prozor programa (pywebview; na Windowsu WebView2, koji je već u Windowsu 10/11).

Prozor drži glavnu nit dok je otvoren; server radi u drugoj niti. Ako pywebview nije instaliran ili se prozor ne može
otvoriti, run_window vrati False i program se otvara u pregledniku kao ranije.
"""
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

IKONE = Path(__file__).resolve().parent / "ikone"


@dataclass(frozen=True)
class Identity:
    """Po čemu Windows razlikuje dva programa: oba su pythonw.exe, pa bez ovoga dijele Pythonovu ikonu u traci zadataka."""
    app_id: str  # AppUserModelID; isti je na prečici iz instalacije (tools/paket.py)
    title: str
    icon: Path


def identity(korisnik: bool) -> Identity:
    if korisnik:
        return Identity("GuitarLab.Program", "GuitarLab", IKONE / "guitarlab.ico")
    return Identity("GuitarLab.Admin", "GuitarLab Admin", IKONE / "guitarlab-admin.ico")


def set_app_id(app_id: str) -> None:
    """Prozor ide u vlastitu grupu u traci zadataka, s ikonom prečice, a ne pod Python."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception as e:
        print(f"AppUserModelID nije postavljen: {e}", flush=True)


def run_window(url: str, title: str, on_ready: Callable[[object], None] | None = None, icon: Path | None = None,
               storage: Path | None = None) -> bool:
    """Otvori prozor na url i čekaj da se zatvori (True). False: prozor se ne može otvoriti.

    storage: folder za localStorage prozora (miks traka, izbor sloja vrata); bez njega pywebview sve zaboravi."""
    try:
        import webview
    except Exception:
        return False
    try:
        window = webview.create_window(title, url, width=1440, height=920, min_size=(900, 600))
        opts = {"icon": str(icon) if icon else None}
        if storage:
            opts.update(private_mode=False, storage_path=str(storage))
        webview.start(on_ready, window, **opts) if on_ready else webview.start(**opts)
    except Exception as e:  # nema WebView2, pokvaren pythonnet…
        print(f"Prozor se ne može otvoriti ({e}); otvaram preglednik", flush=True)
        return False
    return True


def watch_window(window) -> None:
    """Pamti je li prozor minimiziran (restore() bi i uvećan prozor vratio na normalnu veličinu)."""
    window._gl_minimized = False

    def state(minimized: bool):
        return lambda *_: setattr(window, "_gl_minimized", minimized)
    window.events.minimized += state(True)
    window.events.restored += state(False)
    window.events.maximized += state(False)


def bring_front(window) -> None:
    """Postojeći prozor naprijed (drugo pokretanje programa)."""
    try:
        if getattr(window, "_gl_minimized", False):
            window.restore()
        window.show()
        window.on_top = True  # Windows ne da prozoru da sam sebe stavi naprijed; ovo je uobičajeni zaobilazak
        window.on_top = False
    except Exception as e:  # prozor se zatvara: drugo pokretanje samo ne dobije prozor naprijed
        print(f"Prozor nije doveden naprijed: {e}", flush=True)
