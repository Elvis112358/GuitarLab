"""Poravnanje teksta s akordima sa snimkom.

Redoslijed akorada je poznat iz teksta; traži se samo na kojem udarcu svaki počinje. Lijevo-desni
model: stanje „van teksta“ (X) na početku, akordi iz teksta tim redom, „van teksta“ na kraju. Iz stanja
se ostaje ili prelazi u sljedeće, bez preskakanja. Isprobaju se svih 12 transpozicija teksta.
"""
import re
from dataclasses import dataclass, field

import numpy as np

from engine.chart import Chart
from engine.chords import NAMES, chord_scores, chord_templates, template_for
from engine.config import ChordParams

OUTSIDE_QUANTILE = 0.2   # skor stanja X i N: ovaj percentil skorova akorada pjesme
FLAG_QUANTILE = 0.1      # donjih 10 % akorada po sigurnosti se označi za pregled
MISMATCH_WINDOW = 8      # doba
X_MARGIN = 0.4          # uvod/kraj van teksta: X kad je akord iz teksta ovoliko gori od najboljeg slobodnog dur/mol
MISMATCH_DROP = 0.15     # klizni prosjek sigurnosti ovoliko ispod medijana pjesme = moguće neslaganje

_LABEL = re.compile(r"^([A-H])([#b]?)(.*?)(?:/([A-H])([#b]?))?$")
_FLAT = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#", "Cb": "B", "Fb": "E"}


def _pc(letter: str, acc: str) -> int:
    name = ("B" if letter == "H" else letter) + acc
    name = _FLAT.get(name, name)
    if name == "E#":
        return 5
    if name == "B#":
        return 0
    return NAMES.index(name)


def transpose_label(label: str, semis: int) -> str:
    if label in ("N", "X"):
        return label
    m = _LABEL.match(label)
    if not m:
        raise ValueError(f"Nepoznat akord: '{label}'")
    out = NAMES[(_pc(m.group(1), m.group(2)) + semis) % 12] + m.group(3)
    if m.group(4):
        out += "/" + NAMES[(_pc(m.group(4), m.group(5)) + semis) % 12]
    return out


@dataclass
class AlignResult:
    chords: list[dict]
    sections: list[dict]
    transpose: int
    score_margin: float
    warnings: list[str] = field(default_factory=list)


def _emissions(labels: list[str], C, B, p: ChordParams, loudness: np.ndarray | None) -> np.ndarray:
    """Skor (stanja x udarci); stanja: X, akordi iz teksta, X."""
    idx = [i for i, lab in enumerate(labels) if lab not in ("N", "X")]
    E = np.zeros((len(labels) + 2, C.shape[1]))
    if idx:
        temps = [template_for(labels[i], p) for i in idx]
        scores = chord_scores(C, B, np.array([t for t, _ in temps]), np.array([r for _, r in temps]), p)
        E[[i + 1 for i in idx]] = scores
        outside = np.quantile(scores, OUTSIDE_QUANTILE)
    else:
        outside = 0.0
    for i, lab in enumerate(labels):
        if lab in ("N", "X"):
            E[i + 1] = outside
    # X na početku i kraju: svirani dio koji tekst ne bilježi pobijedi kad akord iz teksta
    # tu jasno gubi od nekog slobodnog dur/mol akorda
    free = [template_for(n + q, p) for n in NAMES for q in ("", "m")]
    best_free = chord_scores(C, B, np.array([t for t, _ in free]), np.array([r for _, r in free]), p).max(axis=0)
    E[0] = E[-1] = np.maximum(outside, best_free - X_MARGIN)
    # tišina: nijedan akord iz teksta ne može biti bolji od „van teksta“ ni od N.C.
    if loudness is not None and idx:
        silent = loudness <= p.silence_ratio * (loudness.max() + 1e-12)
        rows = np.array([i + 1 for i in idx])
        E[np.ix_(rows, silent)] = np.minimum(E[np.ix_(rows, silent)], outside - 1.0)
        E[0, silent] = E[-1, silent] = outside
    return E


def _viterbi_lr(E: np.ndarray) -> tuple[float, np.ndarray]:
    """Najbolji put kroz lijevo-desna stanja; stanja 0 i K+1 smiju trajati 0 udaraca."""
    S, T = E.shape
    K = S - 2
    neg = -np.inf
    D = np.full((T, S), neg)
    back = np.zeros((T, S), dtype=np.int8)  # 0 = ostao, 1 = došao iz prethodnog
    D[0, 0] = E[0, 0]
    D[0, 1] = E[1, 0]
    for t in range(1, T):
        stay = D[t - 1]
        move = np.concatenate([[neg], D[t - 1, :-1]])
        # u akord 1 se može ući direktno iz X_start; u X_end samo iz zadnjeg akorda
        take_move = move > stay
        D[t] = np.where(take_move, move, stay) + E[:, t]
        back[t] = take_move
    end = K + 1 if D[-1, K + 1] >= D[-1, K] else K
    path = np.empty(T, dtype=int)
    k = end
    for t in range(T - 1, -1, -1):
        path[t] = k
        if t > 0 and back[t, k]:
            k -= 1
    return float(D[-1, end]), path


def _segments(path, labels, times) -> list[dict]:
    segs = []
    for t, k in enumerate(path):
        lab = "X" if k == 0 or k == len(labels) + 1 else labels[k - 1]
        src = -1 if lab == "X" and (k == 0 or k == len(labels) + 1) else k - 1
        if segs and segs[-1]["src"] == src and segs[-1]["k"] == k:
            segs[-1]["e"] = float(times[t + 1])
            segs[-1]["beats"].append(t)
        else:
            segs.append({"c": lab, "s": float(times[t]), "e": float(times[t + 1]), "src": src, "k": k, "beats": [t]})
    return segs


def _mmss(sec: float) -> str:
    return f"{int(sec // 60)}:{int(sec % 60):02d}"


def align_chart(chart: Chart, C: np.ndarray, B: np.ndarray, times: np.ndarray, p: ChordParams,
                loudness: np.ndarray | None = None) -> AlignResult:
    base = [c.label for c in chart.chords]
    T = C.shape[1]
    if len(base) > T:
        raise ValueError(f"Tekst ima više akorada ({len(base)}) nego snimak udaraca ({T})")

    runs = []
    for shift in range(12):
        labels = [transpose_label(lab, shift) for lab in base]
        E = _emissions(labels, C, B, p, loudness)
        score, path = _viterbi_lr(E)
        runs.append((score, shift, labels, path))
    runs.sort(key=lambda r: r[0], reverse=True)
    score, shift, labels, path = runs[0]
    margin = score - runs[1][0]

    segs = _segments(path, labels, times)

    # sigurnost: dodijeljeni akord prema najboljem DRUGOM osnovnom šablonu (dur/mol/7) na istim dobama
    from engine.evaluate import to_mirex

    Tm, tl = chord_templates(p)
    basic = chord_scores(C, B, Tm, np.array([r for _, r in tl]), p)
    basic_keys = [to_mirex(name) for name, _ in tl]
    E = _emissions(labels, C, B, p, loudness)
    assigned = E[path, np.arange(T)]
    per_beat = assigned - basic.max(axis=0)
    conf = {}
    for s in segs:
        if s["c"] in ("X", "N"):
            continue
        others = [i for i, k in enumerate(basic_keys) if k != to_mirex(s["c"])]
        conf[id(s)] = float((assigned[s["beats"]] - basic[np.ix_(others, s["beats"])].max(axis=0)).mean())
    cutoff = np.quantile(list(conf.values()), FLAG_QUANTILE) if conf else 0.0
    for s in segs:
        c = conf.get(id(s))
        s["flag"] = c is not None and (c < 0 or c < cutoff)

    warnings = []
    if T >= MISMATCH_WINDOW:
        roll = np.convolve(per_beat, np.ones(MISMATCH_WINDOW) / MISMATCH_WINDOW, mode="valid")
        low = roll < min(0.0, float(np.median(per_beat)) - MISMATCH_DROP)
        starts = np.flatnonzero(low & ~np.concatenate([[False], low[:-1]]))
        warnings += [f"Moguće neslaganje teksta i snimka od {_mmss(times[i])}" for i in starts]
    for s in segs:
        if s["src"] >= 0 and chart.chords[s["src"]].beats:
            want, got = chart.chords[s["src"]].beats, len(s["beats"])
            if abs(got - want) > 0.5 * want:
                warnings.append(f"Instrumental u redu {chart.chords[s['src']].line}: tekst kaže {want:g} doba, "
                                f"u snimku {got}")

    sections = []
    for s in segs:
        if s["src"] < 0:
            continue
        sec = chart.chords[s["src"]].section
        name = chart.sections[sec].name
        if sections and sections[-1]["idx"] == sec:
            sections[-1]["e"] = s["e"]
        else:
            sections.append({"name": name, "s": s["s"], "e": s["e"], "idx": sec})

    chords = [{"c": s["c"], "s": round(s["s"], 3), "e": round(s["e"], 3), "flag": bool(s["flag"]), "src": int(s["src"])}
              for s in segs if s["e"] > s["s"]]
    return AlignResult(
        chords=chords,
        sections=[{"name": s["name"], "s": round(s["s"], 3), "e": round(s["e"], 3)} for s in sections],
        transpose=shift if shift <= 6 else shift - 12,
        score_margin=round(float(margin), 3),
        warnings=warnings,
    )
