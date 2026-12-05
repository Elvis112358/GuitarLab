"""python -m engine analyze <pjesma.mp3> --work <folder> | analyze-stems <stems>  [--config cfg.json]"""
import argparse
import sys
from pathlib import Path

from engine.config import load_config
from engine.pipeline import analyze_song, analyze_stems, write_analysis


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m engine", description="GuitarLab analiza pjesme")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="razdvoji trake i analiziraj pjesmu")
    a.add_argument("song", type=Path)
    a.add_argument("--work", type=Path, required=True)
    s = sub.add_parser("analyze-stems", help="analiziraj već razdvojene trake (piše <stems>/../analysis.json)")
    s.add_argument("stems", type=Path)
    for p in (a, s):
        p.add_argument("--config", type=Path)
    args = ap.parse_args(argv)
    try:
        cfg = load_config(args.config)
        if args.cmd == "analyze":
            out = analyze_song(args.song, args.work, cfg)
        else:
            out = write_analysis(analyze_stems(args.stems, cfg), args.stems.resolve().parent / "analysis.json")
    except (ValueError, FileNotFoundError) as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
