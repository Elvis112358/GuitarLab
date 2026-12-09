"""Vlastiti prozor programa (pywebview; na Windowsu WebView2, koji je već u Windowsu 10/11).

Prozor drži glavnu nit dok je otvoren; server radi u drugoj niti. Ako pywebview nije instaliran ili se prozor ne može
otvoriti, run_window vrati False i program se otvara u pregledniku kao ranije.
"""
from collections.abc import Callable


def run_window(url: str, title: str, on_ready: Callable[[object], None] | None = None) -> bool:
    """Otvori prozor na url i čekaj da se zatvori (True). False: prozor se ne može otvoriti."""
    try:
        import webview
    except Exception:
        return False
    try:
        window = webview.create_window(title, url, width=1440, height=920, min_size=(900, 600))
        webview.start(on_ready, window) if on_ready else webview.start()
    except Exception as e:  # nema WebView2, pokvaren pythonnet…
        print(f"Prozor se ne može otvoriti ({e}); otvaram preglednik", flush=True)
        return False
    return True


def bring_front(window) -> None:
    """Postojeći prozor naprijed (drugo pokretanje programa)."""
    window.restore()
    window.show()
    window.on_top = True  # Windows ne da prozoru da sam sebe stavi naprijed; ovo je uobičajeni zaobilazak
    window.on_top = False
