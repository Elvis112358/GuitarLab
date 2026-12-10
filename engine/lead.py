"""Note gitare za sloj Lead gitara (faza 11 B).

basic-pitch radi u posebnom procesu (tools/note_gitare.py, `.venv-sep`) i piše work/<pjesma>/note_gitare.json; engine ovdje
samo čita taj fajl i čisti note: spaja rascjepkane, odbacuje slabe i one van opsega gitare, ostavlja najviše šest
istovremenih i svakoj daje sigurnost c (0–1) po kojoj player prigušuje nesigurne note.
"""
import json
import logging
from collections import defaultdict
from pathlib import Path

import numpy as np

from engine.config import GuitarNoteParams
from engine.notes import PitchTrack

log = logging.getLogger(__name__)


def read_guitar_notes(path: Path) -> dict[str, list[dict]] | None:
    """Note iz note_gitare.json po trakama ({"guitar": [{s, e, p, a}], "guitar_a": ...}); stari format (jedna traka,
    ključ "notes") je traka "guitar". None kad fajla nema (alat nije pokrenut ili nema gitare)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except ValueError:
        log.warning("note_gitare.json se ne može pročitati, note gitare se preskaču: %s", path)
        return None
    try:
        trake = data.get("trake") if isinstance(data.get("trake"), dict) else {"guitar": data.get("notes", [])}
        return {str(name): [{"s": float(s), "e": float(e), "p": int(p), "a": float(a)} for s, e, p, a in notes]
                for name, notes in trake.items()}
    except (AttributeError, TypeError, ValueError):
        log.warning("note_gitare.json ima neispravne note, note gitare se preskaču: %s", path)
        return None


def _merge(notes: list[dict], gap: float) -> list[dict]:
    out: list[dict] = []
    for n in sorted(notes, key=lambda x: (x["p"], x["s"])):
        last = out[-1] if out else None
        # razmak 0 je novi udarac istog tona (basic-pitch prekine notu na novom onsetu), pa se ne spaja
        if last and last["p"] == n["p"] and 0 < n["s"] - last["e"] < gap:
            last["e"] = max(last["e"], n["e"])
            last["a"] = max(last["a"], n["a"])
        else:
            out.append(dict(n))
    return out


def _max_overlap(intervals: list[tuple[float, float]]) -> int:
    points = sorted([(s, 1) for s, _ in intervals] + [(e, -1) for _, e in intervals])
    best = cur = 0
    for _, d in points:  # na istom trenutku kraj (-1) ide prije početka (1)
        cur += d
        best = max(best, cur)
    return best


def _limit_poly(notes: list[dict], max_poly: int) -> list[dict]:
    """Najjače note prve: nota ulazi ako ni u jednom trenutku ne bi bila (max_poly + 1). istovremena."""
    buckets: dict[int, list[dict]] = defaultdict(list)  # po sekundama, da se ne poredi svaka sa svakom
    kept = []
    for n in sorted(notes, key=lambda x: -x["a"]):
        seen, inside = set(), []
        for b in range(int(n["s"]), int(n["e"]) + 1):
            for m in buckets[b]:
                if id(m) not in seen and m["s"] < n["e"] and m["e"] > n["s"]:
                    seen.add(id(m))
                    inside.append((max(m["s"], n["s"]), min(m["e"], n["e"])))
        if len(inside) >= max_poly and _max_overlap(inside) >= max_poly:
            continue
        kept.append(n)
        for b in range(int(n["s"]), int(n["e"]) + 1):
            buckets[b].append(n)
    return kept


def clean_notes(raw: list[dict], p: GuitarNoteParams) -> list[dict]:
    """[{s, e, p, a}] iz basic-pitcha → [{s, e, p, c}] sortirano po početku."""
    notes = [n for n in raw if p.fmin_midi <= n["p"] <= p.fmax_midi]
    notes = [n for n in _merge(notes, p.merge_gap) if n["a"] >= p.min_amp]
    notes = _limit_poly(notes, p.max_poly)
    ref = float(np.percentile([n["a"] for n in notes], p.ref_percentile)) if notes else 0.0
    out = [{"s": round(n["s"], 3), "e": round(n["e"], 3), "p": int(n["p"]),
            "c": round(min(1.0, n["a"] / ref), 3) if ref > 0 else 1.0} for n in notes]
    return sorted(out, key=lambda n: (n["s"], n["p"]))


def note_confidence(notes: list[dict], tr: PitchTrack) -> None:
    """Sigurnost note melodije (pyin): medijan vjerovatnoće glasa na okvirima note; nota bez okvira dobija 0."""
    for n in notes:
        mask = (tr.times >= n["s"]) & (tr.times < n["e"])
        probs = tr.prob[mask]
        probs = probs[~np.isnan(probs)]
        n["c"] = round(float(np.median(probs)), 3) if probs.size else 0.0
