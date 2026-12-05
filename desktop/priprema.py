"""Kandidat za pregled (poravnanje akordi.txt sa snimkom) u fajl, kao posao u pozadini.

  python -m desktop.priprema "<pjesma>" --training <folder> --work <folder> --gt <folder> [--config cfg.json]

Piše work/<pjesma>/pregled_kandidat.json; ground_truth se ne dira dok Elvis ne spremi nacrt.
"""
import argparse
import json
import sys
from pathlib import Path

from engine.config import load_config
from tools.groundtruth import Paths, build_candidate

KANDIDAT = "pregled_kandidat.json"  # ne kandidat.json: to je GP nacrt u batch2


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m desktop.priprema", description="Kandidat za pregled akorada")
    ap.add_argument("song")
    ap.add_argument("--training", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--gt", type=Path, required=True)
    ap.add_argument("--config", type=Path)
    a = ap.parse_args(argv)
    try:
        data = build_candidate(a.song, Paths(a.training, a.work, a.gt), load_config(a.config))
    except (ValueError, FileNotFoundError) as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    out = a.work / a.song / KANDIDAT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
