"""Poređenje verzija modela za akorde na pjesmama s referencom (prepoznavanje bez teksta).

  python -m tools.uporedi_verzije v1 v2 [--nepregledane] [--greske] [--gt ground_truth] [--work work]

Za svaku pjesmu iz ground_truth/ koristi već razdvojene trake work/<pjesma>/stems/ i pokreće
`recognize_chords` sa parametrima svake verzije (engine/verzije/vN.json). Ne piše ništa.
`--nepregledane` uzima i nacrte koji još nisu potvrđeni (brojevi su tada privremeni, označeni s *).
"""
import argparse
import sys
from pathlib import Path

import mir_eval
import numpy as np

from engine.beats import track_beats
from engine.chords import compute_chroma, recognize_chords
from engine.evaluate import AVERAGE, _intervals, evaluate_chords, is_reviewed
from engine.jsonio import read_json
from engine.stems import load_stems
from engine.verzije import version_config


def song_refs(gt_dir: Path, include_unreviewed: bool = False) -> list[tuple[str, dict]]:
    out = []
    for p in sorted(Path(gt_dir).glob("*.json")):
        gt = read_json(p)
        if is_reviewed(gt) or include_unreviewed:
            out.append((p.stem, gt))
    return out


def compare_versions(songs: list[tuple[str, dict]], work: Path, versions: list[str]) -> tuple[dict, dict]:
    """Rezultati {verzija: {pjesma: {root, majmin, sevenths}, PROSJEK: ...}} i {verzija: {pjesma: (ref, procjena)}}."""
    cfgs = {v: version_config(v) for v in versions}
    res: dict = {v: {} for v in versions}
    ests: dict = {v: {} for v in versions}
    for song, gt in songs:
        stem_dir = Path(work) / song / "stems"
        if not stem_dir.exists():
            raise FileNotFoundError(f"Nema razdvojenih traka za '{song}': {stem_dir}")
        stems, beats, chroma = {}, {}, {}
        for v, cfg in cfgs.items():
            if cfg.sr not in stems:
                stems[cfg.sr] = load_stems(stem_dir, cfg.sr)
            st = stems[cfg.sr]
            bk = (cfg.sr, cfg.hop, repr(cfg.beats))
            if bk not in beats:
                beats[bk] = track_beats(st.mix, cfg.sr, cfg.hop, cfg.beats)
            c = cfg.chords
            ck = (cfg.sr, cfg.hop, c.bass_mix, c.bins_per_octave, c.bass_fmin, c.bass_octaves, c.tuning_from_mix)
            if ck not in chroma:
                chroma[ck] = compute_chroma(st, cfg.hop, c)
            est = recognize_chords(*chroma[ck], beats[bk], st.duration, c)
            key = song if is_reviewed(gt) else song + " *"
            res[v][key] = evaluate_chords(gt["chords"], est)
            ests[v][key] = (gt["chords"], est)
    for v in versions:
        if res[v]:
            res[v][AVERAGE] = {k: float(np.mean([r[k] for r in res[v].values()])) for k in ("root", "majmin", "sevenths")}
    return res, ests


def format_versions(res: dict) -> str:
    versions = list(res)
    songs = list(res[versions[0]])
    header = ["Pjesma"] + [f"{v} dur/mol (korijen)" for v in versions]
    if len(versions) > 1:
        header.append(f"{versions[-1]} − {versions[0]}")
    rows = []
    for s in songs:
        row = [s] + [f"{100 * res[v][s]['majmin']:.1f} ({100 * res[v][s]['root']:.1f})" for v in versions]
        if len(versions) > 1:
            row.append(f"{100 * (res[versions[-1]][s]['majmin'] - res[versions[0]][s]['majmin']):+.1f}")
        rows.append(row)
    widths = [max(len(r[i]) for r in [header] + rows) for i in range(len(header))]
    line = lambda r: " | ".join(c.ljust(w) for c, w in zip(r, widths))
    return "\n".join([line(header), "-+-".join("-" * w for w in widths)] + [line(r) for r in rows])


def error_pairs(ref: list[dict], est: list[dict], top: int = 8) -> list[tuple[str, float]]:
    """Najčešće zamjene ref → model po udjelu trajanja (bez X dijelova), za dur/mol."""
    ri, rl = _intervals(ref)
    ei, el = _intervals(est)
    ei, el = mir_eval.util.adjust_intervals(ei, el, ri.min(), ri.max(), "N", "N")
    iv, a, b = mir_eval.util.merge_labeled_intervals(ri, rl, ei, el)
    dur = mir_eval.util.intervals_to_durations(iv)
    total = sum(d for d, x in zip(dur, a) if x != "X") or 1.0
    pairs: dict[str, float] = {}
    for d, x, y in zip(dur, a, b):
        if x != "X" and mir_eval.chord.majmin([x], [y])[0] == 0:
            pairs[f"{x} → {y}"] = pairs.get(f"{x} → {y}", 0.0) + d / total
    return sorted(pairs.items(), key=lambda t: -t[1])[:top]


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.uporedi_verzije")
    ap.add_argument("versions", nargs="+")
    ap.add_argument("--gt", type=Path, default=Path("ground_truth"))
    ap.add_argument("--work", type=Path, default=Path("work"))
    ap.add_argument("--nepregledane", action="store_true", help="i nepotvrđeni nacrti (privremeni brojevi, *)")
    ap.add_argument("--greske", action="store_true", help="najčešće zamjene akorada za svaku verziju")
    a = ap.parse_args(argv)
    try:
        songs = song_refs(a.gt, a.nepregledane)
        if not songs:
            print(f"Greška: nema pjesama s referencom u {a.gt}", file=sys.stderr)
            return 1
        res, ests = compare_versions(songs, a.work, a.versions)
    except (ValueError, FileNotFoundError) as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    print(format_versions(res))
    if a.greske:
        for v in a.versions:
            for song, (ref, est) in ests[v].items():
                pairs = ", ".join(f"{p} {100 * x:.1f}%" for p, x in error_pairs(ref, est))
                print(f"\n{v} · {song}: {pairs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
