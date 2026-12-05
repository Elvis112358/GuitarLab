"""Prijedlog instrumentalnih dijelova (solo, uvod…) iz vokalne trake.

Dio je instrumentalni kad je vokalna traka u njemu uglavnom tiha u odnosu na glasnoću pjevanja u pjesmi
(percentil ref_percentile). Pragovi su u VocalParams (engine/config.py), da ih agent za trening podesi na
oznakama iz ground_truth (sections[].instrumental). S DSP razdvajanjem vokalna traka propušta gitaru,
pa su pragovi oprezni: bolje propustiti solo nego predložiti dio u kojem se pjeva.
"""
import numpy as np

from engine.config import VocalParams


def frame_db(y: np.ndarray, sr: int, hop: int) -> tuple[np.ndarray, np.ndarray]:
    """dB po okvirima od `hop` uzoraka (mono) i vrijeme početka svakog okvira."""
    y = np.asarray(y, dtype=np.float64)
    if y.ndim > 1:
        y = y.mean(axis=1)
    n = len(y) // hop
    rms = np.sqrt((y[:n * hop].reshape(n, hop) ** 2).mean(axis=1))
    return 20 * np.log10(rms + 1e-9), np.arange(n) * hop / sr


def instrumental_spans(db: np.ndarray, times: np.ndarray, spans: list[tuple[float, float]],
                       p: VocalParams) -> list[bool]:
    if not len(db):
        return [False] * len(spans)
    ref = np.percentile(db, p.ref_percentile)
    out = []
    for s, e in spans:
        v = db[(times >= s) & (times < e)]
        if not len(v):
            out.append(False)
            continue
        quiet = np.median(v) < ref - p.quiet_db
        active = np.mean(v > ref - p.active_db)
        out.append(bool(quiet and active < p.max_active))
    return out
