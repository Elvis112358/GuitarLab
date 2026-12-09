"""Način rada programa: admin (Elvis, iz repozitorija) ili korisnik (instalacija).

Korisnik: pored koda stoji korisnik.json (piše ga tools.paket) ili je zadano --korisnik. Tada su podaci u folderu
korisnika (%LOCALAPPDATA%\\GuitarLab, Mac ~/Library/Application Support/GuitarLab), modeli se skidaju po manifestu,
a razdvajanje radi istim Pythonom kao program (instalacija ima jedno okruženje).
GUITARLAB_DATA mijenja folder podataka (provjere, testovi).
"""
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

MARKER = "korisnik.json"
_MARKER_KEYS = {"manifest_url", "program_url", "server_url", "web_url"}
_ADMIN_KEYS = {"repo", "server_url", "web_url", "port"}
USER_PORT = 47800
ADMIN_PORT = 47801  # admin i korisnički program rade istovremeno


class NeedModels(ValueError):
    """Analiza u korisničkom načinu prije preuzimanja modela."""


def data_dir(platform: str = sys.platform, env=os.environ, home: Path | None = None) -> Path:
    if env.get("GUITARLAB_DATA"):
        return Path(env["GUITARLAB_DATA"])
    home = Path(home) if home is not None else Path.home()
    if platform == "win32":
        return Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local") / "GuitarLab"
    if platform == "darwin":
        return home / "Library" / "Application Support" / "GuitarLab"
    return Path(env.get("XDG_DATA_HOME") or home / ".local" / "share") / "GuitarLab"


@dataclass(frozen=True)
class Runtime:
    mode: str  # "admin" | "korisnik"
    root: Path  # kod programa (engine, desktop, tools, app/dist)
    data: Path
    models: Path
    settings_path: Path
    manifest_url: str | None = None
    program_url: str | None = None
    path_dirs: tuple[Path, ...] = ()  # dodaje se na PATH poslova (ffmpeg iz instalacije)
    server_url: str | None = None  # server GuitarLaba (nalog, objava verzija)
    web_url: str | None = None  # web aplikacija: jedino porijeklo koje smije zvati program (ping, nalog)
    port: int = USER_PORT
    repo: Path | None = None  # admin: korijen repozitorija (povlačenje koda s GitHuba)

    @property
    def korisnik(self) -> bool:
        return self.mode == "korisnik"

    def sep_python(self) -> Path:
        if self.korisnik:
            return Path(sys.executable)
        from desktop.envs import venv_python
        return venv_python(self.root, ".venv-sep")


def _read_marker(path: Path) -> dict:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"{MARKER}: ne mogu pročitati ({e})") from None
    if not isinstance(raw, dict) or set(raw) - _MARKER_KEYS:
        raise ValueError(f"{MARKER}: dozvoljeni ključevi su {sorted(_MARKER_KEYS)}")
    for k, v in raw.items():
        if v is not None and not isinstance(v, str):
            raise ValueError(f"{MARKER}: {k} mora biti tekst")
    return raw


def read_admin_json(path: Path) -> dict:
    """admin.json (piše ga instalacija admina): repo (obavezan), server_url, web_url, port."""
    name = Path(path).name
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"{name}: ne mogu pročitati ({e})") from None
    if not isinstance(raw, dict) or set(raw) - _ADMIN_KEYS:
        raise ValueError(f"{name}: dozvoljeni ključevi su {sorted(_ADMIN_KEYS)}")
    if not isinstance(raw.get("repo"), str) or not Path(raw["repo"]).is_dir():
        raise ValueError(f"{name}: repo mora biti postojeći folder repozitorija ({raw.get('repo')!r})")
    for k in ("server_url", "web_url"):
        if raw.get(k) is not None and not isinstance(raw[k], str):
            raise ValueError(f"{name}: {k} mora biti tekst")
    port = raw.get("port", ADMIN_PORT)
    if not isinstance(port, int) or isinstance(port, bool) or not 1024 <= port <= 65535:
        raise ValueError(f"{name}: port mora biti broj između 1024 i 65535")
    return {**raw, "port": port}


def detect(root: Path, force_user: bool = False, env=os.environ, admin_json: Path | None = None) -> Runtime:
    root = Path(root)
    marker = root / MARKER
    if not force_user and not marker.is_file():
        admin = read_admin_json(admin_json) if admin_json else {}
        return Runtime("admin", root, root, root / ".venv-sep" / "models", root / "guitarlab.json",
                       server_url=env.get("GUITARLAB_SERVER") or admin.get("server_url") or None,
                       web_url=env.get("GUITARLAB_WEB") or admin.get("web_url") or None,
                       port=admin.get("port", ADMIN_PORT), repo=Path(admin["repo"]) if admin else root)
    info = _read_marker(marker) if marker.is_file() else {}
    data = data_dir(env=env)
    ffmpeg = root / "ffmpeg"
    return Runtime("korisnik", root, data, data / "models", data / "guitarlab.json",
                   info.get("manifest_url"), info.get("program_url"), (ffmpeg,) if ffmpeg.is_dir() else (),
                   server_url=env.get("GUITARLAB_SERVER") or info.get("server_url"),
                   web_url=env.get("GUITARLAB_WEB") or info.get("web_url"))
