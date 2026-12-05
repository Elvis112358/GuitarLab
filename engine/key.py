"""Tonalitet po Krumhanslovim profilima."""
import numpy as np

from engine.chords import NAMES

MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def estimate_key(chroma: np.ndarray) -> str:
    prof = chroma.mean(1)
    if not np.any(prof - prof.mean()):
        return "N"
    return max((np.corrcoef(prof, np.roll(p, i))[0, 1], NAMES[i] + m)
               for i in range(12) for p, m in [(MAJOR, ""), (MINOR, "m")])[1]
