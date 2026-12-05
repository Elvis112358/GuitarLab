"""Pokreće stare skripte (tests/legacy) na sintetičkoj pjesmi i sprema njihov izlaz kao zlatni JSON.

Pokreni samo jednom, prije prepravke enginea: python tests/make_golden.py
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.synth import make_stems  # noqa: E402


def run_legacy(work: Path) -> Path:
    legacy = ROOT / "tests" / "legacy"
    subprocess.run([sys.executable, str(legacy / "analyze_legacy.py"), str(work / "stems")], check=True, capture_output=True)
    subprocess.run([sys.executable, str(legacy / "fretboard_legacy.py"), str(work)], check=True, capture_output=True)
    return work / "analysis_g.json"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        make_stems(work / "stems")
        out = ROOT / "tests" / "fixtures" / "golden_synth.json"
        shutil.copy(run_legacy(work), out)
        print(out)
