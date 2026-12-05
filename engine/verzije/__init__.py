"""Verzije modela za akorde: svaka je pun skup parametara u `vN.json`, da se uvijek može vratiti i porediti.

Zadnja verzija je ujedno podrazumijevana konfiguracija (`AnalysisConfig()`); test to provjerava.
Pokretanje stare verzije: `python -m engine analyze-stems <stems> --config engine/verzije/v1.json`.
Poređenje verzija na pjesmama s referencom: `python -m tools.uporedi_verzije v1 v2`.
"""
import re
from pathlib import Path

from engine.config import AnalysisConfig, load_config

VERZIJE_DIR = Path(__file__).resolve().parent


def version_names() -> list[str]:
    names = [p.stem for p in VERZIJE_DIR.glob("v*.json") if re.fullmatch(r"v\d+", p.stem)]
    return sorted(names, key=lambda n: int(n[1:]))


def latest_version() -> str:
    return version_names()[-1]


def version_config(name: str) -> AnalysisConfig:
    path = VERZIJE_DIR / f"{name}.json"
    if not path.exists():
        raise ValueError(f"Nema verzije modela '{name}' (postoje: {', '.join(version_names())})")
    return load_config(path)
