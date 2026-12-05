"""Akordi: chroma (CQT), šabloni dur/mol/7 + bas korijen, Viterbi izglađivanje po udarcima."""
import librosa
import mir_eval
import numpy as np

from engine.beats import Beats
from engine.config import ChordParams
from engine.stems import Stems

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def compute_chroma(st: Stems, hop: int, p: ChordParams) -> tuple[np.ndarray, np.ndarray]:
    tuning = (librosa.estimate_tuning(y=st.mix, sr=st.sr, bins_per_octave=p.bins_per_octave)
              if p.tuning_from_mix else None)
    chroma = librosa.feature.chroma_cqt(y=st.other + st.bass * p.bass_mix, sr=st.sr, hop_length=hop,
                                        bins_per_octave=p.bins_per_octave, tuning=tuning)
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


def beat_sync(chroma: np.ndarray, bass_chroma: np.ndarray, beats: Beats,
              duration: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Chroma po udarcima: C, B (12 x segmenti) i granice segmenata u sekundama (segmenti + 1)."""
    keep = beats.frames > 0  # udarac na okviru 0 bi dao segment bez trajanja
    bounds = np.concatenate([[0], beats.frames[keep], [chroma.shape[1]]])
    C = librosa.util.sync(chroma, bounds, aggregate=np.median)
    B = librosa.util.sync(bass_chroma, bounds, aggregate=np.median)
    times = np.concatenate([[0], beats.times[keep], [duration]])
    return C, B, times


def beat_loudness(st: Stems, hop: int, beats: Beats) -> np.ndarray:
    """Glasnoća harmonskog dijela (ostalo + bas) po istim segmentima kao beat_sync.

    Chroma je normirana po okviru, pa se iz nje tišina ne vidi; za to služi ova glasnoća.
    """
    return _beat_rms(st.other + st.bass, hop, beats)


def beat_bass(st: Stems, hop: int, beats: Beats) -> np.ndarray:
    """Glasnoća bas trake po segmentima kao beat_sync; kad bas utihne, možda nema pratnje."""
    return _beat_rms(st.bass, hop, beats)


def _beat_rms(y: np.ndarray, hop: int, beats: Beats) -> np.ndarray:
    rms = librosa.feature.rms(y=y, hop_length=hop)
    keep = beats.frames > 0
    bounds = np.concatenate([[0], beats.frames[keep], [rms.shape[1]]])
    return librosa.util.sync(rms, bounds, aggregate=np.mean)[0]


def template_for(label: str, p: ChordParams) -> tuple[np.ndarray, int]:
    """Normirani šablon iz tonova akorda (bilo koji akord iz rječnika) i korijen."""
    from engine.evaluate import to_mirex

    root, bitmap, _ = mir_eval.chord.encode(to_mirex(label))
    if root < 0:
        raise ValueError(f"Akord bez tonova nema šablon: '{label}'")
    t = np.roll(bitmap.astype(float), root)
    t[root] += p.root_boost
    return t / np.linalg.norm(t), int(root)


def chord_scores(C: np.ndarray, B: np.ndarray, templates: np.ndarray, roots: np.ndarray,
                 p: ChordParams) -> np.ndarray:
    """Skor (šabloni x segmenti): sličnost chrome sa šablonom + udio basa na korijenu."""
    Cn = C / (np.linalg.norm(C, axis=0, keepdims=True) + 1e-9)
    Bn = B / (B.max(axis=0, keepdims=True) + 1e-9)
    return templates @ Cn + p.bass_weight * Bn[roots, :]


# stupnjevi dur ljestvice (polutonovi od tonike) s rodom akorda, plus V relativnog mola (harmonijski mol)
_DIATONIC = [(0, ""), (2, "m"), (4, "m"), (5, ""), (7, ""), (7, "7"), (9, "m"), (4, ""), (4, "7")]


def diatonic_chords(tonic: str) -> set[str]:
    """Akordi tonaliteta: dur ljestvica od tonike i njen relativni mol (s V durom, kao u harmonijskom molu)."""
    t = NAMES.index(tonic)
    return {NAMES[(t + deg) % 12] + q for deg, q in _DIATONIC}


def chord_key(score: np.ndarray, labels: list[tuple[str, int]]) -> str:
    """Tonika (dur) čiji akordi najbolje objašnjavaju svaki udarac: zbir najbolje ocjene akorda iz tonaliteta.

    Krumhansl na chromi griješi kad gitara svira kvintne akorde (Smak: C umjesto F); ovo gleda akorde.
    """
    best = None
    for t in NAMES:
        ok = diatonic_chords(t)
        mask = np.array([name in ok for name, _ in labels])
        v = float(score[mask].max(axis=0).sum())
        if best is None or v > best[0]:
            best = (v, t)
    return best[1]


def heard_thirds(C: np.ndarray, score: np.ndarray, labels: list[tuple[str, int]], key_chords: set[str],
                 gate: float, min_beats: int = 4) -> set[str]:
    """Akordi van tonaliteta kojima se kroz pjesmu jasno čuje vlastita terca.

    Za akord van tonaliteta čiji je par istog korijena (E za Em, Dm za D) u tonalitetu: na udarcima gdje je taj
    korijen najjači, (medijan vlastite terce − medijan tuđe terce) / medijan korijena. Kvintni akordi na
    distorziranoj gitari (Smak) imaju tu razliku malu (D 0,10, G 0,05), pa o duru i molu odlučuje tonalitet;
    Sinanov E dur ima 0,15 i ostaje dur.
    """
    Cn = C / (np.linalg.norm(C, axis=0, keepdims=True) + 1e-9)
    roots = np.array([r for _, r in labels])
    best_root = roots[np.argmax(score, axis=0)]
    heard = set()
    for name, r in labels:
        quality = name[len(NAMES[r]):]
        twin = NAMES[r] + ("" if quality == "m" else "m")
        if name in key_chords or twin not in key_chords:
            continue
        sel = best_root == r
        if sel.sum() < min_beats:
            continue
        own, other = ((r + 3) % 12, (r + 4) % 12) if quality == "m" else ((r + 4) % 12, (r + 3) % 12)
        contrast = (np.median(Cn[own, sel]) - np.median(Cn[other, sel])) / (np.median(Cn[r, sel]) + 1e-9)
        if contrast >= gate:
            heard.add(name)
    return heard


def recognize_chords(chroma: np.ndarray, bass_chroma: np.ndarray, beats: Beats, duration: float,
                     p: ChordParams) -> list[dict]:
    C, B, times = beat_sync(chroma, bass_chroma, beats, duration)
    T, labels = chord_templates(p)
    roots = np.array([r for _, r in labels])
    score = chord_scores(C, B, T, roots, p)
    sevenths = np.array([name[len(NAMES[r]):] == "7" for name, r in labels])
    score[sevenths] -= p.seventh_penalty
    if p.key_penalty > 0 and score.shape[1] > 0:
        # dur ili mol se na kvintnim akordima ne čuje; tad odlučuje tonalitet pjesme
        ok = diatonic_chords(chord_key(score, labels))
        if p.key_third_gate > 0:
            ok = ok | heard_thirds(C, score, labels, ok, p.key_third_gate)
        score[np.array([name not in ok for name, _ in labels])] -= p.key_penalty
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
