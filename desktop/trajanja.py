"""Izmjerene brzine koraka analize (sekundi rada po sekundi pjesme) i procjena trajanja (nivoi analize, admin).

Brzina se pamti u <data>/trajanja.json; nova vrijednost je prosjek stare i izmjerene, da jedna čudna pjesma ne
pokvari procjenu. Pokvaren fajl daje početne vrijednosti (izmjerene 9. i 10. 12. 2026 na Elvisovom računaru).
"""
import json
import os
import threading
from pathlib import Path

from desktop.library import SongRef, audio_file

POCETNE = {"razdvajanje": 1.5, "razdvajanje_becruily": 6.5, "karaoke": 7.0, "klavir_sw": 8.0, "stereo": 0.05,
           "gitara": 1.2, "akordi": 0.5, "rijeci": 0.4, "priprema": 0.1, "trake": 0.3}
NEPOZNATO = 1.0


class Brzine:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.vals: dict[str, float] = {}
        self.lock = threading.Lock()  # teška i laka traka bilježe istovremeno
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        if isinstance(raw, dict):
            self.vals = {k: float(v) for k, v in raw.items()
                         if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0}

    def get(self, key: str) -> float:
        return self.vals.get(key, POCETNE.get(key, NEPOZNATO))

    def zabiljezi(self, key: str, rad_s: float, pjesma_s: float) -> None:
        if not pjesma_s or pjesma_s <= 0 or rad_s < 0:
            return
        with self.lock:
            self.vals[key] = round((self.get(key) + rad_s / pjesma_s) / 2, 4)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.vals, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, self.path)

    def procjena(self, keys: list[str], pjesma_s: float | None) -> float | None:
        if not pjesma_s or pjesma_s <= 0:
            return None
        return sum(self.get(k) for k in keys) * pjesma_s


def duzina_pjesme(ref: SongRef) -> float | None:
    """Dužina pjesme u sekundama: iz analysis.json kad postoji, inače iz zaglavlja audio fajla; None kad ne ide."""
    try:
        d = json.loads((ref.work_dir / "analysis.json").read_text(encoding="utf-8")).get("duration")
        if isinstance(d, (int, float)) and d > 0:
            return float(d)
    except (OSError, ValueError, AttributeError):
        pass
    try:
        import soundfile as sf

        path = audio_file(ref.dir)
        d = sf.info(str(path)).duration if path else None
        return float(d) if d and d > 0 else None
    except Exception:  # nečitljiv ili oštećen audio: bez procjene, posao radi i dalje
        return None
