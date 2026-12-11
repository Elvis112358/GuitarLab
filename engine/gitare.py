"""Podjela nota gitare na Lead i Ritam (dopuna faze 11 B, spec 2026-12-10-faza11b-dvije-gitare-design.md).

Lead: lickovi, melodija, ukrasi, viši tonovi. Ritam: hvatovi, rifovi, razloženi akordi bliže basu. Svaka nota dobija
rezultat iz osobina (pozitivno = lead), hvatovi su ritam, a pojedinačne note i izdvojena najviša nota hvata idu kroz
Viterbi s dva stanja i cijenom promjene, da fraza ostane u jednoj ulozi.
"""
from bisect import bisect_right
from functools import lru_cache

import numpy as np

from engine.config import SplitParams

LEAD, RITAM = "lead", "ritam"


@lru_cache(maxsize=256)
def _chord_pcs(label: str) -> frozenset[int]:
    import mir_eval

    from engine.evaluate import to_mirex

    try:
        root, bitmap, _ = mir_eval.chord.encode(to_mirex(label))
    except Exception:
        return frozenset()
    if root < 0:
        return frozenset()
    return frozenset((root + i) % 12 for i in np.flatnonzero(bitmap))


def _chord_at(chords: list[dict], starts: list[float], t: float) -> str | None:
    k = bisect_right(starts, t) - 1
    return chords[k]["c"] if k >= 0 and t < chords[k]["e"] else None


def _bar(beats: list[float]) -> float:
    """Dužina takta iz udaraca (4/4); bez udaraca 2 s."""
    return float(np.median(np.diff(beats))) * 4 if len(beats) > 1 else 2.0


def _events(notes: list[dict], window: float) -> list[list[int]]:
    order = sorted(range(len(notes)), key=lambda i: (notes[i]["s"], notes[i]["p"]))
    ev: list[list[int]] = []
    for i in order:
        if ev and notes[i]["s"] - notes[ev[-1][0]]["s"] <= window:
            ev[-1].append(i)
        else:
            ev.append([i])
    return ev


def _separated_top(notes: list[dict], ev: list[int], p: SplitParams) -> int | None:
    """Najviša nota hvata koja je bar top_gap polutonova iznad ostalih (melodija iznad akorda)."""
    if len(ev) < p.ritam_poly:
        return None
    by_pitch = sorted(ev, key=lambda i: notes[i]["p"])
    return by_pitch[-1] if notes[by_pitch[-1]]["p"] - notes[by_pitch[-2]]["p"] >= p.top_gap else None


def role_scores(notes: list[dict], chords: list[dict], beats: list[float], bass: list[dict],
                p: SplitParams) -> list[float]:
    """Rezultat po noti: pozitivno znači lead, negativno ritam."""
    if not notes:
        return []
    events = _events(notes, p.chord_window)
    size, top, ev_of = [0] * len(notes), set(), [0] * len(notes)
    for k, ev in enumerate(events):
        for i in ev:
            size[i], ev_of[i] = len(ev), k
        if (t := _separated_top(notes, ev, p)) is not None:
            top.add(t)
    starts = np.array([n["s"] for n in notes])
    pitches = np.array([n["p"] for n in notes], dtype=float)
    bar = _bar(beats)
    ch = sorted(chords, key=lambda c: c["s"])
    ch_starts = [c["s"] for c in ch]
    ev_start = [notes[ev[0]]["s"] for ev in events]
    out = []
    for i, n in enumerate(notes):
        s = 0.0
        if size[i] >= p.ritam_poly and i not in top:
            s -= p.w_poly
        med = float(np.median(pitches[np.abs(starts - n["s"]) <= 2 * bar]))
        s += p.w_height * float(np.clip((n["p"] - med) / 12, -1, 1))
        label = _chord_at(ch, ch_starts, n["s"])
        pcs = _chord_pcs(label) if label else frozenset()
        if pcs:
            s += p.w_chord_tone * (0.5 if n["p"] % 12 not in pcs else -0.5)
        prev_bar = np.abs(starts - (n["s"] - bar)) <= 0.06
        if np.any(pitches[prev_bar] % 12 == n["p"] % 12):
            s -= 0.5 * p.w_repeat
        if size[i] < p.ritam_poly:
            k = ev_of[i]
            near = [ev_start[j] for j in (k - 1, k + 1) if 0 <= j < len(events)
                    and len(events[j]) < p.ritam_poly]
            if any(abs(t - n["s"]) < p.fast_ioi for t in near):
                s += 0.5 * p.w_fast
        if any(b["s"] <= n["s"] < b["e"] and n["p"] - b["p"] < 12 for b in bass):
            s -= 0.5 * p.w_height
        out.append(s)
    return out


def smooth_roles(scores: list[float], gaps: list[float], p: SplitParams) -> list[str]:
    """Viterbi s dva stanja (ritam, lead): cijena uloge je ±rezultat, promjena košta switch_cost, a četvrtinu toga
    kad je razmak do prethodnog događaja veći od fraza_gap (nova fraza)."""
    if not scores:
        return []
    cost = np.array([scores[0], -scores[0]])  # [ritam, lead]
    back = []
    for sc, gap in zip(scores[1:], gaps[1:]):
        sw = p.switch_cost / 4 if gap > p.fraza_gap else p.switch_cost
        stay, move = cost, cost[::-1] + sw
        prev = np.where(stay <= move, [0, 1], [1, 0])
        cost = np.minimum(stay, move) + np.array([sc, -sc])
        back.append(prev)
    state = int(np.argmin(cost))
    path = [state]
    for prev in reversed(back):
        state = int(prev[state])
        path.append(state)
    return [LEAD if s else RITAM for s in reversed(path)]


def split_roles(notes: list[dict], chords: list[dict], beats: list[float], bass: list[dict],
                p: SplitParams) -> list[str]:
    """Uloga po noti ("lead" ili "ritam"), istim redom kao notes."""
    if not notes:
        return []
    scores = role_scores(notes, chords, beats, bass, p)
    roles = [RITAM] * len(notes)
    items: list[tuple[float, list[int]]] = []  # (početak, note) za Viterbi
    for ev in _events(notes, p.chord_window):
        if len(ev) >= p.ritam_poly:
            if (t := _separated_top(notes, ev, p)) is not None:
                items.append((notes[t]["s"], [t]))
        else:
            items.append((notes[ev[0]]["s"], ev))
    items.sort(key=lambda x: x[0])
    sc = [float(np.mean([scores[i] for i in idx])) for _, idx in items]
    gaps = [0.0] + [b[0] - a[0] for a, b in zip(items, items[1:])]
    for (_, idx), role in zip(items, smooth_roles(sc, gaps, p)):
        for i in idx:
            roles[i] = role
    if roles.count(LEAD) < p.min_lead_share * len(notes):
        return [RITAM] * len(notes)
    return roles


SIDE = {"guitar_a": "lijevo", "guitar_b": "desno"}
NAME = {LEAD: "Lead gitara", RITAM: "Ritam gitara"}


def _lead_share(notes: list[dict], ref: list[dict], ref_roles: list[str], tol: float) -> float | None:
    """Udio lead uloga među notama trake koje imaju par (isti ton, početak ±tol) u podijeljenim notama cijele gitare."""
    by_pitch: dict[int, list[int]] = {}
    for i, r in enumerate(ref):
        by_pitch.setdefault(int(r["p"]), []).append(i)
    votes = []
    for n in notes:
        cand = [i for i in by_pitch.get(int(n["p"]), []) if abs(ref[i]["s"] - n["s"]) <= tol]
        if cand:
            votes.append(ref_roles[min(cand, key=lambda i: abs(ref[i]["s"] - n["s"]))] == LEAD)
    return sum(votes) / len(votes) if votes else None


def stereo_layers(tracks: dict[str, list[dict]], ref: list[dict], ref_roles: list[str], chords: list[dict],
                  beats: list[float], bass: list[dict], p: SplitParams, tol: float = 0.05) -> list[dict]:
    """Slojevi izvora „stereo“: svaka traka (guitar_a lijevo, guitar_b desno) je jedan sloj sa svim svojim notama.
    Uloga trake je većina uloga njenih nota u podjeli cijele gitare (bez parova: podjela same trake). Traka s više
    lead nota dobija id „lead“, druga „ritam“; kad su obje iste uloge, nazivi nose stranu."""
    share = {}
    for name, notes in tracks.items():
        s = _lead_share(notes, ref, ref_roles, tol)
        if s is None:
            own = split_roles(notes, chords, beats, bass, p)
            s = own.count(LEAD) / len(own) if own else 0.0
        share[name] = s
    order = sorted(tracks, key=lambda n: (-share[n], n))  # prva ima više lead nota
    roles = {n: LEAD if share[n] > 0.5 else RITAM for n in order}
    same = len(set(roles.values())) == 1
    out = []
    for lid, name in zip((LEAD, RITAM), order):
        naziv = f"{NAME[roles[name]]} ({SIDE.get(name, name)})" if same else NAME[roles[name]]
        out.append({"id": lid, "naziv": naziv, "uloga": roles[name], "traka": name, "notes": tracks[name]})
    return out
