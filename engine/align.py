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
GAP_BASS_DB = 5.0        # dio bez pratnje: bas (izglađen) ovoliko dB tiši od medijana pjesme...
GAP_CLARITY_DROP = 0.05  # ...i jasnoća akorada u tom dijelu u prosjeku ovoliko ispod medijana pjesme
GAP_MIN_BEATS = 8        # kraći pad basa je pauza ili prelaz, ne dio bez pratnje
GAP_SMOOTH = 8           # udaraca za izglađivanje basa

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


def _best_free(C, B, p: ChordParams) -> np.ndarray:
    """Najbolji skor slobodnog dur/mol akorda po udarcu: koliko se jasno uopšte čuje neki akord."""
    free = [template_for(n + q, p) for n in NAMES for q in ("", "m")]
    return chord_scores(C, B, np.array([t for t, _ in free]), np.array([r for _, r in free]), p).max(axis=0)


def _silent(loudness: np.ndarray, p: ChordParams) -> np.ndarray:
    return loudness <= p.silence_ratio * (loudness.max() + 1e-12)


def accompaniment_gaps(C, B, bass: np.ndarray, p: ChordParams,
                       silent: np.ndarray | None = None) -> list[tuple[int, int]]:
    """Dijelovi bez pratnje (npr. samo glas i bubanj), kao [od, do) u udarcima.

    Bas utihne, a akord se ne čuje jasno; tišina nije dio bez pratnje (ona je N.C.).
    """
    db = 20 * np.log10(np.asarray(bass, dtype=float) + 1e-9)
    rel = db - np.median(db)
    k = GAP_SMOOTH
    padded = np.pad(rel, (k // 2, k - k // 2 - 1), mode="edge")
    low = np.convolve(padded, np.ones(k) / k, mode="valid") <= -GAP_BASS_DB
    if silent is not None:
        low &= ~silent
    clarity = _best_free(C, B, p)
    med = float(np.median(clarity))
    runs, t, T = [], 0, len(low)
    while t < T:
        if not low[t]:
            t += 1
            continue
        a = t
        while t < T and low[t]:
            t += 1
        if runs and a - runs[-1][1] <= GAP_SMOOTH:  # bas se nakratko vratio: i dalje isti dio
            runs[-1] = (runs[-1][0], t)
        else:
            runs.append((a, t))
    return [(a, b) for a, b in runs
            if b - a >= GAP_MIN_BEATS and clarity[a:b].mean() < med - GAP_CLARITY_DROP]


def _retime(path: np.ndarray, gaps: list[tuple[int, int]], labels: list[str]) -> tuple[np.ndarray, list]:
    """U dijelu bez pratnje akordi dobiju trajanje koje isti akordi (isti susjedi) imaju drugdje u pjesmi."""
    K, T = len(labels), len(path)
    path = path.copy()
    spans = []
    for a, b in gaps:  # proširi do granica akorada koje dio bez pratnje dotiče
        while a > 0 and path[a - 1] == path[a]:
            a -= 1
        while b < T and path[b] == path[b - 1]:
            b += 1
        if spans and a <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(b, spans[-1][1]))
        else:
            spans.append((a, b))
    inside = np.zeros(T, dtype=bool)
    for a, b in spans:
        inside[a:b] = True

    def key(k):
        return (labels[k - 2] if k > 1 else None, labels[k - 1], labels[k] if k < K else None)

    by_key, by_label = {}, {}
    for k in range(1, K + 1):
        beats = path == k
        if beats.any() and not (beats & inside).any():
            by_key.setdefault(key(k), []).append(int(beats.sum()))
            by_label.setdefault(labels[k - 1], []).append(int(beats.sum()))
    every = [d for v in by_label.values() for d in v] or [1]

    def typical(k):
        d = by_key.get(key(k)) or by_label.get(labels[k - 1]) or every
        return float(np.median(d))

    for a, b in spans:
        states = list(dict.fromkeys(int(k) for k in path[a:b]))
        if 0 in states or K + 1 in states or b - a < len(states):
            continue
        w = np.array([typical(k) for k in states])
        ends = np.round(np.cumsum(w) / w.sum() * (b - a)).astype(int)
        start = 0
        for i, k in enumerate(states):
            end = min(max(ends[i], start + 1), (b - a) - (len(states) - 1 - i))
            path[a + start:a + end] = k
            start = end
    return path, spans


def _emissions(labels: list[str], C, B, p: ChordParams, loudness: np.ndarray | None,
               flat: np.ndarray | None = None) -> np.ndarray:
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
    E[0] = E[-1] = np.maximum(outside, _best_free(C, B, p) - X_MARGIN)
    # tišina: nijedan akord iz teksta ne može biti bolji od „van teksta“ ni od N.C.
    if loudness is not None and idx:
        silent = _silent(loudness, p)
        rows = np.array([i + 1 for i in idx])
        E[np.ix_(rows, silent)] = np.minimum(E[np.ix_(rows, silent)], outside - 1.0)
        E[0, silent] = E[-1, silent] = outside
    # bez pratnje: snimak tu ne govori ništa o akordima, pa ne bira nijedan
    if flat is not None:
        E[:, flat] = outside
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
                loudness: np.ndarray | None = None, bass: np.ndarray | None = None) -> AlignResult:
    base = [c.label for c in chart.chords]
    T = C.shape[1]
    if len(base) > T:
        raise ValueError(f"Tekst ima više akorada ({len(base)}) nego snimak udaraca ({T})")

    gaps = []
    if bass is not None:
        gaps = accompaniment_gaps(C, B, bass, p, _silent(loudness, p) if loudness is not None else None)
    flat = np.zeros(T, dtype=bool)
    for a, b in gaps:
        flat[a:b] = True

    runs = []
    for shift in range(12):
        labels = [transpose_label(lab, shift) for lab in base]
        E = _emissions(labels, C, B, p, loudness, flat)
        score, path = _viterbi_lr(E)
        runs.append((score, shift, labels, path))
    runs.sort(key=lambda r: r[0], reverse=True)
    score, shift, labels, path = runs[0]
    margin = score - runs[1][0]

    path, spans = _retime(path, gaps, labels)
    segs = _segments(path, labels, times)

    # sigurnost: dodijeljeni akord prema najboljem DRUGOM osnovnom šablonu (dur/mol/7) na istim dobama
    from engine.evaluate import to_mirex

    Tm, tl = chord_templates(p)
    basic = chord_scores(C, B, Tm, np.array([r for _, r in tl]), p)
    basic_keys = [to_mirex(name) for name, _ in tl]
    E = _emissions(labels, C, B, p, loudness, flat)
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
        if any(a <= t < b for a, b in spans for t in s["beats"]) and s["c"] != "X":
            s["flag"] = True  # po obrascu, ne po zvuku: neka čovjek provjeri

    warnings = []
    if T >= MISMATCH_WINDOW:
        roll = np.convolve(per_beat, np.ones(MISMATCH_WINDOW) / MISMATCH_WINDOW, mode="valid")
        low = roll < min(0.0, float(np.median(per_beat)) - MISMATCH_DROP)
        starts = np.flatnonzero(low & ~np.concatenate([[False], low[:-1]]))
        starts = [i for i in starts if not any(a - MISMATCH_WINDOW <= i < b for a, b in spans)]
        warnings += [f"Bez pratnje od {_mmss(times[a])} do {_mmss(times[b])}: akordi su postavljeni po obrascu "
                     f"ostatka pjesme, provjeri ih" for a, b in gaps]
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

    # conf: sigurnost iz koje nastaje flag (X i N nemaju šablon: None); čuva se da se izmjeri hvata li „?“ greške
    chords = [{"c": s["c"], "s": round(s["s"], 3), "e": round(s["e"], 3), "flag": bool(s["flag"]), "src": int(s["src"]),
               "conf": None if conf.get(id(s)) is None else round(conf[id(s)], 3)}
              for s in segs if s["e"] > s["s"]]
    return AlignResult(
        chords=chords,
        sections=[{"name": s["name"], "s": round(s["s"], 3), "e": round(s["e"], 3)} for s in sections],
        transpose=shift if shift <= 6 else shift - 12,
        score_margin=round(float(margin), 3),
        warnings=warnings,
    )
