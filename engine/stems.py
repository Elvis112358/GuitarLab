"""Učitavanje razdvojenih traka (izlaz Demucsa ili DSP rezerve)."""
from dataclasses import dataclass
from pathlib import Path

import librosa
import numpy as np

REQUIRED = ("vocals", "bass", "drums", "other")
OPTIONAL = ("guitar", "piano")  # postoje samo kod htdemucs_6s; pripajaju se traci "other"
LEAD_VOCAL = "vocals_lead"  # glavni vokal (faza 11 C): samo za sloj Vokal; već je u vocals, pa ne ulazi u mix


@dataclass
class Stems:
    vocals: np.ndarray
    bass: np.ndarray
    drums: np.ndarray
    other: np.ndarray
    mix: np.ndarray
    sr: int
    duration: float
    lead_vocal: np.ndarray | None = None


def load_stems(stem_dir: Path, sr: int) -> Stems:
    stem_dir = Path(stem_dir)
    for name in REQUIRED:
        if not (stem_dir / f"{name}.wav").exists():
            raise FileNotFoundError(f"Nedostaje traka: {name}.wav u {stem_dir}")
    load = lambda name: librosa.load(str(stem_dir / f"{name}.wav"), sr=sr)[0]
    voc, bas, drm, oth = (load(n) for n in REQUIRED)
    n = min(len(a) for a in (voc, bas, drm, oth))
    oth = oth[:n]
    for name in OPTIONAL:
        if (stem_dir / f"{name}.wav").exists():
            oth = oth + load(name)[:n]
    voc, bas, drm = voc[:n], bas[:n], drm[:n]
    mix = voc + bas + drm + oth
    lead = None
    if (stem_dir / f"{LEAD_VOCAL}.wav").exists():
        lead = load(LEAD_VOCAL)[:n]
        lead = np.pad(lead, (0, n - len(lead)))
    return Stems(voc, bas, drm, oth, mix, sr, len(mix) / sr, lead)
