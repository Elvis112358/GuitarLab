"""Nova verzija programa: diže desktop/__version__ i dopisuje šta je novo u desktop/izmjene.json.

  python -m tools.verzija patch|minor|major --novo "Šta je novo" [--novo "…"]

Verzija je samo brojevi (X.Y.Z). Bez opisa nove verzije nema: „O programu“ i GitHub izdanje ga prikazuju.
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_LINE = re.compile(r'^__version__ = "([^"]*)"$', re.M)


def bump(version: str, kind: str) -> str:
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"Verzija mora biti X.Y.Z, a ne {version!r}")
    major, minor, patch = (int(x) for x in version.split("."))
    if kind == "major":
        return f"{major + 1}.0.0"
    if kind == "minor":
        return f"{major}.{minor + 1}.0"
    if kind == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise ValueError(f"Nepoznata vrsta verzije: {kind}")


def release(repo: Path, kind: str, novo: list[str], today: date) -> str:
    novo = [n.strip() for n in novo if n.strip()]
    if not novo:
        raise ValueError("Nova verzija treba bar jednu stavku „šta je novo“ (--novo)")
    init = Path(repo) / "desktop" / "__init__.py"
    text = init.read_text(encoding="utf-8")
    m = _LINE.search(text)
    if not m:
        raise ValueError(f"{init}: nema linije __version__")
    version = bump(m.group(1), kind)
    changes_path = Path(repo) / "desktop" / "izmjene.json"
    changes = json.loads(changes_path.read_text(encoding="utf-8")) if changes_path.is_file() else []
    changes.insert(0, {"verzija": version, "datum": today.isoformat(), "novo": novo})
    init.write_text(_LINE.sub(f'__version__ = "{version}"', text, count=1), encoding="utf-8")
    changes_path.write_text(json.dumps(changes, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return version


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.verzija", description="Nova verzija programa")
    ap.add_argument("vrsta", choices=("patch", "minor", "major"))
    ap.add_argument("--novo", action="append", default=[], help="šta je novo (može više puta)")
    a = ap.parse_args(argv)
    try:
        print(release(REPO, a.vrsta, a.novo, date.today()))
    except ValueError as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
