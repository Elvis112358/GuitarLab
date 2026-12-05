"""Python okruženja (Windows i Mac) i gašenje cijelog stabla procesa."""
import os
import signal
import subprocess
import sys
from pathlib import Path


def venv_python(root: Path, name: str) -> Path:
    for rel in (("Scripts", "python.exe"), ("bin", "python")):
        p = Path(root, name, *rel)
        if p.is_file():
            return p
    raise FileNotFoundError(f"Nema okruženja {name} (u {Path(root) / name})")


def popen_kwargs() -> dict:
    """Proces u svojoj grupi, da se može ugasiti cijelo stablo; na Windowsu bez prozora konzole."""
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
    return {"start_new_session": True}


def kill_tree(proc: subprocess.Popen) -> None:
    """Python iz venv-a na Windowsu pokreće dijete (osnovni Python); gasi se cijelo stablo."""
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
