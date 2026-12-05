"""Visina tona (pyin) i pretvaranje u note; isti postupak za melodiju vokala i bas."""
from dataclasses import dataclass

import librosa
import numpy as np

from engine.config import NoteParams


@dataclass
class PitchTrack:
    times: np.ndarray
    midi: np.ndarray
    voiced: np.ndarray
    prob: np.ndarray


def pitch_track(y: np.ndarray, sr: int, p: NoteParams) -> PitchTrack:
    f0, voiced, prob = librosa.pyin(y, fmin=p.fmin, fmax=p.fmax, sr=sr, hop_length=p.hop, frame_length=p.frame_length)
    times = librosa.times_like(f0, sr=sr, hop_length=p.hop)
    return PitchTrack(times, librosa.hz_to_midi(f0), voiced, prob)


def _ok(m, v, pr, p: NoteParams) -> bool:
    return bool(v) and pr > p.min_prob and not np.isnan(m)


def segment_notes(tr: PitchTrack, sr: int, p: NoteParams) -> list[dict]:
    notes, cur = [], None

    def close(n):
        if n and n["e"] - n["s"] >= p.min_dur:
            notes.append(n)

    for t, m, v, pr in zip(tr.times, tr.midi, tr.voiced, tr.prob):
        if _ok(m, v, pr, p):
            if cur and abs(m - cur["f"]) < p.pitch_tol and t - cur["e"] < p.max_gap:
                cur["e"] = t
                cur["acc"].append(m)
                if p.follow_pitch:
                    cur["f"] = np.median(cur["acc"])
                continue
            close(cur)
            cur = {"s": t, "e": t, "f": m, "acc": [m]}
        elif cur and t - cur["e"] > p.max_gap:
            close(cur)
            cur = None
    close(cur)
    return [{"s": round(float(n["s"]), 3), "e": round(float(n["e"] + p.hop / sr), 3),
             "p": int(round(float(np.median(n["acc"]))))} for n in notes]


def contour(tr: PitchTrack, p: NoteParams, step: int) -> list[list]:
    return [[round(float(t), 3), round(float(m), 2) if _ok(m, v, pr, p) else None]
            for t, m, v, pr in zip(tr.times[::step], tr.midi[::step], tr.voiced[::step], tr.prob[::step])]
