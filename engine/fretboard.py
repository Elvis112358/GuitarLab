"""Pozicije nota na vratu gitare: žica i prag s minimalnim pomjeranjem ruke."""
from engine.config import FretParams


def fold_bass(notes: list[dict], min_midi: int) -> None:
    for n in notes:
        while n["p"] < min_midi:
            n["p"] += 12


def assign_positions(notes: list[dict], pref: int, p: FretParams) -> list[dict | None]:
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
