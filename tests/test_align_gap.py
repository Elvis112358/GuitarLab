"""Dio bez pratnje (samo glas i bubanj): akordi idu po obrascu iz ostatka pjesme."""
import numpy as np

from engine.align import accompaniment_gaps, align_chart
from engine.chart import parse_chart
from engine.config import AnalysisConfig

PATTERN = [("D", [2, 6, 9], 2), ("A", [9, 1, 4], 9), ("Bm", [11, 2, 6], 11), ("G", [7, 11, 2], 7)]
LOOPS, PER = 8, 4          # 8 petlji, svaki akord 4 udarca
GAP = (48, 80)             # udarci bez pratnje


def _song(gap_muddy=True):
    rng = np.random.default_rng(0)
    T = LOOPS * len(PATTERN) * PER
    C, B = np.full((12, T), 0.05), np.full((12, T), 0.05)
    for t in range(T):
        _, tones, root = PATTERN[(t // PER) % len(PATTERN)]
        C[tones, t] += 1.0
        B[root, t] += 1.0
    bass = np.ones(T)
    a, b = GAP
    bass[a:b] = 0.25                                      # oko -12 dB
    if gap_muddy:                                         # glasovi: mutna chroma s nagibom ka G
        C[:, a:b] = 0.4 + 0.3 * rng.random((12, b - a))
        C[[7, 11, 2], a:b] += 0.35
        B[:, a:b] = 0.3 + 0.3 * rng.random((12, b - a))
    times = np.arange(T + 1) * 0.5
    return C, B, times, bass


def _chart():
    loop = " ".join(c for c, _, _ in PATTERN)
    return parse_chart("[S]\n" + "\n".join([loop] * LOOPS) + "\n")


def test_gap_found_only_where_bass_drops_and_chords_blur():
    C, B, _, bass = _song()
    p = AnalysisConfig().chords
    gaps = accompaniment_gaps(C, B, bass, p)
    assert len(gaps) == 1
    a, b = gaps[0]
    assert abs(a - GAP[0]) <= 4 and abs(b - GAP[1]) <= 4


def test_no_gap_when_chords_stay_clear():
    C, B, _, bass = _song(gap_muddy=False)              # bas utihne, ali gitara jasno svira
    assert accompaniment_gaps(C, B, bass, AnalysisConfig().chords) == []


def test_gap_chords_follow_pattern():
    C, B, times, bass = _song()
    res = align_chart(_chart(), C, B, times, AnalysisConfig().chords, bass=bass)
    chords = [c for c in res.chords if c["c"] != "X"]
    assert len(chords) == LOOPS * len(PATTERN)
    for i, c in enumerate(chords):
        assert c["c"] == PATTERN[i % len(PATTERN)][0]
        assert abs(c["s"] - i * PER * 0.5) <= 0.5, (i, c)
    in_gap = [c for c in chords if c["e"] > GAP[0] * 0.5 and c["s"] < GAP[1] * 0.5]
    assert in_gap and all(c["flag"] for c in in_gap)
    assert any(w.startswith("Bez pratnje od 0:24") for w in res.warnings)
    assert not any("neslaganje" in w for w in res.warnings)


def test_short_bass_return_does_not_split_gap():
    C, B, _, bass = _song()
    bass[62:68] = 1.0                                     # bas se nakratko vrati usred dijela bez pratnje
    gaps = accompaniment_gaps(C, B, bass, AnalysisConfig().chords)
    assert len(gaps) == 1
