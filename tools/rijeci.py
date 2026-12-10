"""Vremena riječi (work/<pjesma>/rijeci.json): jedino mjesto koje ih čita i piše (spec 2026-12-10-rijeci-arhiva).

Prije svakog spremanja prethodna dobra verzija ide u arhivu (`.arhiva/rijeci/rijeci-GGGGMMDD-HHMMSS.json`, zadnjih 5),
a oštećen fajl se čuva kao `ostecen-GGGGMMDD-HHMMSS.json` i nikad se ne briše automatski. Neispravni podaci se nikad
ne pišu. Samo standardna biblioteka: modul koristi i poravnanje u .venv-tekst.
"""
import json
import math
import os
import shutil
import time
from datetime import datetime
from pathlib import Path

RIJECI = "rijeci.json"
ARHIVA = Path(".arhiva") / "rijeci"
ZADRZI = 5


class NeispravnaVremena(ValueError):
    pass


def _int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _ok(w) -> bool:
    if not isinstance(w, dict) or not (_int(w.get("line")) and _int(w.get("i"))):
        return False
    s, e, p = w.get("s"), w.get("e"), w.get("p")
    if not (_num(s) and _num(e) and _num(p) and 0 <= s <= e and 0 <= p <= 1):
        return False
    return "rucno" not in w or isinstance(w["rucno"], bool)


def los_unosi(words: list) -> list[int]:
    """Indeksi neispravnih riječi; ponovljen par (line, i) je neispravan od drugog pojavljivanja."""
    seen, bad = set(), []
    for k, w in enumerate(words):
        if not _ok(w):
            bad.append(k)
            continue
        key = (w["line"], w["i"])
        if key in seen:
            bad.append(k)
        seen.add(key)
    return bad


def struktura_ok(data: object) -> bool:
    return isinstance(data, dict) and isinstance(data.get("tekst_sha"), str) and isinstance(data.get("words"), list)


def _ispravan(data: object) -> bool:
    return struktura_ok(data) and not los_unosi(data["words"])


def _stamp(now: datetime) -> str:
    return now.strftime("%Y%m%d-%H%M%S")


def _novo_ime(folder: Path, prefix: str, now: datetime) -> Path:
    base = f"{prefix}-{_stamp(now)}"
    path, n = folder / f"{base}.json", 1
    while path.exists():
        n += 1
        path = folder / f"{base}-{n}.json"
    return path


def _replace(src: Path, dst: Path, tries: int = 40, wait: float = 0.05) -> None:
    """os.replace koji na Windowsu sačeka kratko čitanje istog fajla (kao desktop/preuzimanje.replace_file)."""
    for k in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if k == tries - 1:
                raise
            time.sleep(wait)


def _pisi(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    _replace(tmp, path)


def _citaj(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None


def _dobre(folder: Path) -> list[Path]:
    """Arhivske dobre verzije, od najstarije do najnovije (vrijeme iz imena, pa redni broj iste sekunde)."""
    def key(p: Path):
        parts = p.stem.split("-")  # rijeci, GGGGMMDD, HHMMSS[, n]
        return parts[1], parts[2], int(parts[3]) if len(parts) > 3 else 1
    return sorted(folder.glob("rijeci-*.json"), key=key) if folder.exists() else []


def _sacuvaj_osteceni(work_dir: Path, now: datetime) -> Path:
    folder = work_dir / ARHIVA
    folder.mkdir(parents=True, exist_ok=True)
    dest = _novo_ime(folder, "ostecen", now)
    _replace(work_dir / RIJECI, dest)
    return dest


def _arhiviraj(work_dir: Path, now: datetime) -> None:
    """Trenutni fajl prije prepisivanja: dobar ide u arhivu (bez duplikata), oštećen se čuva kao ostecen-*."""
    cur = work_dir / RIJECI
    if not cur.exists():
        return
    if not _ispravan(_citaj(cur)):
        _sacuvaj_osteceni(work_dir, now)
        return
    folder = work_dir / ARHIVA
    folder.mkdir(parents=True, exist_ok=True)
    old = _dobre(folder)
    if old and old[-1].read_bytes() == cur.read_bytes():
        return
    shutil.copyfile(cur, _novo_ime(folder, "rijeci", now))
    for p in _dobre(folder)[:-ZADRZI]:
        p.unlink()


def spremi(work_dir: Path, data: dict, now: datetime | None = None) -> Path:
    """Provjeri pa sigurno upiše rijeci.json; prethodna verzija ide u arhivu. Neispravne podatke odbije."""
    if not struktura_ok(data):
        raise NeispravnaVremena("Vremena riječi moraju imati tekst_sha i listu words")
    bad = los_unosi(data["words"])
    if bad:
        raise NeispravnaVremena(f"Neispravna vremena za {len(bad)} riječi (npr. unos {bad[0]})")
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    _arhiviraj(work_dir, now or datetime.now())
    path = work_dir / RIJECI
    _pisi(path, data)
    return path
