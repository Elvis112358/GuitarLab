"""Spajanje izmijenjenog teksta s akordima (akordi.txt) s trakom na stranici za pregled.

Niz akorada na traci i niz iz teksta porede se najmanjim brojem izmjena (Levenshtein). Gdje su isti, vrijeme i
potvrda ostaju. Izbrisani akord prepusti vrijeme prethodnom (prvi sljedećem), dodani podijele
prethodni (na početku prvi), a zamijenjeni zadrže vrijeme. Novo i promijenjeno dobija „?“.
Dijelovi van teksta (X) na početku i kraju ostaju kakvi jesu.
"""
import numpy as np

from engine.align import transpose_label
from engine.chart import Chart


def _r(v: float) -> float:
    return round(float(v), 3)


def merge_chart(old: dict, chart: Chart) -> tuple[list[dict], dict]:
    t = old.get("transpose", 0)
    want = [(transpose_label(c.label, t % 12), c.section) for c in chart.chords]
    chords = old["chords"]
    a = 0
    while a < len(chords) and chords[a]["c"] == "X":
        a += 1
    b = len(chords)
    while b > a and chords[b - 1]["c"] == "X":
        b -= 1
    head, real, tail = chords[:a], chords[a:b], chords[b:]

    out: list[dict] = []
    carry = None        # početak izbrisanih akorada prije prvog zadržanog
    waiting: list = []  # akordi dodani prije prvog zadržanog
    summary = {"zadrzano": 0, "izbrisano": 0, "dodano": 0, "promijenjeno": 0}

    def emit(src: dict, label: str, sec: int, changed: bool):
        nonlocal carry, waiting
        c = {**src, "c": label, "sec": sec}
        if carry is not None:
            c["s"], carry = carry, None
        if changed:
            c["flag"], c["confirmed"] = True, False
        if waiting:  # dodani na početku dijele ovaj akord: oni prvu polovinu
            mid = _r((c["s"] + c["e"]) / 2)
            step = (mid - c["s"]) / len(waiting)
            for k, (lab, sc) in enumerate(waiting):
                out.append(_new(lab, sc, c["s"] + k * step, c["s"] + (k + 1) * step))
            c["s"], waiting = mid, []
        out.append(c)

    def insert(items):
        if not out:
            waiting.extend(items)
            return
        last = out[-1]
        mid = _r((last["s"] + last["e"]) / 2)
        end, step = last["e"], (last["e"] - mid) / len(items)
        last["e"] = mid
        for k, (lab, sc) in enumerate(items):
            out.append(_new(lab, sc, mid + k * step, mid + (k + 1) * step))
        out[-1]["e"] = end

    def delete(items):
        nonlocal carry
        for d in items:
            if out:
                out[-1]["e"] = d["e"]
            elif carry is None:
                carry = d["s"]

    ops = _edit_ops([c["c"] for c in real], [lab for lab, _ in want])
    for op, i1, i2, j1, j2 in ops:
        if op == "equal":
            for k in range(i2 - i1):
                emit(real[i1 + k], want[j1 + k][0], want[j1 + k][1], False)
            summary["zadrzano"] += i2 - i1
            continue
        n = min(i2 - i1, j2 - j1)
        for k in range(n):  # zamjena: isto mjesto, drugi akord
            emit(real[i1 + k], want[j1 + k][0], want[j1 + k][1], True)
        summary["promijenjeno"] += n
        if i2 - i1 > n:
            delete(real[i1 + n:i2])
            summary["izbrisano"] += i2 - i1 - n
        if j2 - j1 > n:
            insert(want[j1 + n:j2])
            summary["dodano"] += j2 - j1 - n

    for c in out:
        c["s"], c["e"] = _r(c["s"]), _r(c["e"])
    return head + out + tail, summary


def describe_changes(old: dict, chart: Chart) -> list[dict]:
    """Šta bi Primijeni promijenilo na traci, akord po akord, s redom u tekstu (akordi u tonalitetu teksta)."""
    t = old.get("transpose", 0) % 12
    text = [c.label for c in chart.chords]
    want = [transpose_label(lab, t) for lab in text]
    have = [c["c"] for c in old["chords"] if c["c"] != "X"]
    back = [transpose_label(lab, (12 - t) % 12) for lab in have]
    lines = [c.line for c in chart.chords]
    out: list[dict] = []
    for op, i1, i2, j1, j2 in _edit_ops(have, want):
        if op == "equal":
            continue
        n = min(i2 - i1, j2 - j1)
        for k in range(n):
            out.append({"op": "promijenjen", "c": text[j1 + k], "old": back[i1 + k], "line": lines[j1 + k]})
        for k in range(j1 + n, j2):
            out.append({"op": "dodan", "c": text[k], "old": None, "line": lines[k]})
        at = lines[j2 - 1] if j2 else (lines[0] if lines else 1)
        for k in range(i1 + n, i2):
            out.append({"op": "izbrisan", "c": None, "old": back[k], "line": at})
    return out


def _edit_ops(a: list[str], b: list[str]) -> list[tuple]:
    """Najmanje izmjena (Levenshtein) od a do b, kao difflib opcodes.

    difflib traži najduži zajednički blok, pa u pjesmi od iste petlje ponovljene 22 puta jednu
    promjenu zna pretvoriti u desetine pomjerenih akorada; ovdje se to ne može desiti."""
    n, m = len(a), len(b)
    D = np.zeros((n + 1, m + 1), dtype=np.int32)
    D[:, 0] = np.arange(n + 1)
    D[0, :] = np.arange(m + 1)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i, j] = min(D[i - 1, j - 1] + (a[i - 1] != b[j - 1]), D[i - 1, j] + 1, D[i, j - 1] + 1)
    steps = []
    i, j = n, m
    while i or j:
        if i and j and D[i, j] == D[i - 1, j - 1] + (a[i - 1] != b[j - 1]):
            steps.append(("equal" if a[i - 1] == b[j - 1] else "replace", i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i and D[i, j] == D[i - 1, j] + 1:
            steps.append(("delete", i - 1, j))
            i -= 1
        else:
            steps.append(("insert", i, j - 1))
            j -= 1
    ops: list[list] = []
    for op, i, j in reversed(steps):
        di, dj = (op != "insert"), (op != "delete")
        if ops and ops[-1][0] == op:
            ops[-1][2] += di
            ops[-1][4] += dj
        else:
            ops.append([op, i, i + di, j, j + dj])
    return [tuple(o) for o in ops]


def _new(label: str, sec: int, s: float, e: float) -> dict:
    return {"c": label, "s": _r(s), "e": _r(e), "flag": True, "confirmed": False, "sec": sec}
