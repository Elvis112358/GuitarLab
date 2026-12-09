"""Mjere faze 11 B prema GP-u (samo admin, interno; ispisuje samo brojke).

    python -m tools.mjeri_note --vrat [--md]   raspored na vratu: GP note (vremena iz GP-a) kroz stari i novi raspored
    python -m tools.mjeri_note --note [--md]   note Vokala i Lead gitare prema poravnatom GP-u (work/<pjesma>/gp_poravnat.json)
"""
import argparse
import json
import sys
from pathlib import Path

import mir_eval
import numpy as np

from engine.config import FretParams
from engine.fretboard import assign_positions, assign_positions_greedy, fold_bass, hand_position
from tools.gp_citaj import GpNote, read_gp

TRAINING = Path("C:/Code/GuitarLab/training/batch2")
WORK = Path("C:/Code/GuitarLab/work/batch2")
TRACKS_MAP = Path(__file__).resolve().parents[1] / "docs" / "trening-modela" / "gp-trake.json"


def _events(notes: list, window: float) -> list[list[int]]:
    order = sorted(range(len(notes)), key=lambda i: notes[i].s)
    ev: list[list[int]] = []
    for i in order:
        if ev and notes[i].s - notes[ev[-1][0]].s <= window:
            ev[-1].append(i)
        else:
            ev.append([i])
    return ev


def _hands(events, frets_of, start: int, p: FretParams) -> list[int | None]:
    """Položaj ruke po događaju, isti model kao raspored: ruka pokriva h … h + raspon − 1 i pomjera se najmanje
    koliko mora da hvat stane."""
    out, h = [], start
    for ev in events:
        fr = frets_of(ev)
        if fr is None:
            out.append(None)
            continue
        pressed = [f for f in fr if f > 0]
        if pressed:
            lo, hi = min(pressed), max(pressed)
            reach = p.span_high if lo >= p.span_high_from else p.span
            if lo < h:
                h = lo
            elif hi > h + reach - 1:
                h = hi - reach + 1 if hi - lo < reach else lo
        out.append(h)
    return out


def fret_metrics(gp_notes: list[GpNote], ours: list[dict | None], p: FretParams = FretParams()) -> dict:
    """Naš raspored (ours, istim redom kao gp_notes) prema GP-u: ista žica i prag, položaj ruke, skokovi, raspon."""
    n = len(gp_notes)
    same = sum(1 for g, o in zip(gp_notes, ours) if o and (o["str"], o["fret"]) == (g.str, g.fret))
    events = _events(gp_notes, p.chord_window)

    def our_frets(ev):
        fr = [ours[i]["fret"] for i in ev if ours[i]]
        return fr or None

    start = next((x for x in (min([f for f in (our_frets(ev) or []) if f > 0], default=0) for ev in events) if x), 1)
    gp_h = _hands(events, lambda ev: [gp_notes[i].fret for i in ev], start, p)
    our_h = _hands(events, our_frets, start, p)
    pairs = [(a, b) for a, b in zip(gp_h, our_h) if a is not None and b is not None]
    seq = [h for h in our_h if h is not None]
    jumps = [abs(a - b) for a, b in zip(seq, seq[1:])]
    over = 0
    for ev in events:
        pressed = [f for f in (our_frets(ev) or []) if f > 0]
        if pressed:
            lo, hi = min(pressed), max(pressed)
            over += hi - lo + 1 > (p.span_high if lo >= p.span_high_from else p.span)
    return {
        "n": n,
        "ista_pozicija": same / n if n else 0.0,
        "isti_polozaj": sum(1 for a, b in pairs if abs(a - b) <= 1) / len(pairs) if pairs else 0.0,
        "skok_prosjek": float(np.mean(jumps)) if jumps else 0.0,
        "skok_max": max(jumps) if jumps else 0,
        "preko_raspona": over,
        "bez_pozicije": sum(1 for o in ours if o is None),
    }


def _octave_to_ref(ref: list[dict], est: list[dict]) -> list[dict]:
    if not ref:
        return est
    starts = np.array([r["s"] for r in ref])
    out = []
    for e in est:
        r = ref[int(np.argmin(np.abs(starts - e["s"])))]
        k = round((r["p"] - e["p"]) / 12)
        out.append({**e, "p": e["p"] + 12 * k})
    return out


def note_metrics(ref: list[dict], est: list[dict], octave: bool = False) -> dict:
    """Preciznost, odziv i F1 nota (početak ±50 ms, ton ±50 centi, bez kraja); octave: oktava se ne broji."""
    out = {"p": 0.0, "r": 0.0, "f1": 0.0, "n_ref": len(ref), "n_est": len(est)}
    if not ref or not est:
        return out
    if octave:
        est = _octave_to_ref(ref, est)

    def arr(ns):
        iv = np.array([[n["s"], max(n["e"], n["s"] + 0.01)] for n in ns])
        return iv, mir_eval.util.midi_to_hz(np.array([n["p"] for n in ns], dtype=float))

    (ri, rp), (ei, ep) = arr(ref), arr(est)
    p, r, f, _ = mir_eval.transcription.precision_recall_f1_overlap(ri, rp, ei, ep, onset_tolerance=0.05,
                                                                    pitch_tolerance=50.0, offset_ratio=None)
    out.update(p=float(p), r=float(r), f1=float(f))
    return out


def _vrat(md: bool) -> None:
    p = FretParams()
    roles = json.loads(TRACKS_MAP.read_text(encoding="utf-8"))
    rows, total = [], {"staro": [], "novo": []}
    for song_dir in sorted(d for d in TRAINING.iterdir() if d.is_dir()):
        files = sorted(song_dir.glob("pjesma.gp*"))
        if not files:
            continue
        song = read_gp(files[0])
        for tr in song.tracks:
            role = roles.get(song_dir.name, {}).get(str(tr.idx))
            if tr.drums or not tr.notes or role not in ("lead", "gitara", "bas"):
                continue
            notes = [{"s": n.s, "e": n.e, "p": n.p} for n in tr.notes]
            if role == "bas":
                fold_bass(notes, p.bass_min_midi)
                old = assign_positions_greedy(notes, p.bass_pref, p)
                new = assign_positions(notes, p.bass_pref, p)
                gp_notes = [GpNote(n["s"], n["e"], n["p"], -1, -1) for n in notes]
            else:
                tp = FretParams(**{**p.__dict__, "tuning": tr.tuning, "max_fret": max(p.max_fret, 24)})
                old = assign_positions_greedy(notes, p.lead_pref, tp)
                new = assign_positions(notes, p.lead_pref, p, tuning=tr.tuning, max_fret=p.lead_max_fret,
                                       fold=False)
                gp_notes = tr.notes
            mo, mn = fret_metrics(gp_notes, old, p), fret_metrics(gp_notes, new, p)
            if role != "bas":
                total["staro"].append(mo)
                total["novo"].append(mn)
            rows.append((song_dir.name, tr.name, role, mo, mn))
    head = "| Pjesma | Traka | Uloga | Nota | Ista žica i prag (staro → novo) | Isti položaj ±1 | Skok prosjek | " \
           "Skok max | Preko raspona |"
    print(head + "\n|" + "---|" * 9)
    pct = lambda x: f"{100 * x:.0f} %"  # noqa: E731
    for song, name, role, mo, mn in rows:
        same = "–" if role == "bas" else f"{pct(mo['ista_pozicija'])} → {pct(mn['ista_pozicija'])}"
        pos = "–" if role == "bas" else f"{pct(mo['isti_polozaj'])} → {pct(mn['isti_polozaj'])}"
        print(f"| {song} | {name} | {role} | {mn['n']} | {same} | {pos} | {mo['skok_prosjek']:.1f} → "
              f"{mn['skok_prosjek']:.1f} | {mo['skok_max']} → {mn['skok_max']} | {mo['preko_raspona']} → "
              f"{mn['preko_raspona']} |")
    for key in ("ista_pozicija", "isti_polozaj"):
        w = lambda ms: sum(m[key] * m["n"] for m in ms) / max(1, sum(m["n"] for m in ms))  # noqa: E731
        print(f"\nGitare ukupno, {key}: {pct(w(total['staro']))} → {pct(w(total['novo']))}")


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.mjeri_note", description="Mjere faze 11 B prema GP-u")
    ap.add_argument("--vrat", action="store_true")
    ap.add_argument("--note", action="store_true")
    ap.add_argument("--md", action="store_true", help="tabela u Markdownu (isto kao ispis)")
    a = ap.parse_args(argv)
    if a.vrat:
        _vrat(a.md)
    if a.note:
        from tools.mjeri_note_note import run_note  # Task 9

        run_note()
    return 0


if __name__ == "__main__":
    sys.exit(main())
