"""Stereo razdvajanje gitara po panorami → work/<pjesma>/stems_model/guitar_a.wav (lijevo) i guitar_b.wav (desno).

Dopuna faze 11 B (spec 2026-12-10-faza11b-dvije-gitare-design.md). Kad su dvije gitare snimljene lijevo i desno, svaka
tačka vremena i frekvencije gitarske trake ide strani na kojoj joj je više energije (meka maska oko granice između dva
vrha panorame). guitar_b je ostatak (traka − guitar_a), pa trake zajedno daju tačno gitarsku traku. Kad snimak nije
širok (mono ili skoro mono), trake se ne prave, a stare se brišu. Uvijek se u info.json upiše „stereo“ (mjere, bez
nizova). Ništa ne ide van računara.

    python -m tools.gitare_stereo "Gibonni - Libar" --training training/batch2 --work work/batch2 [--config c.json] [--progress]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

from engine.config import StereoParams, load_config
from tools.note_gitare import guitar_path

BINS = 41


def _stft(y: np.ndarray, p: StereoParams) -> np.ndarray:
    import librosa

    return np.stack([librosa.stft(ch, n_fft=p.n_fft, hop_length=p.hop) for ch in y])


def _pan(S: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Panorama po tački (−1 lijevo … 1 desno) i energija tačke."""
    L, R = np.abs(S[0]), np.abs(S[1])
    return (R - L) / (L + R + 1e-9), L ** 2 + R ** 2


def stereo_info(y: np.ndarray, sr: int, p: StereoParams) -> dict:
    """Mjere panorame gitarske trake y (2, n): korelacija kanala, dva vrha, granica, udjeli strana i da li je široko."""
    y = np.asarray(y, dtype=np.float32)
    if y.ndim == 1 or y.shape[0] == 1 or not np.any(y):
        return {"korelacija": 1.0, "vrhovi": [0.0, 0.0], "granica": 0.0, "udjeli": [1.0, 0.0], "siroko": False}
    corr = float(np.corrcoef(y[0], y[1])[0, 1]) if np.std(y[0]) > 0 and np.std(y[1]) > 0 else 1.0
    pan, w = _pan(_stft(y, p))
    hist, edges = np.histogram(pan.ravel(), bins=BINS, range=(-1, 1), weights=w.ravel())
    hist = np.convolve(hist, np.ones(3) / 3, mode="same")
    centers = (edges[:-1] + edges[1:]) / 2
    first = int(np.argmax(hist))
    far = np.abs(centers - centers[first]) >= p.min_peak_gap
    second = int(np.argmax(np.where(far, hist, -1))) if far.any() else first
    lo, hi = sorted((centers[first], centers[second]))
    between = (centers >= lo) & (centers <= hi)
    granica = float(centers[between][np.argmin(hist[between])]) if second != first else float(centers[first])
    total = float(w.sum()) or 1.0
    udjeli = [float(w[pan < granica].sum() / total), float(w[pan >= granica].sum() / total)]
    siroko = (corr < p.max_corr and second != first and hist[second] > 0
              and min(udjeli) >= p.min_side_share)
    return {"korelacija": round(corr, 4), "vrhovi": [round(float(lo), 3), round(float(hi), 3)],
            "granica": round(granica, 3), "udjeli": [round(u, 4) for u in udjeli], "siroko": bool(siroko)}


def split_stereo(y: np.ndarray, sr: int, p: StereoParams, granica: float) -> tuple[np.ndarray, np.ndarray]:
    """(lijeva, desna) gitara, obje stereo i iste dužine kao y; lijeva + desna = y."""
    import librosa

    y = np.asarray(y, dtype=np.float32)
    S = _stft(y, p)
    pan, _ = _pan(S)
    mask = 1 / (1 + np.exp(-p.steepness * (granica - pan)))  # 1 lijevo od granice, 0 desno
    a = np.stack([librosa.istft(S[c] * mask, hop_length=p.hop, n_fft=p.n_fft, length=y.shape[1]) for c in range(2)])
    return a, y - a


def main(argv=None) -> int:
    import soundfile as sf

    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.gitare_stereo", description="Stereo razdvajanje gitara")
    ap.add_argument("song")
    ap.add_argument("--training", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--config", type=Path)
    ap.add_argument("--progress", action="store_true", help="JSON redovi {korak, gotovo} za program")
    a = ap.parse_args(argv)

    def progress(gotovo: float) -> None:
        if a.progress:
            print(json.dumps({"korak": "stereo", "gotovo": gotovo}), flush=True)

    wav = guitar_path(a.work / a.song)
    if wav is None:
        print("Nema gitarske trake, stereo se preskače.")
        return 0
    out = [wav.parent / "guitar_a.wav", wav.parent / "guitar_b.wav"]
    for f in out:  # stare trake su od prošlog razdvajanja; ako ovaj korak padne, ne smiju ostati pola-pola
        f.unlink(missing_ok=True)
    try:
        p = load_config(a.config).stereo
    except ValueError as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    progress(0.0)
    data, sr = sf.read(wav, dtype="float32", always_2d=True)
    y = data.T
    info = stereo_info(y, sr, p)
    progress(0.5)
    if info["siroko"]:
        parts = split_stereo(y, sr, p, info["granica"])
        for f, part in zip(out, parts):
            sf.write(f, part.T, sr)
    meta = wav.parent / "info.json"
    try:
        stored = json.loads(meta.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        stored = {}
    meta.write_text(json.dumps({**stored, "stereo": info}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Stereo: {'široko, dvije gitare' if info['siroko'] else 'nije široko'} (korelacija {info['korelacija']})")
    progress(1.0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
