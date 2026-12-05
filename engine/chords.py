"""Akordi: chroma (CQT), šabloni dur/mol/7 + bas korijen, Viterbi izglađivanje po udarcima."""
import librosa
import numpy as np

from engine.beats import Beats
from engine.config import ChordParams
from engine.stems import Stems

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def compute_chroma(st: Stems, hop: int, p: ChordParams) -> tuple[np.ndarray, np.ndarray]:
    chroma = librosa.feature.chroma_cqt(y=st.other + st.bass * p.bass_mix, sr=st.sr, hop_length=hop,
                                        bins_per_octave=p.bins_per_octave)
    bchroma = librosa.feature.chroma_cqt(y=st.bass, sr=st.sr, hop_length=hop, fmin=librosa.note_to_hz(p.bass_fmin),
                                         n_octaves=p.bass_octaves, bins_per_octave=p.bins_per_octave)
    return chroma, bchroma


def chord_templates(p: ChordParams) -> tuple[np.ndarray, list[tuple[str, int]]]:
    templates, labels = [], []
    for r in range(12):
        for quality, intervals in p.qualities.items():
            t = np.zeros(12)
            t[[(r + i) % 12 for i in intervals]] = 1
            t[r] += p.root_boost
            templates.append(t / np.linalg.norm(t))
            labels.append((NAMES[r] + quality, r))
    return np.array(templates), labels


def recognize_chords(chroma: np.ndarray, bass_chroma: np.ndarray, beats: Beats, duration: float,
                     p: ChordParams) -> list[dict]:
    bounds = np.concatenate([[0], beats.frames, [chroma.shape[1]]])
    C = librosa.util.sync(chroma, bounds, aggregate=np.median)
    B = librosa.util.sync(bass_chroma, bounds, aggregate=np.median)
    times = np.concatenate([[0], beats.times, [duration]])

    T, labels = chord_templates(p)
    Cn = C / (np.linalg.norm(C, axis=0, keepdims=True) + 1e-9)
    Bn = B / (B.max(axis=0, keepdims=True) + 1e-9)
    roots = np.array([r for _, r in labels])
    score = T @ Cn + p.bass_weight * Bn[roots, :]
    sevenths = np.array([name[len(NAMES[r]):] == "7" for name, r in labels])
    score[sevenths] -= p.seventh_penalty
    energy = np.linalg.norm(C, axis=0)

    K = len(labels)
    z = score * p.softmax_scale
    prob = np.exp(z - z.max(axis=0, keepdims=True))  # bez preljeva za veliki softmax_scale
    prob /= prob.sum(0, keepdims=True)
    trans = np.full((K, K), (1 - p.self_transition) / (K - 1))
    np.fill_diagonal(trans, p.self_transition)
    path = librosa.sequence.viterbi(prob, trans)

    segs: list[dict] = []
    silent = energy <= p.silence_ratio * energy.max()
    for i, k in enumerate(path):
        s, e = times[i], times[i + 1]
        if e <= s:
            continue
        lab = "N" if silent[i] else labels[k][0]
        if segs and segs[-1]["c"] == lab:
            segs[-1]["e"] = e
        else:
            segs.append({"c": lab, "s": s, "e": e})
    return [{"c": s["c"], "s": round(float(s["s"]), 3), "e": round(float(s["e"]), 3)} for s in segs]
