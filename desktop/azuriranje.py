"""Ažuriranje programa: program.json (zadnja verzija i instalacija po sistemu), provjera najviše jednom dnevno.

program.json:
  {"verzija": "0.2.0", "napomene": "…",
   "windows": {"url": "https://…/GuitarLab-0.2.0-setup.exe", "sha256": "…", "size": 123},
   "mac": {"url": "https://…/GuitarLab-0.2.0.dmg", "sha256": "…", "size": 123}}

Instalacija se skida kao posao (desktop.preuzimanje), a pokreće je korisnik dugmetom; program se tada ugasi.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

from desktop.preuzimanje import DownloadError, USER_AGENT, check_url

CHECK_EVERY = 24 * 3600  # sekundi
_VERSION = re.compile(r"^\d+(\.\d+){0,3}$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
PLATFORMS = {"win32": "windows", "darwin": "mac"}


class ProgramError(Exception):
    pass


def version_key(v: str) -> tuple[int, ...]:
    if not isinstance(v, str) or not _VERSION.match(v):
        raise ValueError(f"Neispravna verzija: {v!r}")
    parts = [int(x) for x in v.split(".")]
    return tuple(parts + [0] * (4 - len(parts)))


def newer(a: str, b: str) -> bool:
    """Da li je verzija a novija od b."""
    return version_key(a) > version_key(b)


def platform_key(platform: str = sys.platform) -> str | None:
    return PLATFORMS.get(platform)


def file_entry(raw, where: str, error=ProgramError) -> dict:
    """{"url", "sha256", "size"}: https, 64 hex znaka, pozitivna veličina."""
    if not isinstance(raw, dict):
        raise error(f"{where}: očekujem objekat")
    url, sha, size = raw.get("url"), raw.get("sha256"), raw.get("size")
    if not isinstance(url, str):
        raise error(f"{where}: nema url")
    try:
        check_url(url)
    except DownloadError as e:
        raise error(f"{where}: {e}") from None
    if not isinstance(sha, str) or not _SHA.match(sha.lower()):
        raise error(f"{where}: sha256 mora imati 64 heksadecimalna znaka")
    if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
        raise error(f"{where}: size mora biti pozitivan broj bajtova")
    return {"url": url, "sha256": sha.lower(), "size": size}


def parse_program(raw) -> dict:
    if not isinstance(raw, dict):
        raise ProgramError("program.json: očekujem objekat")
    try:
        version_key(raw.get("verzija"))
    except ValueError as e:
        raise ProgramError(f"program.json: {e}") from None
    notes = raw.get("napomene", "")
    if not isinstance(notes, str):
        raise ProgramError("program.json: napomene moraju biti tekst")
    out = {"verzija": raw["verzija"], "napomene": notes}
    for key in PLATFORMS.values():
        if key in raw:
            out[key] = file_entry(raw[key], f"program.json ({key})")
    return out


def fetch_json(url: str, timeout: float = 15.0):
    check_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(2_000_000).decode("utf-8-sig"))  # Notepad i PowerShell 5 pišu BOM


def _read_cache(cache: Path) -> dict | None:
    try:
        data = json.loads(Path(cache).read_text(encoding="utf-8"))
        return {"provjereno": float(data["provjereno"]), "program": parse_program(data["program"])}
    except (OSError, ValueError, KeyError, TypeError, ProgramError):
        return None


def check(url: str, current: str, cache: Path, now: float, platform: str = sys.platform) -> dict | None:
    """Nova verzija za ovaj sistem ({"verzija", "napomene", "fajl"}) ili None. Mreža najviše jednom u CHECK_EVERY;
    bez mreže se koristi zadnje što je viđeno."""
    cached = _read_cache(cache)
    prog = cached["program"] if cached else None
    if cached is None or now - cached["provjereno"] >= CHECK_EVERY:
        try:
            prog = parse_program(fetch_json(url))
            Path(cache).parent.mkdir(parents=True, exist_ok=True)
            Path(cache).write_text(json.dumps({"provjereno": now, "program": prog}, ensure_ascii=False),
                                   encoding="utf-8")
        except (OSError, ValueError, DownloadError, ProgramError):
            pass  # nema mreže ili pokvaren program.json: ostaje ono što je bilo
    key = platform_key(platform)
    if prog is None or key not in prog or not newer(prog["verzija"], current):
        return None
    return {"verzija": prog["verzija"], "napomene": prog["napomene"], "fajl": prog[key]}


def install_command(path: Path, platform: str = sys.platform) -> list[str]:
    """Komanda koja pokreće skinutu instalaciju (Inno Setup tiho, uz zatvaranje programa; na Macu otvori dmg)."""
    key = platform_key(platform)
    if key == "windows":
        return [str(path), "/SILENT", "/SP-", "/NOCANCEL", "/CLOSEAPPLICATIONS"]
    if key == "mac":
        return ["open", str(path)]
    raise ProgramError("Ažuriranje programa radi samo na Windowsu i Macu")
