"""Mjerenje tačnosti analize prema provjerenim akordima (ground truth).

Format `ground_truth/<pjesma>.json`:
    {"song": "Naziv", "chords": [{"c": "Bm", "s": 0.0, "e": 2.1}, ...], "beats": [0.5, 1.0, ...]}
`beats` nije obavezan. Oznake akorada: Bm, F#, E7, Emaj7, Bm7, E/G#, Asus4, Bdim, N (bez akorda);
H i Hm se čitaju kao B i Bm, a B je engleski B (ne B♭).
"""
import json
import re
from pathlib import Path

import mir_eval
import numpy as np

from engine.jsonio import read_json  # noqa: F401  (dio javnog interfejsa)

CHORD_METRICS = ("root", "majmin", "sevenths")
COLUMNS = [("root", "Korijen"), ("majmin", "Dur/mol"), ("sevenths", "Septakordi"), ("beats", "Taktovi")]
AVERAGE = "PROSJEK"

_QUALITY = {"": "maj", "m": "min", "7": "7", "maj7": "maj7", "m7": "min7", "dim": "dim", "dim7": "dim7",
            "aug": "aug", "sus2": "sus2", "sus4": "sus4", "sus": "sus4", "7sus4": "sus4(b7)", "7sus2": "sus2(b7)", "6": "maj6", "m6": "min6",
            "6/9": "maj6(9)", "9": "9", "add9": "maj(9)", "maj9": "maj9", "m9": "min9", "m7b5": "hdim7",
            "m7-5": "hdim7", "5": "5", "11": "11", "13": "13"}
_DEGREE = ["1", "b2", "2", "b3", "3", "4", "b5", "5", "b6", "6", "b7", "7"]
_LABEL = re.compile(r"^([A-H])([#b]?)(.*?)(?:/([A-H][#b]?))?$")


def _note(name: str) -> str:
    return "B" + name[1:] if name.startswith("H") else name


def to_mirex(label: str) -> str:
    label = label.strip()
    if label in ("N", "N.C."):
        return "N"
    if label == "X":
        return "X"
    m = _LABEL.match(label)
    if not m or m.group(3) not in _QUALITY:
        raise ValueError(f"Nepoznat akord: '{label}'")
    root = _note(m.group(1) + m.group(2))
    out = f"{root}:{_QUALITY[m.group(3)]}"
    if m.group(4):
        semis = (mir_eval.chord.pitch_class_to_semitone(_note(m.group(4)))
                 - mir_eval.chord.pitch_class_to_semitone(root)) % 12
        out += "/" + _DEGREE[semis]
    return out


def is_chord_label(token: str) -> bool:
    try:
        to_mirex(token)
    except ValueError:
        return False
    return True


def is_reviewed(gt: dict) -> bool:
    return gt.get("reviewed") is True


def unreviewed_songs(gt_dir: Path) -> list[str]:
    return [p.stem for p in sorted(Path(gt_dir).glob("*.json")) if not is_reviewed(read_json(p))]


def _intervals(segs: list[dict]) -> tuple[np.ndarray, list[str]]:
    return np.array([[s["s"], s["e"]] for s in segs], dtype=float), [to_mirex(s["c"]) for s in segs]


def evaluate_chords(ref: list[dict], est: list[dict]) -> dict[str, float]:
    ref_iv, ref_lab = _intervals(ref)
    est_iv, est_lab = _intervals(est)
    # procjena se reže na raspon reference; segmenti koji tako ostanu bez trajanja se izbace
    est_iv, est_lab = mir_eval.util.adjust_intervals(est_iv, est_lab, ref_iv.min(), ref_iv.max(),
                                                     mir_eval.chord.NO_CHORD, mir_eval.chord.NO_CHORD)
    keep = est_iv[:, 1] > est_iv[:, 0]
    est_iv, est_lab = est_iv[keep], [lab for lab, k in zip(est_lab, keep) if k]
    intervals, r, e = mir_eval.util.merge_labeled_intervals(ref_iv, ref_lab, est_iv, est_lab)
    durations = mir_eval.util.intervals_to_durations(intervals)
    return {k: float(mir_eval.chord.weighted_accuracy(getattr(mir_eval.chord, k)(r, e), durations))
            for k in CHORD_METRICS}


BEAT_WINDOW = 0.07  # s, isti prozor kao mir_eval f_measure


def evaluate_beats(ref: list[float], est: list[float]) -> float:
    ref_a, est_a = np.asarray(ref, dtype=float), np.asarray(est, dtype=float)
    if len(ref_a):  # udarci izvan raspona reference se ne broje
        est_a = est_a[(est_a >= ref_a.min() - BEAT_WINDOW) & (est_a <= ref_a.max() + BEAT_WINDOW)]
    return float(mir_eval.beat.f_measure(ref_a, est_a))


def evaluate_song(gt: dict, analysis: dict) -> dict[str, float]:
    res = evaluate_chords(gt["chords"], analysis["chords"])
    if gt.get("beats"):
        res["beats"] = evaluate_beats(gt["beats"], analysis.get("beats", []))
    return res


def evaluate_dir(gt_dir: Path, pred_dir: Path) -> dict[str, dict[str, float]]:
    results: dict[str, dict[str, float]] = {}
    for gt_path in sorted(Path(gt_dir).glob("*.json")):
        song = gt_path.stem
        gt = read_json(gt_path)
        if not is_reviewed(gt):
            continue
        pred_path = Path(pred_dir) / song / "analysis.json"
        if not pred_path.exists():
            raise FileNotFoundError(f"Nema analize za pjesmu '{song}': {pred_path}")
        analysis = read_json(pred_path)
        try:
            results[song] = evaluate_song(gt, analysis)
        except ValueError as e:
            raise ValueError(f"{song}: {e}") from e
    if results:
        keys = {k for r in results.values() for k in r}
        results[AVERAGE] = {k: float(np.mean([r[k] for r in results.values() if k in r])) for k in keys}
    return results


def _table(songs: list[str], cell) -> str:
    header = ["Pjesma"] + [title for _, title in COLUMNS]
    rows = [[song] + [cell(song, key) for key, _ in COLUMNS] for song in songs]
    widths = [max(len(r[i]) for r in [header] + rows) for i in range(len(header))]
    line = lambda r: " | ".join(c.ljust(w) for c, w in zip(r, widths))
    return "\n".join([line(header), "-+-".join("-" * w for w in widths)] + [line(r) for r in rows])


def _pct(v: float) -> str:
    return f"{100 * v:.1f}"


def format_table(results: dict[str, dict[str, float]]) -> str:
    return _table(list(results), lambda s, k: _pct(results[s][k]) if k in results[s] else "–")


def compare(before: dict[str, dict[str, float]], after: dict[str, dict[str, float]]) -> str:
    songs = [s for s in after if s in before]

    def cell(song, key):
        a, b = before[song].get(key), after[song].get(key)
        if a is None or b is None:
            return "–"
        return f"{_pct(a)} → {_pct(b)} ({100 * (b - a):+.1f})"

    return _table(songs, cell)
