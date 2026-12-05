"""Sintetička pjesma s poznatim akordima, za testove."""
from pathlib import Path

import numpy as np
import soundfile as sf

PROGRESSION = [("Bm", 47, [59, 62, 66]), ("F#", 42, [54, 58, 61]), ("E", 40, [52, 56, 59]), ("D", 38, [50, 54, 57])]
CHORD_SEC = 2.0
BPM = 120.0


def _hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _tone(midi, n, sr, amp=0.2):
    t = np.arange(n) / sr
    return sum(amp / k * np.sin(2 * np.pi * _hz(midi) * k * t) for k in (1, 2, 3))


def make_stems(out_dir: Path, *, six_stems: bool = False, seconds: float = 16.0, sr: int = 22050,
               intro_seconds: float = 0.0) -> list[dict]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    intro = int(round(intro_seconds * sr))
    n = int(round(seconds * sr)) + intro
    seg = int(CHORD_SEC * sr)
    chords, bass, vocals, drums = (np.zeros(n) for _ in range(4))
    truth = []
    for i, start in enumerate(range(intro, n, seg)):
        name, root, triad = PROGRESSION[i % len(PROGRESSION)]
        end = min(start + seg, n)
        m = end - start
        chords[start:end] = sum(_tone(p, m, sr, 0.15) for p in triad)
        bass[start:end] = _tone(root, m, sr, 0.3)
        half = sr // 2
        for j, vs in enumerate(range(start, end, half)):
            vn = min(half - int(0.1 * sr), end - vs)
            vocals[vs:vs + vn] = _tone(triad[j % 3] + 12, vn, sr, 0.25)
        truth.append({"c": name, "s": round(start / sr, 3), "e": round(end / sr, 3)})
    rng = np.random.default_rng(0)
    beat = int(sr * 60 / BPM)
    click = int(0.02 * sr)
    for b in range(0, n - click, beat):
        drums[b:b + click] = rng.uniform(-0.6, 0.6, click)
    tracks = {"vocals": vocals, "bass": bass, "drums": drums}
    if six_stems:
        tracks.update(guitar=chords, other=np.zeros(n), piano=np.zeros(n))
    else:
        tracks["other"] = chords
    for k, v in tracks.items():
        sf.write(str(out_dir / f"{k}.wav"), v.astype(np.float32), sr)
    return truth


NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def _shift(label: str, semis: int) -> str:
    root = label[:2] if len(label) > 1 and label[1] == "#" else label[:1]
    return NAMES[(NAMES.index(root) + semis) % 12] + label[len(root):]


def chart_text(transpose: int = 0) -> str:
    """Tekst s akordima za sintetičku pjesmu; transpose pomjera akorde u tekstu u odnosu na snimak."""
    names = [_shift(name, transpose) for name, _, _ in PROGRESSION]
    row = "   ".join(names)
    lines = ["[Strofa 1]", row, "prvi red teksta", "", "[Strofa 2]", row, "drugi red teksta"]
    return "\n".join(lines) + "\n"
