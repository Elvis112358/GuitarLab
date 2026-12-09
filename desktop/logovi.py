"""Rad bez konzole (pythonw.exe iz prečice): sys.stdout i sys.stderr su None, pa izlaz ide u
<podaci>/logs/guitarlab.log, a greška zbog koje se program ne pokrene pokaže se u poruci na ekranu."""
import sys
from pathlib import Path

MAX_LOG = 5 * 1024 * 1024
_headless = False


def setup_headless(data: Path, name: str = "guitarlab.log") -> Path | None:
    """Bez konzole: preusmjeri stdout i stderr u log (stari iznad 5 MB postaje guitarlab.1.log) i vrati putanju."""
    global _headless
    if sys.stdout is not None and sys.stderr is not None:
        return None
    _headless = True
    logs = Path(data) / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    log = logs / name
    if log.is_file() and log.stat().st_size > MAX_LOG:
        try:
            log.replace(log.with_name(log.stem + ".1" + log.suffix))
        except OSError:
            pass  # drugi proces (drugo pokretanje, restart) još piše u log: rotira se drugi put
    stream = open(log, "a", encoding="utf-8", buffering=1)  # noqa: SIM115 (otvoren dok program radi)
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream
    return log


def _message_box(text: str) -> None:
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, "GuitarLab", 0x10)  # MB_ICONERROR


def fatal(msg: str) -> None:
    """Greška zbog koje se program ne pokreće: u stderr (log), a bez konzole i u poruku na ekranu."""
    print(msg, file=sys.stderr, flush=True)
    if _headless:
        try:
            _message_box(msg)
        except Exception:  # poruka je samo dodatak logu
            pass
