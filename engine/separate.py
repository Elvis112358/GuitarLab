"""Razdvajanje pjesme na trake.

Primarno: HT-Demucs 6s preko paketa demucs-onnx (vokal, bubnjevi, bas, gitara,
klavir, ostalo) — radi samo na numpy + onnxruntime, bez PyTorcha.
Rezerva: separate_dsp.py (obrada signala, bez modela) kad model nije dostupan.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

STEMS_6S = ["vocals", "drums", "bass", "guitar", "piano", "other"]


def separate(song: Path, out: Path, model: str = "htdemucs_6s") -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    try:
        from demucs_onnx import separate_stem  # noqa: F401  (provjera instalacije)
        cmd = ["demucs-onnx", "separate", str(song), str(out), "--model", model]
        subprocess.run(cmd, check=True)
        found = {p.stem: p for p in out.rglob("*.wav")}
        return {s: found[s] for s in STEMS_6S if s in found}
    except Exception as e:  # model ili paket nedostupan -> rezervni put
        print(f"[separate] Demucs nije dostupan ({e}); koristim DSP razdvajanje.", file=sys.stderr)
        here = Path(__file__).parent
        subprocess.run([sys.executable, str(here / "separate_dsp.py"), str(song), str(out)], check=True)
        mapping = {"vokal": "vocals", "bas": "bass", "bubnjevi": "drums", "ostalo": "other"}
        res = {}
        for bs, en in mapping.items():
            src = out / f"{bs}.wav"
            if src.exists():
                dst = out / f"{en}.wav"
                shutil.move(src, dst)
                res[en] = dst
        return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("song", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--model", default="htdemucs_6s")
    a = ap.parse_args()
    for k, v in separate(a.song, a.out, a.model).items():
        print(k, v)
