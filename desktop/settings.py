"""Izvori pjesama programa (guitarlab.json)."""
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    training: Path
    work: Path
    gt: Path


@dataclass
class Settings:
    sources: list[Source] = field(default_factory=list)
    default_source: str | None = None


DEFAULT = {
    "sources": [
        {"key": "training", "name": "Trening", "training": "training", "work": "work", "gt": "ground_truth"},
        {"key": "batch2", "name": "Batch 2", "training": "training/batch2", "work": "work/batch2", "gt": "ground_truth"},
        {"key": "moje", "name": "Moje pjesme", "training": "~/Documents/GuitarLab", "work": "~/Documents/GuitarLab",
         "gt": "ground_truth"},
    ],
    "default_source": "moje",
}
# korisnička verzija: samo svoje pjesme (trake i analiza u istom folderu kao mp3)
USER_DEFAULT = {
    "sources": [{"key": "moje", "name": "Moje pjesme", "training": "~/Documents/GuitarLab",
                 "work": "~/Documents/GuitarLab", "gt": "ground_truth"}],
    "default_source": "moje",
}
_SOURCE_KEYS = {"key", "name", "training", "work", "gt"}


def _path(value: str, root: Path) -> Path:
    p = Path(value).expanduser()
    return p if p.is_absolute() else Path(root) / p


def load_settings(path: Path, root: Path, default: dict = DEFAULT) -> Settings:
    """guitarlab.json; bez njega podrazumijevani izvori. Relativne putanje su u odnosu na root, ~ je home."""
    import json

    raw = json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else default
    extra = set(raw) - {"sources", "default_source"}
    if extra:
        raise ValueError(f"Nepoznat ključ u podešavanjima: {sorted(extra)}")
    sources = []
    for i, s in enumerate(raw.get("sources", []), start=1):
        if set(s) != _SOURCE_KEYS:
            raise ValueError(f"Izvor {i}: ključevi moraju biti {sorted(_SOURCE_KEYS)}")
        if not s["key"] or ":" in s["key"]:
            raise ValueError(f"Izvor {i}: ključ ne smije biti prazan ni imati „:“")
        sources.append(Source(s["key"], s["name"], _path(s["training"], root), _path(s["work"], root),
                              _path(s["gt"], root)))
    if len({s.key for s in sources}) != len(sources):
        raise ValueError("Dva izvora imaju isti ključ")
    default = raw.get("default_source")
    if default is not None and default not in {s.key for s in sources}:
        raise ValueError(f"default_source „{default}“ nije među izvorima")
    return Settings(sources, default)
