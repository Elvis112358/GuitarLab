"""Objava korisničke verzije (i po želji modela) na GitHub Releases preko `gh`.

  python -m tools.objavi_program --setup build/GuitarLab-0.2.0-setup.exe --program-json build/program.json
                                 [--modeli out/objava-modela --model <verzija>] [--repo Elvis112358/GuitarLab]
                                 [--objavi]

Bez --objavi samo ispiše komande (suha proba). Izdanja: kanal (prerelease; stalni URL-ovi manifest.json i
program.json), modeli-<verzija> (prerelease) i v<verzija> (latest, instalacija). Svaku objavu Elvis odobrava.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from desktop import __version__, izmjene

REPO = "Elvis112358/GuitarLab"
KANAL_NOTES = "Stalne adrese za program: manifest.json (modeli) i program.json (zadnja verzija programa)."


def _notes(version: str) -> str:
    for v in izmjene():
        if v.get("verzija") == version:
            return "\n".join(f"- {n}" for n in v.get("novo", []))
    return f"GuitarLab {version}"


def check_versions(version: str, setup: Path, program_json_path: Path, repo: str) -> None:
    """Prije ijedne komande: iste verzije, a program.json opisuje baš ovu instalaciju na adresi izdanja
    (inače svi instalirani programi pri ažuriranju dobiju pogrešan sha256 ili 404)."""
    data = json.loads(Path(program_json_path).read_text(encoding="utf-8"))
    m = re.fullmatch(r"GuitarLab-(.+)-setup\.exe", Path(setup).name)
    found = {"program": version, "program.json": data.get("verzija"), "instalacija": m.group(1) if m else Path(setup).name}
    if len(set(found.values())) != 1:
        raise ValueError("Različite verzije: " + ", ".join(f"{k} {v}" for k, v in found.items()))
    win = data.get("windows") or {}
    url = f"https://github.com/{repo}/releases/download/v{version}/{Path(setup).name}"
    if win.get("url") != url:
        raise ValueError(f"URL u program.json ({win.get('url')}) nije {url}; napravi instalaciju s --izdanja-url")
    if win.get("sha256") != _sha256(setup) or win.get("size") != Path(setup).stat().st_size:
        raise ValueError("sha256 ili veličina u program.json ne odgovara instalaciji (napravljena ponovo poslije?)")


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def commands(version: str, setup: Path, program_json_path: Path, repo: str, models_dir: Path | None,
             model: str | None) -> list[list[str]]:
    check_versions(version, setup, program_json_path, repo)
    r = ["--repo", repo]
    out = []
    if models_dir is not None:
        if not model:
            raise ValueError("Uz --modeli treba --model <verzija>")
        files = sorted(str(p) for p in Path(models_dir).iterdir() if p.is_file() and p.name != "manifest.json")
        out.append(["gh", "release", "create", f"modeli-{model}", *files, "--prerelease",
                    "--title", f"Modeli {model}", "--notes", f"Modeli za GuitarLab, verzija {model}", *r])
        out.append(["gh", "release", "upload", "kanal", str(Path(models_dir) / "manifest.json"), "--clobber", *r])
    out.append(["gh", "release", "create", f"v{version}", str(setup), "--title", f"GuitarLab {version}",
                "--notes", _notes(version), "--latest", *r])
    out.append(["gh", "release", "upload", "kanal", str(program_json_path), "--clobber", *r])
    return out


def ensure_kanal(repo: str, run) -> bool:
    """Napravi izdanje kanal ako ne postoji. run(cmd) -> bool (uspjeh). True: napravljeno."""
    if run(["gh", "release", "view", "kanal", "--repo", repo]):
        return False
    run(["gh", "release", "create", "kanal", "--prerelease", "--title", "kanal", "--notes", KANAL_NOTES,
         "--repo", repo])
    return True


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.objavi_program", description=__doc__.splitlines()[0])
    ap.add_argument("--setup", type=Path, required=True)
    ap.add_argument("--program-json", type=Path, required=True)
    ap.add_argument("--modeli", type=Path, help="folder iz tools.objavi_modele")
    ap.add_argument("--model", help="verzija modela (izdanje modeli-<verzija>)")
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--objavi", action="store_true", help="stvarno objavi (bez ovoga samo ispiše komande)")
    a = ap.parse_args(argv)
    try:
        cmds = commands(__version__, a.setup, a.program_json, a.repo, a.modeli, a.model)
    except (ValueError, OSError) as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    if not a.objavi:
        print("Suha proba (ništa se ne objavljuje; za objavu dodaj --objavi):")
        print("  (ako ne postoji) gh release create kanal --prerelease …")
        for c in cmds:
            print("  " + subprocess.list2cmdline(c))
        return 0

    def run(cmd) -> bool:
        return subprocess.run(cmd, capture_output=cmd[2] == "view").returncode == 0

    ensure_kanal(a.repo, run)
    for c in cmds:
        print("»", subprocess.list2cmdline(c), flush=True)
        if not run(c):
            print("Greška: komanda nije uspjela; prethodni koraci su ostali objavljeni", file=sys.stderr)
            return 1
    print(f"Objavljeno: https://github.com/{a.repo}/releases/tag/v{__version__}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
