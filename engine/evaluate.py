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

CHORD_METRICS = ("root", "majmin", "sevenths")
COLUMNS = [("root", "Korijen"), ("majmin", "Dur/mol"), ("sevenths", "Septakordi"), ("beats", "Taktovi")]
AVERAGE = "PROSJEK"

_QUALITY = {"": "maj", "m": "min", "7": "7", "maj7": "maj7", "m7": "min7", "dim": "dim", "dim7": "dim7",
            "aug": "aug", "sus2": "sus2", "sus4": "sus4", "6": "maj6", "m6": "min6", "9": "9", "add9": "maj(9)"}
_DEGREE = ["1", "b2", "2", "b3", "3", "4", "b5", "5", "b6", "6", "b7", "7"]
_LABEL = re.compile(r"^([A-H])([#b]?)(.*?)(?:/([A-H][#b]?))?$")


def _note(name: str) -> str:
    return "B" + name[1:] if name.startswith("H") else name


def to_mirex(label: str) -> str:
    label = label.strip()
    if label == "N":
        return "N"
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


def _intervals(segs: list[dict]) -> tuple[np.ndarray, list[str]]:
    return np.array([[s["s"], s["e"]] for s in segs], dtype=float), [to_mirex(s["c"]) for s in segs]


def evaluate_chords(ref: list[dict], est: list[dict]) -> dict[str, float]:
    ref_iv, ref_lab = _intervals(ref)
    est_iv, est_lab = _intervals(est)
    scores = mir_eval.chord.evaluate(ref_iv, ref_lab, est_iv, est_lab)
    return {k: float(scores[k]) for k in CHORD_METRICS}


def evaluate_beats(ref: list[float], est: list[float]) -> float:
    return float(mir_eval.beat.f_measure(np.asarray(ref, dtype=float), np.asarray(est, dtype=float)))


def evaluate_song(gt: dict, analysis: dict) -> dict[str, float]:
    res = evaluate_chords(gt["chords"], analysis["chords"])
    if gt.get("beats"):
        res["beats"] = evaluate_beats(gt["beats"], analysis.get("beats", []))
    return res


def evaluate_dir(gt_dir: Path, pred_dir: Path) -> dict[str, dict[str, float]]:
    results: dict[str, dict[str, float]] = {}
    for gt_path in sorted(Path(gt_dir).glob("*.json")):
        song = gt_path.stem
        pred_path = Path(pred_dir) / song / "analysis.json"
        if not pred_path.exists():
            raise FileNotFoundError(f"Nema analize za pjesmu '{song}': {pred_path}")
        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        analysis = json.loads(pred_path.read_text(encoding="utf-8"))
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
