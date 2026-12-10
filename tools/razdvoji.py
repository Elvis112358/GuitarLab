"""Trake za gitariste: gitara iz modela za gitaru (becruily MelBand-RoFormer), ostalo iz Demucsa.

  .venv-sep\\Scripts\\python -m tools.razdvoji "<pjesma>" ["<pjesma>" ...] [--training training/batch2] [--work work/batch2]
      [--models <folder s modelima>]   (bez becruily fajlova u tom folderu gitaru daje Demucs: korisnička verzija)

1. htdemucs_6s razdvoji cijelu pjesmu. Iz njegove gitarske trake se vidi koliko gitare ima (udio energije).
2. Ako je gitara glavni instrument (udio ≥ GUITAR_MAIN, Elvis 2026-12-05), becruily iz cijele pjesme izdvoji
   gitaru, a Demucs razdvoji samo ostatak (vokal, bubnjevi, bas, klavir, ostalo). Ono malo „gitare“ što Demucs
   tu još nađe ide u „ostalo“, pa trake zajedno daju cijelu pjesmu. Inače ostaju trake iz koraka 1.
3. work/<pjesma>/stems_model/: trake za engine, bez_gitare.wav (backing track), bez_vokala.wav (karaoke)
   i info.json (udio gitare, koji model je dao gitaru).

Folder koraka koji je u toku nosi oznaku .nedovrseno (MARKER); prekinut korak se zato ponovi, ne uzima se kao gotov.
--progress ispisuje JSON redove {"korak": ..., "gotovo": 0..1} za program za računar (desktop/jobs.py).

Radi u .venv-sep (audio-separator + PyTorch). becruily nema licencu: samo za Elvisa i trening, ne za korisnike.
"""
import argparse
import json
import re
import shutil
import sys
import time
from pathlib import Path

import numpy as np

MODELS = Path(".venv-sep/models")
GUITAR_CKPT, GUITAR_YAML = "becruily_guitar.ckpt", "config_guitar_becruily.yaml"
DEMUCS = "htdemucs_6s.yaml"
OUT_DIR = "stems_model"
MARKER = ".nedovrseno"  # folder koraka u toku; nestaje tek kad korak završi
GUITAR_MAIN = 0.10  # udio energije Demucs gitare; Bajaga 1,9 %, Smak 37,5 %. Doraditi na više pjesama.
_LABEL = re.compile(r"_\(([^)]+)\)")


def stem_name(path: Path) -> str | None:
    """Naziv trake iz imena fajla audio-separatora, npr. audio_(Guitar)_becruily_guitar.wav → guitar."""
    labels = _LABEL.findall(Path(path).stem)  # razdvajanje ostatka: audio_(Other)_becruily_guitar_(Bass)_… → zadnja
    return labels[-1].lower() if labels else None


def assemble(guitar: np.ndarray, rest: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Gitara iz modela za gitaru; Demucsova „gitara“ (ostatak) se pripaja traci other. Sve na najkraću dužinu."""
    n = min([len(guitar)] + [len(a) for a in rest.values()])
    out = {"guitar": guitar[:n]}
    for name, a in rest.items():
        if name != "guitar":
            out[name] = a[:n].copy()
    if "guitar" in rest:
        out["other"] = out["other"] + rest["guitar"][:n]
    return out


def guitar_share(stems: dict[str, np.ndarray]) -> float:
    """Udio energije gitarske trake u zbiru energija svih traka."""
    energy = {k: float(np.sum(np.square(a, dtype=np.float64))) for k, a in stems.items()}
    total = sum(energy.values())
    return energy.get("guitar", 0.0) / total if total > 0 else 0.0


def _sum_without(stems: dict[str, np.ndarray], skip: str) -> np.ndarray:
    acc = sum(a for k, a in stems.items() if k != skip)
    peak = float(np.abs(acc).max()) if np.size(acc) else 0.0
    return acc * (0.99 / peak) if peak > 0.99 else acc


def mixes(stems: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Backing track (bez gitare) i karaoke (bez vokala), bez kliping-a."""
    return {"bez_gitare": _sum_without(stems, "guitar"), "bez_vokala": _sum_without(stems, "vocals")}


def _audio(folder: Path) -> Path:
    for name in ("audio.mp3", "audio.wav"):
        if (folder / name).exists():
            return folder / name
    found = sorted(folder.glob("*.mp3")) + sorted(folder.glob("*.wav"))
    if not found:
        raise FileNotFoundError(f"Nema audio fajla (mp3 ili wav) u {folder}")
    return found[0]


def has_guitar_model() -> bool:
    """becruily je samo kod Elvisa (nema licencu za korisnike); bez njega gitaru daje Demucs."""
    return (MODELS / GUITAR_CKPT).is_file() and (MODELS / GUITAR_YAML).is_file()


def _separator(out: Path, local: tuple[str, str] | None = None):
    import types

    from audio_separator.separator import Separator

    sep = Separator(model_file_dir=str(MODELS), output_dir=str(out), output_format="WAV", log_level=30)
    if local:  # model koji audio-separator nema na spisku: ckpt + yaml iz MODELS
        ckpt, yaml_name = local

        def local_files(self, model_filename):
            self.model_friendly_name = model_filename
            self.model_is_uvr_vip = False
            return model_filename, "MDXC", model_filename, str(MODELS / model_filename), yaml_name

        sep.download_model_files = types.MethodType(local_files, sep)
        _patch_mask_estimator(MODELS / yaml_name)
        sep.load_model(ckpt)
    else:
        sep.load_model(DEMUCS)
    return sep


def mask_factor(yaml_text: str) -> int:
    """mlp_expansion_factor iz konfiguracije RoFormera; yaml ima !!python/tuple, pa sigurno čitanje uz tuple."""
    import yaml

    class _Loader(yaml.SafeLoader):
        pass

    _Loader.add_constructor("tag:yaml.org,2002:python/tuple", lambda ld, node: tuple(ld.construct_sequence(node)))
    cfg = yaml.load(yaml_text, Loader=_Loader) or {}
    return int(cfg.get("model", {}).get("mlp_expansion_factor", 4))


def _patch_mask_estimator(yaml_path: Path) -> None:
    """audio-separator 0.49.1 ne prosljeđuje mlp_expansion_factor u MaskEstimator, pa becruily (faktor 1) ne učita
    težine. Faktor se čita iz yaml-a."""
    from audio_separator.separator.uvr_lib_v5.roformer import mel_band_roformer as mbr

    factor = mask_factor(yaml_path.read_text(encoding="utf-8"))
    orig = getattr(mbr, "_GL_ORIG_MASK", mbr.MaskEstimator)
    mbr._GL_ORIG_MASK = orig
    mbr.MaskEstimator = lambda *a, **k: orig(*a, **{"mlp_expansion_factor": factor, **k})


def _run(out: Path, src: Path, local=None) -> dict[str, Path]:
    if (out / MARKER).exists():
        shutil.rmtree(out)  # prekinut korak: ispočetka
    have = {stem_name(p): p for p in out.glob("*.wav") if stem_name(p)}
    if have:
        return have  # već urađeno; obriši folder za ponovno razdvajanje
    out.mkdir(parents=True, exist_ok=True)
    (out / MARKER).write_text("", encoding="utf-8")
    _separator(out, local).separate(str(src))
    (out / MARKER).unlink()
    return {stem_name(p): p for p in out.glob("*.wav") if stem_name(p)}


def _read(files: dict[str, Path]) -> tuple[dict[str, np.ndarray], int]:
    import soundfile as sf

    out, sr = {}, 0
    for k, p in files.items():
        out[k], sr = sf.read(str(p), dtype="float32")
    return out, sr


def _step(progress, name: str, fn):
    progress(name, 0.0)
    out = fn()
    progress(name, 1.0)
    return out


def separate_song(song: str, training: Path, work: Path, progress=None) -> tuple[Path, dict]:
    import soundfile as sf

    progress = progress or (lambda korak, gotovo: None)
    audio = _audio(training / song)
    sep_dir = work / song / "sep"
    full, sr = _step(progress, "demucs6s", lambda: _read(_run(sep_dir / "demucs6s", audio)))
    share = guitar_share(full)
    info = {"guitar_share": round(share, 4), "threshold": GUITAR_MAIN}
    if share >= GUITAR_MAIN and has_guitar_model():
        g = _step(progress, "becruily_guitar", lambda: _run(sep_dir / "becruily_guitar", audio, (GUITAR_CKPT, GUITAR_YAML)))
        rest, _ = _step(progress, "becruily_demucs6s", lambda: _read(_run(sep_dir / "becruily_demucs6s", g["other"])))
        guitar, sr = sf.read(str(g["guitar"]), dtype="float32")
        stems = assemble(guitar, rest)
        info["guitar_model"] = "becruily"
    else:
        n = min(len(a) for a in full.values())
        stems = {k: a[:n] for k, a in full.items()}
        info["guitar_model"] = "htdemucs_6s"
        if share >= GUITAR_MAIN:
            info["becruily"] = "nema modela"
    out = work / song / OUT_DIR

    def save():
        out.mkdir(parents=True, exist_ok=True)
        (out / MARKER).write_text("", encoding="utf-8")
        (out / "info.json").unlink(missing_ok=True)
        # stereo gitare i note gitare pripadaju staroj gitarskoj traci: brišu se, novi posao analize ih pravi ponovo
        for stale in (out / "guitar_a.wav", out / "guitar_b.wav", out.parent / "note_gitare.json"):
            stale.unlink(missing_ok=True)
        for name, a in {**stems, **mixes(stems)}.items():
            sf.write(str(out / f"{name}.wav"), a, sr)
        (out / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / MARKER).unlink()

    _step(progress, "spremanje", save)
    return out, info


def main(argv=None) -> int:
    global MODELS
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.razdvoji", description="Trake za gitariste")
    ap.add_argument("songs", nargs="+")
    ap.add_argument("--training", type=Path, default=Path("training"))
    ap.add_argument("--work", type=Path, default=Path("work"))
    ap.add_argument("--models", type=Path, help=f"folder s modelima (zadano {MODELS})")
    ap.add_argument("--progress", action="store_true", help="JSON redovi napretka na stdout")
    a = ap.parse_args(argv)
    if a.models:
        MODELS = a.models
    report = (lambda korak, gotovo: print(json.dumps({"korak": korak, "gotovo": gotovo}), flush=True))         if a.progress else None
    failed = 0
    for song in a.songs:
        t0 = time.time()
        try:
            out, info = separate_song(song, a.training, a.work, report)
            print(f"{song} | gitara {100 * info['guitar_share']:.1f} % → {info['guitar_model']} | "
                  f"{time.time() - t0:.0f} s | {out}", flush=True)
        except Exception as e:  # jedna pjesma ne smije zaustaviti ostale
            failed += 1
            print(f"{song} | GREŠKA: {e}", file=sys.stderr, flush=True)  # program prikazuje zadnji red stderr-a
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
