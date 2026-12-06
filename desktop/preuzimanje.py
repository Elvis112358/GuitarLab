"""Preuzimanje jednog fajla s provjerom: .part, nastavak (HTTP Range), veličina i sha256.

  python -m desktop.preuzimanje <url> <odredište> --sha256 <hex> [--size <bajtova>] [--progress]

Na mrežu ide samo GET tog URL-a. Dozvoljen je https, a http samo prema ovom računaru (testovi, lokalni server).
Samo standardna biblioteka.
"""
import argparse
import hashlib
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

CHUNK = 1 << 20
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
USER_AGENT = "GuitarLab"


class DownloadError(Exception):
    pass


def replace_file(src: Path, dst: Path, tries: int = 40, wait: float = 0.05) -> None:
    """os.replace koji na Windowsu sačeka kratko čitanje istog fajla (drugi zahtjev ga drži otvorenog)."""
    for i in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == tries - 1:
                raise
            time.sleep(wait)


def check_url(url: str) -> None:
    u = urlsplit(url)
    if not u.hostname:
        raise DownloadError(f"Neispravan URL: {url}")
    if u.scheme == "https" or (u.scheme == "http" and u.hostname in LOCAL_HOSTS):
        return
    raise DownloadError(f"Dozvoljen je samo https: {url}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def _open(url: str, start: int, timeout: float):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    if start:
        req.add_header("Range", f"bytes={start}-")
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code == 416:
            return None  # .part je dug koliko i fajl (ili duži): kreće se ispočetka
        raise DownloadError(f"Preuzimanje nije uspjelo (HTTP {e.code}): {url}") from None
    except (urllib.error.URLError, OSError) as e:
        raise DownloadError(f"Nema veze sa serverom: {getattr(e, 'reason', e)}") from None


def _fetch(url: str, part: Path, size: int | None, progress, timeout: float) -> int | None:
    """Skine (ostatak) fajla u part; vraća veličinu cijelog fajla kako je server najavi (ako je najavi)."""
    start = part.stat().st_size if part.exists() else 0
    if size is not None and start >= size:
        if start == size:
            return size  # već sve skinuto; provjera hasha odlučuje
        part.unlink()
        start = 0
    resp = _open(url, start, timeout)
    if resp is None:
        part.unlink(missing_ok=True)
        start = 0
        resp = _open(url, 0, timeout)
        if resp is None:
            raise DownloadError(f"Server odbija preuzimanje: {url}")
    with resp:
        resumed = start and resp.status == 206 and resp.headers.get("Content-Range", "").startswith(f"bytes {start}-")
        if not resumed:
            start = 0
        length = resp.headers.get("Content-Length")
        served = start + int(length) if length and length.isdigit() else None
        total = size or served
        done = start
        with open(part, "ab" if resumed else "wb") as f:
            try:
                while block := resp.read(CHUNK):
                    f.write(block)
                    done += len(block)
                    if size is not None and done > size:
                        break
                    if progress and total:
                        progress(min(done / total, 1.0))
            except (OSError, http.client.HTTPException) as e:  # veza pukla u toku: .part ostaje za nastavak
                raise DownloadError(f"Preuzimanje je prekinuto ({e}); sljedeći pokušaj nastavlja") from None
    return served


def download(url: str, dest: Path, sha256: str, size: int | None = None, progress=None,
             timeout: float = 60.0) -> Path:
    """Skine url u dest i provjeri ga. Dobar fajl koji već postoji se ne skida ponovo."""
    check_url(url)
    dest = Path(dest)
    sha256 = sha256.lower()
    if dest.is_file() and (size is None or dest.stat().st_size == size) and sha256_file(dest) == sha256:
        if progress:
            progress(1.0)
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    for attempt in range(2):  # pokvaren .part (pun, a pogrešan) se baci i skida ispočetka jednom
        served = _fetch(url, part, size, progress, timeout)
        got = part.stat().st_size
        if size is not None and got < size and served == got:  # server kaže da je fajl cijeli, a kraći je
            part.unlink(missing_ok=True)
            raise DownloadError(f"Pogrešna veličina fajla {dest.name}: {got} umjesto {size} bajtova")
        if size is not None and got < size:  # server zatvorio vezu prije kraja: .part ostaje za nastavak
            raise DownloadError(f"Preuzimanje fajla {dest.name} je prekinuto ({got} od {size} bajtova); "
                                "sljedeći pokušaj nastavlja")
        if size is not None and got > size:
            part.unlink(missing_ok=True)
            raise DownloadError(f"Pogrešna veličina fajla {dest.name}: {got} umjesto {size} bajtova")
        if sha256_file(part) == sha256:
            os.replace(part, dest)
            if progress:
                progress(1.0)
            return dest
        part.unlink(missing_ok=True)
    raise DownloadError(f"Fajl {dest.name} nije ispravan (sha256 se ne slaže)")


def progress_printer(step: str):
    """JSON red napretka za desktop/jobs.py, najviše jednom po procentu."""
    last = [-1]

    def report(x: float) -> None:
        pct = int(x * 100)
        if pct != last[0]:
            last[0] = pct
            print(json.dumps({"korak": step, "gotovo": round(x, 4)}), flush=True)

    return report


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m desktop.preuzimanje", description="Preuzmi fajl uz provjeru sha256")
    ap.add_argument("url")
    ap.add_argument("dest", type=Path)
    ap.add_argument("--sha256", required=True)
    ap.add_argument("--size", type=int)
    ap.add_argument("--progress", action="store_true")
    a = ap.parse_args(argv)
    try:
        download(a.url, a.dest, a.sha256, a.size, progress_printer("preuzimanje") if a.progress else None)
    except DownloadError as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
