"""Admin pokreće kod iz repoa: prije starta izgradi app/dist ako je izvorni kod noviji (isto kao GuitarLab.cmd)."""
import subprocess
import sys
from pathlib import Path

from desktop.envs import popen_kwargs

SOURCES = ("src", "index.html", "package.json")


def needs_build(app_dir: Path) -> bool:
    dist = Path(app_dir) / "dist" / "index.html"
    if not dist.is_file():
        return True
    built = dist.stat().st_mtime
    for name in SOURCES:
        p = Path(app_dir) / name
        files = p.rglob("*") if p.is_dir() else [p]
        if any(f.is_file() and f.stat().st_mtime > built for f in files):
            return True
    return False


def build(app_dir: Path) -> None:
    """npm install (ako nema node_modules) pa npm run build; greška nosi kraj izlaza."""
    npm = "npm.cmd" if sys.platform == "win32" else "npm"
    steps = ([] if (Path(app_dir) / "node_modules").is_dir() else [[npm, "install"]]) + [[npm, "run", "build"]]
    for cmd in steps:
        try:
            r = subprocess.run(cmd, cwd=app_dir, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=600, **popen_kwargs())
        except (OSError, subprocess.TimeoutExpired) as e:
            raise RuntimeError(f"{' '.join(cmd)}: {e}") from None
        if r.returncode != 0:
            tail = "\n".join((r.stdout + r.stderr).splitlines()[-20:])
            raise RuntimeError(f"{' '.join(cmd)} nije uspio:\n{tail}")
