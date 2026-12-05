"""Ručna provjera: stare skripte i novi engine na istim trakama prave pjesme.

  .venv\Scripts\python tests/compare_legacy.py work/stems
Ispiše „Isto“ ili razlike po ključu.
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.config import AnalysisConfig  # noqa: E402
from engine.pipeline import analyze_stems  # noqa: E402
from tests.make_golden import run_legacy  # noqa: E402


def diff(old: dict, new: dict) -> list[str]:
    out = []
    for key in old:
        a, b = old[key], new.get(key)
        if key == "chords":
            if [c["c"] for c in a] != [c["c"] for c in b]:
                out.append(f"chords: oznake se razlikuju ({len(a)} / {len(b)} segmenata)")
            elif not np.allclose([[c["s"], c["e"]] for c in a], [[c["s"], c["e"]] for c in b], atol=1e-3):
                out.append("chords: vremena se razlikuju")
        elif key == "beats":
            if len(a) != len(b) or not np.allclose(a, b, atol=1e-3):
                out.append("beats: razlikuju se")
        elif a != b:
            out.append(f"{key}: razlikuje se")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    stems = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        shutil.copytree(stems, work / "stems")
        old = json.loads(run_legacy(work).read_text())
    new = analyze_stems(stems, AnalysisConfig())
    new.pop("engine")
    problems = diff(old, new)
    print("Isto" if not problems else "\n".join(problems))
