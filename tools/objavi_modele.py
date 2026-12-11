"""Folder za objavu modela korisnicima: kopije fajlova + manifest.json (sha256, veličine, URL-ovi).

  python -m tools.objavi_modele --base-url https://<hosting>/modeli/<verzija> --model <verzija> [--out out/objava-modela]
                                [--models-dir .venv-sep/models] [--engine engine/verzije/vN.json] [--min-program 0.1.0]

Sadržaj foldera Elvis postavi na GitHub Releases (izdanje modeli-<verzija>; manifest.json u izdanje kanal) tako da je svaki fajl na <base-url>/<naziv>,
a manifest.json na adresi koju program čita (korisnik.json → manifest_url). Alat ništa ne šalje na mrežu.
becruily se nikad ne objavljuje (nema licencu za korisnike).
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

DEMUCS_FILES = ("htdemucs_6s.yaml", "5c90dfd2-34c22ccb.th", "download_checks.json")


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def latest_engine(folder: Path) -> Path:
    found = [(int(m.group(1)), p) for p in Path(folder).glob("v*.json") if (m := re.fullmatch(r"v(\d+)", p.stem))]
    if not found:
        raise FileNotFoundError(f"Nema verzija enginea u {folder}")
    return max(found)[1]


# faza 11 C (Elvis 2026-12-11): karaoke (anvuew, GPL-3.0), BS-RoFormer SW i Mega 53 zasad samo u admin programu
ADMIN_ONLY = ("karaoke", "roformer-sw", "mvsep_mega")


def build(base_url: str, out: Path, model: str, files: list[Path], engine: Path, min_program: str) -> dict:
    from desktop.modeli import parse_manifest

    files = [Path(f) for f in files] + [Path(engine)]
    if any("becruily" in f.name.lower() for f in files):
        raise ValueError("becruily nema licencu za korisnike i ne objavljuje se")
    if bad := [f.name for f in files if any(k in f.name.lower() for k in ADMIN_ONLY)]:
        raise ValueError(f"Modeli samo admina (licenca) se ne objavljuju korisnicima: {', '.join(bad)}")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    base = base_url.rstrip("/")
    entries = []
    for f in files:
        if not f.is_file():
            raise FileNotFoundError(f"Nema fajla {f}")
        shutil.copy2(f, out / f.name)
        entries.append({"name": f.name, "url": f"{base}/{f.name}", "sha256": _sha256(out / f.name),
                        "size": (out / f.name).stat().st_size, "dozvola": "svi"})
    m = parse_manifest({"format": 1, "model": model, "engine": Path(engine).name, "min_program": min_program,
                        "files": entries})
    (out / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    return m


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    from desktop import __version__

    ap = argparse.ArgumentParser(prog="python -m tools.objavi_modele", description="Folder za objavu modela")
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", required=True, help="verzija modela, npr. 2026.12.06")
    ap.add_argument("--out", type=Path, default=Path("out/objava-modela"))
    ap.add_argument("--models-dir", type=Path, default=Path(".venv-sep/models"))
    ap.add_argument("--engine", type=Path)
    ap.add_argument("--min-program", default=__version__)
    a = ap.parse_args(argv)
    try:
        m = build(a.base_url, a.out, a.model, [a.models_dir / n for n in DEMUCS_FILES],
                  a.engine or latest_engine(Path("engine/verzije")), a.min_program)
    except (ValueError, FileNotFoundError) as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    size = sum(f["size"] for f in m["files"])
    print(f"{a.out / 'manifest.json'}: model {m['model']}, {len(m['files'])} fajla, {size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
