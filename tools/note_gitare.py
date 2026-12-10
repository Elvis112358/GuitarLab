"""Note gitare iz gitarske trake (basic-pitch, ONNX, bez TensorFlowa) → work/<pjesma>/note_gitare.json.

Radi u `.venv-sep`, gdje je basic-pitch instaliran (docs/trening-modela/note-i-vrat.md); engine čita samo JSON
(engine/lead.py). Bez gitarske trake alat ne radi ništa (izlaz 0), a bez basic-pitcha javlja izlaz 3, pa program za
računar preskoči korak i analiza ide dalje.

    python -m tools.note_gitare "Gibonni - Libar" --training training/batch2 --work work/batch2 [--config c.json] [--progress]

--progress ispisuje JSON redove {"korak": "gitara", "gotovo": 0..1} za program za računar (desktop/jobs.py).
Izlaz: {"trake": {"guitar": [[s, e, p, a], ...], "guitar_a": ..., "guitar_b": ...}}; stereo trake samo kad postoje.
"""
import argparse
import dataclasses
import json
import sys
from importlib import metadata
from pathlib import Path

from engine.config import GuitarNoteParams, load_config

NO_BASIC_PITCH = 3
STEREO = ("guitar_a", "guitar_b")  # lijeva i desna gitara


def guitar_path(work_dir: Path) -> Path | None:
    """Gitarska traka: modelska (becruily ili Demucs, tools/razdvoji.py) ako postoji, inače stara."""
    for sub in ("stems_model", "stems"):
        f = Path(work_dir) / sub / "guitar.wav"
        if f.is_file():
            return f
    return None


def transcribe(wav: Path, p: GuitarNoteParams) -> list[dict]:
    """basic-pitch na traci: [{s, e, p, a}] (a je amplituda 0–1). Uvozi basic-pitch tek ovdje (ImportError ako ga nema)."""
    import librosa
    from basic_pitch import ICASSP_2022_MODEL_PATH
    from basic_pitch.inference import predict

    _, _, events = predict(str(wav), ICASSP_2022_MODEL_PATH, onset_threshold=p.onset_threshold,
                           frame_threshold=p.frame_threshold, minimum_note_length=p.min_note_ms,
                           minimum_frequency=float(librosa.midi_to_hz(p.fmin_midi)),
                           maximum_frequency=float(librosa.midi_to_hz(p.fmax_midi + 1)))
    return [{"s": float(s), "e": float(e), "p": int(m), "a": float(a)} for s, e, m, a, *_ in events]


def _version() -> str:
    try:
        return metadata.version("basic-pitch")
    except metadata.PackageNotFoundError:
        return "?"


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.note_gitare", description="Note gitare iz gitarske trake")
    ap.add_argument("song")
    ap.add_argument("--training", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--config", type=Path)
    ap.add_argument("--progress", action="store_true", help="JSON redovi {korak, gotovo} za program")
    a = ap.parse_args(argv)

    def progress(gotovo: float) -> None:
        if a.progress:
            print(json.dumps({"korak": "gitara", "gotovo": gotovo}), flush=True)

    work_dir = a.work / a.song
    out = work_dir / "note_gitare.json"
    out.unlink(missing_ok=True)  # stare note su od stare trake: bolje bez nota nego s tuđim
    wav = guitar_path(work_dir)
    if wav is None:
        print("Nema gitarske trake, note gitare se preskaču.")
        return 0
    try:
        p = load_config(a.config).guitar
    except ValueError as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    progress(0.0)
    # cijela gitara, pa stereo gitare kad postoje (tools/gitare_stereo.py)
    wavs = [wav] + [f for n in STEREO if (f := wav.parent / f"{n}.wav").is_file()]
    trake = {}
    for k, f in enumerate(wavs):
        try:
            raw = transcribe(f, p)
        except ImportError:
            print("basic-pitch nije instaliran (treba u .venv-sep), note gitare se preskaču.", file=sys.stderr)
            return NO_BASIC_PITCH
        raw.sort(key=lambda n: (n["s"], n["p"]))
        trake[f.stem] = [[round(n["s"], 3), round(n["e"], 3), n["p"], round(n["a"], 3)] for n in raw]
        progress(round((k + 1) / len(wavs), 3))
    data = {"alat": "basic-pitch", "verzija": _version(), "model": "onnx",
            "mapa": wav.parent.relative_to(work_dir).as_posix(), "params": dataclasses.asdict(p), "trake": trake}
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(out)  # prekinut upis ne ostavlja pola fajla
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
