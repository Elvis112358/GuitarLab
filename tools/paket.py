"""Instalacija korisničke verzije: prenosivi Python 3.11 + paketi + kod + frontend + ffmpeg (+ Inno Setup na Windowsu).

  python -m tools.paket --manifest-url https://<hosting>/modeli/manifest.json --program-url https://<hosting>/program.json
                        [--server-url https://<server>] [--web-url https://<web>]
                        [--izdanja-url https://<hosting>/v<verzija>] [--napomene "…"] [--ffmpeg <ffmpeg.exe>]
                        [--out build] [--bez-frontenda] [--bez-instalacije]

Pravi build/GuitarLab/ (program koji radi bez instalacije: GuitarLab.cmd), a ako je Inno Setup 6 instaliran i
build/GuitarLab-<verzija>-setup.exe. S --izdanja-url piše i build/program.json za objavu nove verzije.
Na Macu pravi build/GuitarLab.app i .dmg (neprovjereno: nema Maca na kom bi se probalo).
Alat ništa ne objavljuje; fajlove na hosting postavlja Elvis.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from desktop import __version__

REPO = Path(__file__).resolve().parent.parent
CODE_PACKAGES = ("desktop", "engine", "tools")
SKIP = shutil.ignore_patterns("__pycache__", "*.pyc", "*.mp3", "*.wav", "*.gp", "*.gp3", "*.gp4", "*.gp5", "*.gpx",
                              "*.pdf", "*.docx", ".arhiva")
SMOKE = ("import sys; sys.path.insert(0, '.'); import desktop.__main__, desktop.server, engine.pipeline, "
         "tools.razdvoji, uvicorn, audio_separator.separator, torch; print('uvoz u redu')")
APP_ID = "{8C4C8B9E-6E3A-4C55-9C7E-4F7A1B2C3D4E}"


def copy_code(repo: Path, out: Path) -> None:
    for pkg in CODE_PACKAGES:
        shutil.copytree(Path(repo) / pkg, Path(out) / pkg, ignore=SKIP, dirs_exist_ok=True)
    shutil.copytree(Path(repo) / "app" / "dist", Path(out) / "app" / "dist", dirs_exist_ok=True)


def write_marker(out: Path, manifest_url: str, program_url: str, server_url: str | None = None,
                 web_url: str | None = None) -> None:
    info = {"manifest_url": manifest_url, "program_url": program_url}
    info.update({k: v for k, v in (("server_url", server_url), ("web_url", web_url)) if v})
    (Path(out) / "korisnik.json").write_text(json.dumps(info, indent=1), encoding="utf-8")


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def program_json(version: str, notes: str, windows: Path | None, mac: Path | None, base_url: str) -> dict:
    base = base_url.rstrip("/")
    out = {"verzija": version, "napomene": notes}
    for key, path in (("windows", windows), ("mac", mac)):
        if path is not None:
            out[key] = {"url": f"{base}/{Path(path).name}", "sha256": _sha256(path), "size": Path(path).stat().st_size}
    return out


def iss_text(version: str, src: Path, outdir: Path) -> str:
    return f"""; Inno Setup 6, napravio tools/paket.py (ne mijenjati ručno)
#define Version "{version}"
[Setup]
AppId={{{APP_ID}
AppName=GuitarLab
AppVersion={{#Version}}
AppPublisher=GuitarLab
DefaultDirName={{localappdata}}\\Programs\\GuitarLab
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir={outdir}
OutputBaseFilename=GuitarLab-{{#Version}}-setup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
UninstallDisplayName=GuitarLab
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Prečica na radnoj površini"; Flags: unchecked

[InstallDelete]
; nova verzija ne smije zadržati stare fajlove koda (pjesme i modeli su u drugim folderima)
Type: filesandordirs; Name: "{{app}}\\python"
Type: filesandordirs; Name: "{{app}}\\desktop"
Type: filesandordirs; Name: "{{app}}\\engine"
Type: filesandordirs; Name: "{{app}}\\tools"
Type: filesandordirs; Name: "{{app}}\\app"

[Files]
Source: "{src}\\*"; DestDir: "{{app}}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{{autoprograms}}\\GuitarLab"; Filename: "{{app}}\\GuitarLab.cmd"; WorkingDir: "{{app}}"; IconFilename: "{{app}}\\python\\python.exe"
Name: "{{autodesktop}}\\GuitarLab"; Filename: "{{app}}\\GuitarLab.cmd"; WorkingDir: "{{app}}"; IconFilename: "{{app}}\\python\\python.exe"; Tasks: desktopicon

[Run]
; i poslije tihog ažuriranja (/SILENT) program se ponovo pokrene
Filename: "{{app}}\\GuitarLab.cmd"; Description: "Pokreni GuitarLab"; Flags: postinstall nowait shellexec

[UninstallDelete]
Type: filesandordirs; Name: "{{app}}"
"""


LAUNCHER_CMD = """@echo off
rem GuitarLab (korisnička verzija). Zatvori ovaj prozor da ugasiš program.
title GuitarLab
cd /d "%~dp0"
rem samo paketi iz instalacije, ne korisnikov Python (pip --user, PYTHONPATH); poslovi nasljeđuju ovo okruženje
set PYTHONNOUSERSITE=1
set PYTHONPATH=
set PYTHONHOME=
"python\\python.exe" -m desktop %*
if errorlevel 1 pause
"""

LAUNCHER_MAC = """#!/bin/bash
# GuitarLab (korisnička verzija): pokreće lokalni server i otvara preglednik.
DIR="$(cd "$(dirname "$0")/../Resources" && pwd)"
cd "$DIR" || exit 1
export PYTHONNOUSERSITE=1
unset PYTHONPATH PYTHONHOME
mkdir -p "$HOME/Library/Logs"
exec "$DIR/python/bin/python3" -m desktop "$@" >> "$HOME/Library/Logs/GuitarLab.log" 2>&1
"""

INFO_PLIST = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>GuitarLab</string>
<key>CFBundleIdentifier</key><string>app.guitarlab.desktop</string>
<key>CFBundleVersion</key><string>{version}</string>
<key>CFBundleShortVersionString</key><string>{version}</string>
<key>CFBundleExecutable</key><string>GuitarLab</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>LSMinimumSystemVersion</key><string>11.0</string>
</dict></plist>
"""


def _run(cmd: list[str], **kw) -> None:
    print("»", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def standalone_python() -> Path:
    """Folder samostalnog CPythona 3.11 (python-build-standalone, preko uv-a)."""
    exe = subprocess.run(["uv", "python", "find", "--system", "3.11"], capture_output=True, text=True, check=True)
    p = Path(exe.stdout.strip()).resolve()
    return p.parent.parent if p.parent.name == "bin" else p.parent


def install_python(dest: Path) -> Path:
    shutil.copytree(standalone_python(), dest, ignore=shutil.ignore_patterns("__pycache__"))
    for marker in dest.rglob("EXTERNALLY-MANAGED"):
        marker.unlink()
    py = dest / ("python.exe" if sys.platform == "win32" else "bin/python3")
    _run(["uv", "pip", "install", "--python", py, "--break-system-packages", "--index-strategy", "unsafe-best-match",
          "-r", REPO / "requirements-korisnik.txt"])
    return py


def find_iscc() -> Path | None:
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        if base and (p := Path(base) / "Inno Setup 6" / "ISCC.exe").is_file():
            return p
    found = shutil.which("iscc")
    return Path(found) if found else None


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.paket", description="Instalacija korisničke verzije")
    ap.add_argument("--manifest-url", required=True)
    ap.add_argument("--program-url", required=True)
    ap.add_argument("--server-url", help="server GuitarLaba (nalog, objava verzija)")
    ap.add_argument("--web-url", help="web aplikacija (jedino porijeklo koje smije zvati program)")
    ap.add_argument("--izdanja-url", help="osnovni URL instalacija ove verzije (za program.json)")
    ap.add_argument("--napomene", default="")
    ap.add_argument("--ffmpeg", type=Path, help="ffmpeg izvršni fajl (zadano s PATH-a); za objavu LGPL build")
    ap.add_argument("--out", type=Path, default=REPO / "build")
    ap.add_argument("--bez-frontenda", action="store_true", help="ne gradi app/dist ponovo")
    ap.add_argument("--bez-instalacije", action="store_true", help="samo folder, bez Inno Setupa / dmg-a")
    a = ap.parse_args(argv)

    mac = sys.platform == "darwin"
    out = a.out.resolve()
    target = out / ("GuitarLab.app" if mac else "GuitarLab")
    if target.exists():
        shutil.rmtree(target)
    root = target / "Contents" / "Resources" if mac else target
    root.mkdir(parents=True)

    if not a.bez_frontenda:
        npm = shutil.which("npm") or "npm"
        _run([npm, "run", "build"], cwd=REPO / "app")
    copy_code(REPO, root)
    write_marker(root, a.manifest_url, a.program_url, a.server_url, a.web_url)
    ffmpeg = a.ffmpeg or (Path(shutil.which("ffmpeg")) if shutil.which("ffmpeg") else None)
    if ffmpeg is None:
        print("Greška: nema ffmpeg-a (--ffmpeg)", file=sys.stderr)
        return 1
    (root / "ffmpeg").mkdir()
    shutil.copy2(ffmpeg, root / "ffmpeg" / ffmpeg.name)
    probe = ffmpeg.with_name("ffprobe" + ffmpeg.suffix)
    if probe.is_file():
        shutil.copy2(probe, root / "ffmpeg" / probe.name)
    py = install_python(root / "python")
    _run([py, "-m", "compileall", "-q", "-j", "0", root / "desktop", root / "engine", root / "tools"])
    # program, analiza i razdvajanje se moraju moći učitati u instalaciji (paket koji fali se vidi ovdje, ne kod korisnika)
    _run([py, "-I", "-c", SMOKE], cwd=root)

    installer = None
    if mac:
        (target / "Contents" / "MacOS").mkdir(parents=True)
        launcher = target / "Contents" / "MacOS" / "GuitarLab"
        launcher.write_text(LAUNCHER_MAC, encoding="utf-8")
        launcher.chmod(0o755)
        (target / "Contents" / "Info.plist").write_text(INFO_PLIST.format(version=__version__), encoding="utf-8")
        if not a.bez_instalacije:
            installer = out / f"GuitarLab-{__version__}.dmg"
            installer.unlink(missing_ok=True)
            _run(["hdiutil", "create", "-volname", "GuitarLab", "-srcfolder", target, "-ov", "-format", "UDZO",
                  installer])
    else:
        (root / "GuitarLab.cmd").write_text(LAUNCHER_CMD.replace("\n", "\r\n"), encoding="utf-8")
        if not a.bez_instalacije:
            iscc = find_iscc()
            if iscc is None:
                print("Inno Setup 6 nije instaliran: napravljen je samo folder", target, flush=True)
            else:
                iss = out / "GuitarLab.iss"
                iss.write_text(iss_text(__version__, target, out), encoding="utf-8-sig")
                _run([iscc, "/Q", iss])
                installer = out / f"GuitarLab-{__version__}-setup.exe"
    if installer and a.izdanja_url:
        prog = program_json(__version__, a.napomene, None if mac else installer, installer if mac else None,
                            a.izdanja_url)
        (out / "program.json").write_text(json.dumps(prog, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Gotovo: {target}" + (f", {installer}" if installer else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
