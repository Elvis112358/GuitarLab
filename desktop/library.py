"""Pjesme iz izvora: ID-evi, putanje i stanje (računa se iz fajlova, bez baze)."""
import json
from dataclasses import dataclass
from pathlib import Path

from desktop.settings import Settings, Source
from tools.groundtruth import Paths

AUDIO_NAMES = ("audio.mp3", "audio.wav")
STEMS = "stems_model"
MARKER = ".nedovrseno"
REQUIRED_STEMS = ("vocals", "bass", "drums", "other")


@dataclass(frozen=True)
class SongRef:
    id: str
    source: Source
    folder: str

    @property
    def dir(self) -> Path:
        return self.source.training / self.folder

    @property
    def work_dir(self) -> Path:
        return self.source.work / self.folder

    @property
    def paths(self) -> Paths:
        return Paths(self.source.training, self.source.work, self.source.gt)


def audio_file(folder: Path) -> Path | None:
    """Isto pravilo kao tools.groundtruth.song_paths: audio.mp3, audio.wav, pa prvi mp3/wav."""
    for n in AUDIO_NAMES:
        if (folder / n).is_file():
            return folder / n
    found = sorted(folder.glob("*.mp3")) + sorted(folder.glob("*.wav"))
    return found[0] if found else None


def list_songs(s: Settings) -> list[SongRef]:
    roots = {src.training.resolve() for src in s.sources}
    out: list[SongRef] = []
    for src in s.sources:
        if not src.training.is_dir():
            continue
        for d in sorted((d for d in src.training.iterdir() if d.is_dir()), key=lambda d: d.name.casefold()):
            if d.resolve() in roots or audio_file(d) is None:
                continue
            out.append(SongRef(f"{src.key}:{d.name}", src, d.name))
    return out


def resolve(s: Settings, song_id: str) -> SongRef:
    """Samo ID koji je server sam izlistao; inače KeyError (putanja ne može izaći iz izvora)."""
    for ref in list_songs(s):
        if ref.id == song_id:
            return ref
    raise KeyError(song_id)


def stems_ready(work_dir: Path) -> bool:
    d = Path(work_dir) / STEMS
    return (d.is_dir() and not (d / MARKER).exists() and (d / "info.json").is_file()
            and all((d / f"{n}.wav").is_file() for n in REQUIRED_STEMS))


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def split_title(folder: str) -> tuple[str, str]:
    artist, sep, title = folder.partition(" - ")
    return (artist, title) if sep else ("", folder)


def song_state(ref: SongRef, job: dict | None = None) -> dict:
    artist, title = split_title(ref.folder)
    if not (ref.dir / "akordi.txt").is_file():
        akordi = "nema"
    else:
        gt = _read(ref.source.gt / f"{ref.folder}.json")
        akordi = "potvrdjeno" if gt and gt.get("reviewed") is True else "nacrt"
    ready = stems_ready(ref.work_dir)
    info = _read(ref.work_dir / STEMS / "info.json") if ready else None
    an = _read(ref.work_dir / "analysis.json") or {}
    chords: list[str] = []
    for c in an.get("chords", []):
        if c.get("c") not in ("N", "X", None) and c["c"] not in chords:
            chords.append(c["c"])
    key = an.get("key")
    tempo = an.get("tempo")
    return {
        "id": ref.id, "title": title, "artist": artist, "source": ref.source.key, "source_name": ref.source.name,
        "akordi": akordi, "trake": "gotove" if ready else "nema",
        "guitar_share": info.get("guitar_share") if info else None,
        "guitar_model": info.get("guitar_model") if info else None,
        "vokali": info.get("vokali") if info else None,  # glavni i prateći vokal (faza 11 C)
        "klavir": info.get("klavir") if info else None,
        "key": key if isinstance(key, str) and key != "N" else None,
        "tempo": round(tempo) if isinstance(tempo, (int, float)) and tempo > 0 else None,
        "chords": chords[:8],
        "posao": job,
    }


_FORBIDDEN = set('<>:"/\\|?*')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def safe_folder_name(filename: str) -> str:
    """Ime foldera iz imena fajla: bez ekstenzije audija i znakova koje Windows/Mac ne dozvoljavaju."""
    base = filename[:-4] if filename.lower().endswith((".mp3", ".wav")) else filename
    base = "".join(ch for ch in base if ch not in _FORBIDDEN and ord(ch) >= 32)
    base = base.strip().rstrip(". ").lstrip(".").strip()
    if base.upper() in _RESERVED:
        base += "_"
    return base or "Pjesma"


def unique_folder(parent: Path, name: str) -> str:
    if not (Path(parent) / name).exists():
        return name
    n = 2
    while (Path(parent) / f"{name} ({n})").exists():
        n += 1
    return f"{name} ({n})"
