"""Modeli po manifestu (models/manifest.json na statičkom hostingu), u folderu modela korisnika.

  python -m desktop.modeli --manifest <url> --dir <folder> [--mode korisnik|admin] [--progress]

manifest.json:
  {"format": 1, "model": "2026.12.06", "engine": "v4.json", "min_program": "0.1.0",
   "files": [{"name": "htdemucs_6s.yaml", "url": "https://…", "sha256": "…", "size": 21, "dozvola": "svi"}, …]}

- "engine" je fajl s parametrima analize (engine/verzije/vN.json) koji korisnička verzija koristi za akorde.
- "dozvola": "svi" ili "admin". Korisnička verzija nikad ne skida "admin" fajlove (becruily nema licencu).
- stanje.json u folderu modela pamti verziju i sha256 skinutih fajlova, da se veliki fajlovi ne hashiraju
  pri svakom pokretanju.
"""
import argparse
import json
import re
import sys
from pathlib import Path

from desktop.azuriranje import fetch_json, file_entry, newer, version_key
from desktop.preuzimanje import DownloadError, download, progress_printer, replace_file

STATE = "stanje.json"
FORMAT = 1
PERMISSIONS = ("svi", "admin")
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]*$")


class ManifestError(Exception):
    pass


def parse_manifest(raw) -> dict:
    if not isinstance(raw, dict):
        raise ManifestError("manifest: očekujem objekat")
    if raw.get("format") != FORMAT:
        raise ManifestError(f"manifest: nepoznat format {raw.get('format')!r} (program zna {FORMAT})")
    model = raw.get("model")
    if not isinstance(model, str) or not model.strip():
        raise ManifestError("manifest: nema verzije modela (model)")
    try:
        version_key(raw.get("min_program", "0"))
    except ValueError as e:
        raise ManifestError(f"manifest: min_program: {e}") from None
    files = raw.get("files")
    if not isinstance(files, list) or not files:
        raise ManifestError("manifest: nema nijednog fajla")
    out, names = [], set()
    for i, f in enumerate(files, start=1):
        if not isinstance(f, dict):
            raise ManifestError(f"manifest: fajl {i} nije objekat")
        name = f.get("name")
        if not isinstance(name, str) or not _NAME.match(name) or ".." in name:
            raise ManifestError(f"manifest: fajl {i}: neispravan naziv {name!r}")
        if name in names or name == STATE:
            raise ManifestError(f"manifest: fajl {name} se pojavljuje dva puta")
        names.add(name)
        if f.get("dozvola") not in PERMISSIONS:
            raise ManifestError(f"manifest: {name}: dozvola mora biti jedno od {PERMISSIONS}")
        entry = file_entry(f, f"manifest: {name}", ManifestError)
        out.append({"name": name, **entry, "dozvola": f["dozvola"]})
    engine = raw.get("engine")
    if not any(f["name"] == engine and f["dozvola"] == "svi" for f in out):
        raise ManifestError("manifest: engine mora biti jedan od fajlova s dozvolom „svi“")
    return {"format": FORMAT, "model": model, "engine": engine, "min_program": raw.get("min_program", "0"),
            "files": out}


def wanted(m: dict, mode: str) -> list[dict]:
    return [f for f in m["files"] if f["dozvola"] == "svi" or mode == "admin"]


def read_state(d: Path) -> dict:
    try:
        data = json.loads((Path(d) / STATE).read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("files"), dict):
            return data
    except (OSError, ValueError):
        pass
    return {"model": None, "engine": None, "files": {}}


def _write_state(d: Path, state: dict) -> None:
    tmp = Path(d) / (STATE + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    replace_file(tmp, Path(d) / STATE)


def _have(d: Path, state: dict, f: dict) -> bool:
    p = Path(d) / f["name"]
    return state["files"].get(f["name"]) == f["sha256"] and p.is_file() and p.stat().st_size == f["size"]


def missing(m: dict, d: Path, mode: str) -> list[dict]:
    state = read_state(d)
    return [f for f in wanted(m, mode) if not _have(d, state, f)]


def install(m: dict, d: Path, mode: str, progress=None, program: str | None = None) -> None:
    """Skine šta fali, zapiše stanje, i obriše ranije skinute fajlove kojih novi manifest više nema."""
    if program is not None and newer(m["min_program"], program):
        raise ManifestError(f"Ovi modeli traže noviji program ({m['min_program']}); prvo ažuriraj program")
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    todo = missing(m, d, mode)
    total = sum(f["size"] for f in todo) or 1
    done = 0
    state = read_state(d)
    for f in todo:
        report = (lambda x, base=done, size=f["size"]: progress((base + x * size) / total)) if progress else None
        download(f["url"], d / f["name"], f["sha256"], f["size"], report)
        done += f["size"]
        state["files"][f["name"]] = f["sha256"]
        _write_state(d, state)
    keep = {f["name"] for f in wanted(m, mode)}
    for name in [n for n in state["files"] if n not in keep]:
        (d / name).unlink(missing_ok=True)
        del state["files"][name]
    state["model"], state["engine"] = m["model"], m["engine"]
    _write_state(d, state)
    if progress:
        progress(1.0)


def engine_config(d: Path) -> Path | None:
    """Parametri analize iz zadnjeg preuzetog manifesta (None dok modeli nisu preuzeti)."""
    state = read_state(d)
    p = Path(d) / state["engine"] if state.get("engine") else None
    return p if p is not None and p.is_file() else None


def status(d: Path, mode: str, m: dict | None, program: str) -> dict:
    """Stanje za ekran. spremno: preuzeta je neka cijela verzija modela (analiza radi i bez mreže)."""
    state = read_state(d)
    ready = bool(state.get("model")) and engine_config(d) is not None and all(
        (Path(d) / n).is_file() for n in state["files"])
    todo = missing(m, d, mode) if m else []
    return {"spremno": ready, "verzija": state.get("model"), "dostupna": m["model"] if m else None,
            "za_preuzimanje": sum(f["size"] for f in todo),
            "azurno": bool(m) and ready and not todo and state.get("model") == m["model"],
            "treba_novi_program": bool(m) and newer(m["min_program"], program)}


def fetch_manifest(url: str) -> dict:
    try:
        return parse_manifest(fetch_json(url))
    except (OSError, ValueError, DownloadError) as e:
        raise ManifestError(f"Manifest modela nije dostupan: {e}") from None


def main(argv=None) -> int:
    from desktop import __version__

    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m desktop.modeli", description="Preuzmi modele po manifestu")
    ap.add_argument("--manifest", required=True, help="URL manifest.json")
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--mode", choices=("korisnik", "admin"), default="korisnik")
    ap.add_argument("--progress", action="store_true")
    a = ap.parse_args(argv)
    try:
        m = fetch_manifest(a.manifest)
        install(m, a.dir, a.mode, progress_printer("modeli") if a.progress else None, program=__version__)
    except (ManifestError, DownloadError) as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    print(json.dumps({"korak": "modeli", "gotovo": 1.0}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
