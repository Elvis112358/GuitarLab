"""Tačnost analize prema provjerenim akordima.

  python eval.py --gt ground_truth --pred work [--save rezultat.json]
  python eval.py compare prije.json poslije.json

Za svaku pjesmu ground_truth/<pjesma>.json čita work/<pjesma>/analysis.json.
"""
import argparse
import json
import sys
from pathlib import Path

from engine.evaluate import compare, evaluate_dir, format_table, unreviewed_songs


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "compare":
        cp = argparse.ArgumentParser(prog="eval.py compare")
        cp.add_argument("before", type=Path)
        cp.add_argument("after", type=Path)
        a = cp.parse_args(argv[1:])
        load = lambda p: json.loads(p.read_text(encoding="utf-8"))
        print(compare(load(a.before), load(a.after)))
        return 0
    ap = argparse.ArgumentParser(prog="eval.py")
    ap.add_argument("--gt", type=Path, default=Path("ground_truth"))
    ap.add_argument("--pred", type=Path, default=Path("work"))
    ap.add_argument("--save", type=Path)
    a = ap.parse_args(argv)
    try:
        results = evaluate_dir(a.gt, a.pred)
    except (ValueError, FileNotFoundError) as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    if not results:
        print(f"Greška: nema pregledanih pjesama u {a.gt}", file=sys.stderr)
        return 1
    print(format_table(results))
    skipped = unreviewed_songs(a.gt)
    if skipped:
        print()
        print(f"Nepregledano (ne računa se): {', '.join(skipped)}")
    if a.save:
        a.save.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
