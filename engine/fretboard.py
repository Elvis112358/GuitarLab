"""Pozicije nota na vratu gitare: žica i prag po mjeri ruke.

assign_positions (faza 11 B): note koje zvuče zajedno su jedan događaj (hvat); za svaki događaj se nabroje hvatovi
(svaka nota na svojoj žici, raspon prstiju), a Viterbi bira niz hvatova s najmanjim ukupnim troškom (pomak ruke,
raspon, preskočene žice, prazne žice van prve pozicije). assign_positions_greedy je stari izbor nota po notu; ostaje
samo za mjerenje prije/poslije (tools/mjeri_note.py) i zlatni test.
"""
from engine.config import FretParams

INF = float("inf")


def fold_bass(notes: list[dict], min_midi: int) -> None:
    for n in notes:
        while n["p"] < min_midi:
            n["p"] += 12


def assign_positions_greedy(notes: list[dict], pref: int, p: FretParams) -> list[dict | None]:
    prev, out = pref, []
    for n in notes:
        pm = n["p"]
        while pm < p.tuning[0]:
            pm += 12
        while pm > p.tuning[-1] + p.max_fret:
            pm -= 12
        options = [(s, pm - o) for s, o in enumerate(p.tuning) if 0 <= pm - o <= p.max_fret]
        if not options:
            out.append(None)
            continue
        string, fret = min(options, key=lambda sf: abs(sf[1] - prev)
                           + (p.open_penalty if sf[1] == 0 and prev > p.open_penalty_above else 0)
                           + p.pref_weight * abs(sf[1] - pref))
        prev = fret if fret > 0 else prev
        out.append({"str": string, "fret": fret, "gp": pm})
    return out


def hand_position(frets: list[int], prev: int) -> int:
    """Položaj ruke (prag kažiprsta): najniži pritisnuti prag; samo prazne žice zadržavaju prethodni položaj."""
    pressed = [f for f in frets if f > 0]
    return min(pressed) if pressed else prev


def _fit(pm: int, tuning: list[int], max_fret: int, fold: bool) -> int | None:
    if fold:
        while pm < tuning[0]:
            pm += 12
        while pm > tuning[-1] + max_fret:
            pm -= 12
    return pm if tuning[0] <= pm <= tuning[-1] + max_fret else None


def _events(notes: list[dict], window: float) -> list[list[int]]:
    order = sorted(range(len(notes)), key=lambda i: (notes[i]["s"], notes[i]["p"]))
    events: list[list[int]] = []
    for i in order:
        if events and notes[i]["s"] - notes[events[-1][0]]["s"] <= window:
            events[-1].append(i)
        else:
            events.append([i])
    return events


def _shapes(pitches: list[int], tuning: list[int], max_fret: int, p: FretParams) -> list[tuple[float, list[tuple]]]:
    """Svi hvatovi događaja: (lokalni trošak, [(žica, prag) po noti]); bez trošaka koji zavise od položaja ruke."""
    cands = [[(s, pm - o) for s, o in enumerate(tuning) if 0 <= pm - o <= max_fret] for pm in pitches]
    order = sorted(range(len(pitches)), key=lambda i: len(cands[i]))  # najmanje mogućnosti prvo
    out: list[tuple[float, list[tuple]]] = []
    pick: list[tuple | None] = [None] * len(pitches)

    def ok_span(lo: int, hi: int) -> bool:
        return hi - lo + 1 <= (p.span_high if lo >= p.span_high_from else p.span)

    def rec(k: int, used: set, lo: int, hi: int) -> None:
        if k == len(order):
            strings = sorted(s for s, _ in pick)
            holes = (strings[-1] - strings[0] + 1 - len(strings)) if strings else 0
            stretch = (hi - lo) if hi >= lo else 0
            out.append((p.stretch_weight * stretch + p.skip_weight * holes, list(pick)))
            return
        i = order[k]
        for s, f in cands[i]:
            if s in used:
                continue
            nlo, nhi = (min(lo, f), max(hi, f)) if f > 0 else (lo, hi)
            if f > 0 and not ok_span(nlo, nhi):
                continue
            pick[i] = (s, f)
            used.add(s)
            rec(k + 1, used, nlo, nhi)
            used.discard(s)
        pick[i] = None

    rec(0, set(), 10 ** 6, -1)
    out.sort(key=lambda x: x[0])
    return out[:p.max_options]


def assign_positions(notes: list[dict], pref: int, p: FretParams, *, max_fret: int | None = None,
                     tuning: list[int] | None = None, fold: bool = True) -> list[dict | None]:
    """Žica i prag za svaku notu, istim redom kao ulaz; None ako nota ne stane (van opsega ili izbačena iz hvata)."""
    tuning = list(tuning or p.tuning)
    max_fret = p.max_fret if max_fret is None else max_fret
    out: list[dict | None] = [None] * len(notes)
    # (indeksi nota, gp tonovi, hvatovi) po događaju
    events = []
    for ev in _events(notes, p.chord_window):
        keep = [(i, pm) for i in ev if (pm := _fit(int(notes[i]["p"]), tuning, max_fret, fold)) is not None]
        while keep:
            shapes = _shapes([pm for _, pm in keep], tuning, max_fret, p) if len(keep) <= len(tuning) else []
            if shapes:
                break
            weakest = min(keep, key=lambda x: (notes[x[0]].get("c", 1.0), -x[1]))
            keep.remove(weakest)
        if keep:
            events.append((keep, shapes, min(notes[i]["s"] for i, _ in keep), max(notes[i]["e"] for i, _ in keep)))
    if not events:
        return out

    # Viterbi: stanje je položaj ruke h (kažiprst na pragu h, prsti pokrivaju h … h + raspon − 1); hvat događaja
    # mora stati u ruku, pa nota unutar ruke ne pomjera ruku, a pomak ruke se plaća po pragu
    hands = range(1, max_fret + 1)
    prev = {h: (0.0 if h == pref else p.shift_weight * abs(h - pref)) for h in hands}
    back: list[dict[int, tuple[int, int]]] = []
    prev_end = -INF
    for keep, shapes, start, end in events:
        w = p.shift_weight * (p.rest_factor if start - prev_end >= p.shift_rest else 1.0)
        # najjeftiniji dolazak u svaki položaj iz prethodnog događaja
        arrive = {h: min((prev[g] + w * abs(h - g), g) for g in hands) for h in hands}
        cur: dict[int, float] = {}
        bp: dict[int, tuple[int, int]] = {}
        for k, (local, pick) in enumerate(shapes):
            pressed = [f for _, f in pick if f > 0]
            has_open = len(pressed) < len(pick)
            if pressed:
                lo, hi = min(pressed), max(pressed)
                reach = p.span_high if lo >= p.span_high_from else p.span
                feasible = range(max(1, hi - reach + 1), lo + 1)
            else:
                feasible = hands
            for h in feasible:
                total = (arrive[h][0] + local + p.hold_pref_weight * abs(h - pref)
                         + (p.open_penalty if has_open and h > p.open_penalty_above else 0.0))
                if total < cur.get(h, INF):
                    cur[h], bp[h] = total, (k, arrive[h][1])
        back.append(bp)
        prev = {h: cur.get(h, INF) for h in hands}
        prev_end = end

    h = min(hands, key=prev.__getitem__)
    for t in range(len(events) - 1, -1, -1):
        keep, shapes, _, _ = events[t]
        k, h_prev = back[t][h]
        for (i, pm), (s, f) in zip(keep, shapes[k][1]):
            out[i] = {"str": s, "fret": f, "gp": pm}
        h = h_prev
    return out
