"""Tempo i udarci."""
from dataclasses import dataclass

import librosa
import numpy as np

from engine.config import BeatParams


@dataclass
class Beats:
    tempo: float
    frames: np.ndarray
    times: np.ndarray


def track_beats(mix: np.ndarray, sr: int, hop: int, p: BeatParams) -> Beats:
    tempo, frames = librosa.beat.beat_track(y=mix, sr=sr, hop_length=hop, start_bpm=p.start_bpm)
    times = librosa.frames_to_time(frames, sr=sr, hop_length=hop)
    return Beats(float(np.atleast_1d(tempo)[0]), frames, times)
