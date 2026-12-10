"""Mjere faze 11 B prema GP-u (samo admin, interno; ispisuje samo brojke).

    python -m tools.mjeri_note --vrat [--md]   raspored na vratu: GP note (vremena iz GP-a) kroz stari i novi raspored
    python -m tools.mjeri_note --note [--md]   note Vokala i Lead gitare prema poravnatom GP-u (work/<pjesma>/gp_poravnat.json)
    python -m tools.mjeri_note --uloge [--md]  uloge gitara (Lead/Ritam) po izvoru prema GP trakama lead i ritam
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
            if tr.drums or not tr.notes or role not in ("lead", "ritam", "gitara", "bas"):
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


def in_ok_bars(notes: list[dict], bars: list[dict]) -> list[dict]:
    """Samo note koje počinju u taktu gdje se GP poklapa sa snimkom (gp_poravnat.json taktovi[].ok)."""
    ok = [(b["s"], b["e"]) for b in bars if b.get("ok")]
    return [n for n in notes if any(s <= n["s"] < e for s, e in ok)]


def threshold_sweep(ref: list[dict], est: list[dict], grid) -> list[tuple[float, float, float]]:
    """Za svaku granicu: (granica, preciznost nota koje ostaju sigurne, udio prigušenih)."""
    rows = []
    for thr in grid:
        sure = [n for n in est if n.get("c", 1.0) >= thr]
        share = 1 - len(sure) / len(est) if est else 0.0
        rows.append((float(thr), note_metrics(ref, sure)["p"], round(share, 6)))
    return rows


GRID = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]


def _gp_notes(gp: dict, roles: tuple[str, ...], current: dict | None = None) -> list[dict]:
    """GP note traka s ulogom iz roles; current (gp-trake.json za pjesmu) ima prednost pred ulogom iz poravnanja."""
    role = lambda t: (current or {}).get(str(t.get("idx")), t.get("uloga"))  # noqa: E731
    return [{"s": n["s"], "e": n["e"], "p": n["p"]} for t in gp["trake"] if role(t) in roles
            for n in t["notes"] if n.get("ok") is not False]


def _pyin_guitar(work_dir: Path) -> list[dict]:
    """Za poređenje: pyin (kao Vokal) na gitarskoj traci."""
    import librosa

    from engine.config import AnalysisConfig
    from engine.notes import pitch_track, segment_notes
    from tools.note_gitare import guitar_path

    cfg = AnalysisConfig()
    wav = guitar_path(work_dir)
    if wav is None:
        return []
    y, _ = librosa.load(str(wav), sr=cfg.sr)
    return segment_notes(pitch_track(y, cfg.sr, cfg.melody), cfg.sr, cfg.melody)


def _note(md: bool) -> None:
    from engine.config import AnalysisConfig

    cfg = AnalysisConfig()
    roles_map = json.loads(TRACKS_MAP.read_text(encoding="utf-8"))
    rows, sweeps = [], {"vokal": [], "lead": []}
    for song_dir in sorted(d for d in WORK.iterdir() if d.is_dir() and "Sinan" not in d.name):
        try:
            gp = json.loads((song_dir / "gp_poravnat.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        if not gp.get("uspjelo"):
            continue
        an_path = song_dir / "analysis.json"
        if not an_path.is_file():
            print(f"{song_dir.name}: nema analysis.json; pokreni: .venv-sep\Scripts\python -m tools.note_gitare "
                  f"\"{song_dir.name}\" --training {TRAINING} --work {WORK} pa python -m engine analyze-stems "
                  f"\"{song_dir / 'stems_model'}\"", file=sys.stderr)
            continue
        an = json.loads(an_path.read_text(encoding="utf-8"))
        bars = gp.get("taktovi", [])
        cases = [("Vokal", "vokal", ("vokal",), an.get("notes", []), cfg.melody.nesigurno),
                 ("Lead → GP lead", "lead", ("lead",), an.get("lead", []), cfg.guitar.nesigurno),
                 ("Gitara (Lead+Ritam) → GP sve gitare", None, ("lead", "ritam", "gitara"),
                  an.get("lead", []) + an.get("ritam", []), cfg.guitar.nesigurno),
                 ("pyin na gitari → GP sve gitare", None, ("lead", "ritam", "gitara"), None, 0.0)]
        for name, layer, roles, est, thr in cases:
            ref = _gp_notes(gp, roles, roles_map.get(song_dir.name))
            if not ref:
                continue
            if est is None:
                est = _pyin_guitar(song_dir)
            est = in_ok_bars(est, bars)
            if not est:
                continue
            m, mo = note_metrics(ref, est), note_metrics(ref, est, octave=True)
            sure = [n for n in est if n.get("c", 1.0) >= thr]
            unsure = [n for n in est if n.get("c", 1.0) < thr]
            rows.append((song_dir.name, name, m, mo, note_metrics(ref, sure)["f1"],
                         note_metrics(ref, unsure)["f1"] if unsure else None, len(unsure) / len(est)))
            if layer == "vokal" or name.startswith("Gitara (Lead+Ritam)"):
                sweeps["vokal" if layer == "vokal" else "lead"].append(
                    (len(est), threshold_sweep(ref, est, GRID)))
    pct = lambda x: "–" if x is None else f"{100 * x:.0f} %"  # noqa: E731
    print("| Pjesma | Mjera | GP nota | Naših | P | R | F1 | F1 bez oktave | F1 sigurne | F1 nesigurne | Prigušeno |")
    print("|" + "---|" * 11)
    for song, name, m, mo, fs, fu, sh in rows:
        print(f"| {song} | {name} | {m['n_ref']} | {m['n_est']} | {pct(m['p'])} | {pct(m['r'])} | {pct(m['f1'])} | "
              f"{pct(mo['f1'])} | {pct(fs)} | {pct(fu)} | {pct(sh)} |")
    for layer, items in sweeps.items():
        if not items:
            continue
        print(f"\nGranica prigušivanja, {layer} (prosjek po pjesmama, težina broj naših nota):")
        print("| Granica | Preciznost sigurnih | Prigušeno |\n|---|---|---|")
        total = sum(n for n, _ in items)
        for k, thr in enumerate(GRID):
            prec = sum(n * rows_[k][1] for n, rows_ in items) / total
            share = sum(n * rows_[k][2] for n, rows_ in items) / total
            print(f"| {thr:.1f} | {pct(prec)} | {pct(share)} |")


def role_accuracy(gp: dict[str, list[dict]], ours: list[dict], tol: float = 0.05) -> dict[str, tuple[int, int]]:
    """Za svaku GP ulogu: (koliko GP nota ima našu notu istog tona unutar ±tol s tačnom ulogom, koliko ih je upareno)."""
    by_pitch: dict[int, list[dict]] = {}
    for n in ours:
        by_pitch.setdefault(int(n["p"]), []).append(n)
    out = {}
    for role, notes in gp.items():
        ok = matched = 0
        for g in notes:
            cand = [n for n in by_pitch.get(int(g["p"]), []) if abs(n["s"] - g["s"]) <= tol]
            if not cand:
                continue
            best = min(cand, key=lambda n: abs(n["s"] - g["s"]))
            matched += 1
            ok += best["uloga"] == role
        out[role] = (ok, matched)
    return out


def _uloge(md: bool) -> None:
    roles_map = json.loads(TRACKS_MAP.read_text(encoding="utf-8"))
    pct = lambda a, b: "–" if not b else f"{100 * a / b:.0f} % ({b})"  # noqa: E731
    print("| Pjesma | Izvor | Lead tačno | Ritam tačno | Ukupno |\n|---|---|---|---|---|")
    total: dict[str, list[int]] = {}
    for song_dir in sorted(d for d in WORK.iterdir() if d.is_dir() and "Sinan" not in d.name):
        try:
            gp = json.loads((song_dir / "gp_poravnat.json").read_text(encoding="utf-8"))
            an = json.loads((song_dir / "analysis.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        roles = roles_map.get(song_dir.name, {})
        ref = {"lead": [], "ritam": []}
        for tr in gp.get("trake", []):
            role = roles.get(str(tr["idx"]))
            if role in ref:
                ref[role] += [n for n in tr["notes"] if n.get("ok") is not False]
        if not gp.get("uspjelo") or not ref["lead"] or not ref["ritam"] or not an.get("gitare"):
            continue
        bars = gp.get("taktovi", [])
        for izvor, src in an["gitare"]["izvori"].items():
            ours = [{**n, "uloga": sl["uloga"]} for sl in src["slojevi"] for n in sl["notes"]]
            acc = role_accuracy({k: in_ok_bars(v, bars) for k, v in ref.items()}, in_ok_bars(ours, bars))
            (lo, lm), (ro, rm) = acc["lead"], acc["ritam"]
            t = total.setdefault(izvor, [0, 0, 0, 0])
            for k, v in enumerate((lo, lm, ro, rm)):
                t[k] += v
            print(f"| {song_dir.name} | {izvor} | {pct(lo, lm)} | {pct(ro, rm)} | {pct(lo + ro, lm + rm)} |")
    for izvor, (lo, lm, ro, rm) in total.items():
        print(f"| **ukupno** | {izvor} | {pct(lo, lm)} | {pct(ro, rm)} | {pct(lo + ro, lm + rm)} |")


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.mjeri_note", description="Mjere faze 11 B prema GP-u")
    ap.add_argument("--vrat", action="store_true")
    ap.add_argument("--note", action="store_true")
    ap.add_argument("--uloge", action="store_true", help="podjela gitara na Lead i Ritam prema GP ulogama")
    ap.add_argument("--md", action="store_true", help="tabela u Markdownu (isto kao ispis)")
    a = ap.parse_args(argv)
    if a.vrat:
        _vrat(a.md)
    if a.note:
        _note(a.md)
    if a.uloge:
        _uloge(a.md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
