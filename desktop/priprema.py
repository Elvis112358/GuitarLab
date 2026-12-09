"""Kandidat za pregled (poravnanje akordi.txt sa snimkom) u fajl, kao posao u pozadini.

  python -m desktop.priprema "<pjesma>" --training <folder> --work <folder> --gt <folder> [--config cfg.json]
  python -m desktop.priprema "<pjesma>" ... --trake   (samo DSP trake, ako nema nijedne vokalne trake)

Piše work/<pjesma>/pregled_kandidat.json; ground_truth se ne dira dok Elvis ne spremi nacrt.
Kad akordi.txt ima samo tekst, akorde prvo predloži model iznad riječi (tools/groundtruth.py build_candidate_any);
vremena riječi prije toga daje posao `rijeci` (tools/poravnaj_tekst.py u .venv-tekst).
"""
import argparse
import json
import sys
from pathlib import Path

from engine.config import load_config
from engine.pipeline import analyze_song
from tools.groundtruth import Paths, build_candidate_any, song_paths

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
    ap.add_argument("--trake", action="store_true", help="samo trake (DSP) za poravnanje teksta")
    a = ap.parse_args(argv)
    p = Paths(a.training, a.work, a.gt)
    try:
        if a.trake:
            audio, _, _ = song_paths(a.song, p)
            analyze_song(audio, a.work / a.song, load_config(a.config))
            return 0
        data = build_candidate_any(a.song, p, load_config(a.config))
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
