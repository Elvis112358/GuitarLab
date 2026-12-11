"""Instalacija korisničke verzije: prenosivi Python 3.11 + paketi + kod + frontend (+ Inno Setup na Windowsu).

  python -m tools.paket [--manifest-url …/kanal/manifest.json] [--program-url …/kanal/program.json]
                        [--server-url https://<server>] [--web-url https://<web>]
                        [--izdanja-url https://<hosting>/v<verzija>] [--napomene "…"]
                        [--out build] [--bez-frontenda] [--bez-instalacije]

Pravi build/GuitarLab/ (program koji radi bez instalacije: GuitarLab.cmd), a ako je Inno Setup 6 instaliran i
build/GuitarLab-<verzija>-setup.exe. S --izdanja-url piše i build/program.json za objavu nove verzije.
Na Macu pravi build/GuitarLab.app i .dmg (neprovjereno: nema Maca na kom bi se probalo).
Alat ništa ne objavljuje; fajlove na hosting postavlja Elvis.
ffmpeg nije u instalaciji (2026-12-11): mp3 čita libsndfile (soundfile), a trake piše soundfile (tools/razdvoji.py).

  python -m tools.paket --admin --server-url https://<server> --web-url https://<web> [--repo C:\\Code\\GuitarLab]

pravi build/GuitarLab-Admin-<verzija>-setup.exe: mala instalacija (admin.json i ikona) čija prečica pokreće kod i
.venv iz repoa, na portu 47801, pa radi istovremeno s korisničkom verzijom.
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
# u site-packages: zaglavlja i .lib PyTorcha (samo za gradnju C++ dodataka) i paketi koje program nikad ne učita
# (provjereno 2026-12-11: razdvajanje, analiza i pokretanje bez njih; uvoze ih samo torch.compile i torchvision)
PRUNE = ("torch/include", "torch/lib/*.lib", "torch/share", "torchvision", "PIL", "sympy", "networkx")
APP_ID = "{8C4C8B9E-6E3A-4C55-9C7E-4F7A1B2C3D4E}"
ADMIN_APP_ID = "{3F6D2A71-9B4E-4C8A-B2D5-7E1F0C9A6B34}"  # posebna instalacija, radi uz korisničku
DEFAULT_MANIFEST_URL = "https://github.com/Elvis112358/GuitarLab/releases/download/kanal/manifest.json"
DEFAULT_PROGRAM_URL = "https://github.com/Elvis112358/GuitarLab/releases/download/kanal/program.json"
# bez konzole; -E -s: bez PYTHONPATH/PYTHONHOME i korisnikovih paketa (poslovi nasljeđuju okruženje iz isolate_env)
USER_START = r'Filename: "{app}\python\pythonw.exe"; Parameters: "-E -s -m desktop"; WorkingDir: "{app}"'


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
    from desktop.prozor import identity
    icon = r'IconFilename: "{app}\desktop\ikone\guitarlab.ico"' + f'; AppUserModelID: "{identity(True).app_id}"'
    return rf"""; Inno Setup 6, napravio tools/paket.py (ne mijenjati ručno)
#define Version "{version}"
[Setup]
AppId={{{APP_ID}
AppName=GuitarLab
AppVersion={{#Version}}
AppPublisher=GuitarLab
VersionInfoVersion={{#Version}}
DefaultDirName={{localappdata}}\Programs\GuitarLab
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir={outdir}
OutputBaseFilename=GuitarLab-{{#Version}}-setup
SetupIconFile={src}\desktop\ikone\guitarlab.ico
UninstallDisplayIcon={{app}}\desktop\ikone\guitarlab.ico
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
UninstallDisplayName=GuitarLab
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Prečica na radnoj površini"

[InstallDelete]
; nova verzija ne smije zadržati stare fajlove koda (pjesme i modeli su u drugim folderima)
Type: filesandordirs; Name: "{{app}}\python"
Type: filesandordirs; Name: "{{app}}\desktop"
Type: filesandordirs; Name: "{{app}}\engine"
Type: filesandordirs; Name: "{{app}}\tools"
Type: filesandordirs; Name: "{{app}}\app"

[Files]
Source: "{src}\*"; DestDir: "{{app}}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{{autoprograms}}\GuitarLab"; {USER_START}; {icon}
Name: "{{autodesktop}}\GuitarLab"; {USER_START}; {icon}; Tasks: desktopicon

[Run]
; i poslije tihog ažuriranja (/SILENT) program se ponovo pokrene
{USER_START}; Description: "Pokreni GuitarLab"; Flags: postinstall nowait

[UninstallDelete]
Type: filesandordirs; Name: "{{app}}"
"""


def admin_json(repo: Path, server_url: str, web_url: str) -> dict:
    """admin.json admin instalacije: kod iz repoa, server i web, port 47801 (radi uz korisničku verziju)."""
    from desktop.runtime import ADMIN_PORT
    return {"repo": str(repo), "server_url": server_url, "web_url": web_url, "port": ADMIN_PORT}


def iss_admin_text(version: str, repo: Path, admin_file: Path, outdir: Path) -> str:
    """Mala instalacija: samo admin.json i ikona; prečica pokreće kod i .venv iz repoa (uvijek najnoviji kod)."""
    from desktop.prozor import identity
    icon_src = Path(repo) / "desktop" / "ikone" / "guitarlab-admin.ico"
    start = (f'Filename: "{Path(repo) / ".venv" / "Scripts" / "pythonw.exe"}"; '
             rf'Parameters: "-m desktop --admin-json ""{{app}}\admin.json"""; WorkingDir: "{repo}"')
    icon = r'IconFilename: "{app}\guitarlab-admin.ico"' + f'; AppUserModelID: "{identity(False).app_id}"'
    lnk = '"""{autoprograms}\\GuitarLab Admin.lnk"""'  # navodnici za Inno (put s razmakom)
    return rf"""; Inno Setup 6, napravio tools/paket.py --admin (ne mijenjati ručno)
#define Version "{version}"
[Setup]
AppId={{{ADMIN_APP_ID}
AppName=GuitarLab Admin
AppVersion={{#Version}}
AppPublisher=GuitarLab
VersionInfoVersion={{#Version}}
DefaultDirName={{localappdata}}\Programs\GuitarLab Admin
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
OutputDir={outdir}
OutputBaseFilename=GuitarLab-Admin-{{#Version}}-setup
SetupIconFile={icon_src}
UninstallDisplayIcon={{app}}\guitarlab-admin.ico
Compression=lzma2
WizardStyle=modern
UninstallDisplayName=GuitarLab Admin

[Tasks]
Name: "desktopicon"; Description: "Prečica na radnoj površini"

[Files]
Source: "{admin_file}"; DestDir: "{{app}}"; Flags: ignoreversion
Source: "{icon_src}"; DestDir: "{{app}}"; Flags: ignoreversion

[Icons]
Name: "{{autoprograms}}\GuitarLab Admin"; {start}; {icon}
Name: "{{autodesktop}}\GuitarLab Admin"; {start}; {icon}; Tasks: desktopicon

[Run]
; venv pokretač pokrenut iz Setupa ne uspije pokrenuti Python ("Unable to create process"), a iz Explorera radi:
; zato prečicu otvara explorer.exe
Filename: "{{win}}\explorer.exe"; Parameters: {lnk}; Description: "Pokreni GuitarLab Admin"; Flags: postinstall nowait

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


def prune(python_dir: Path) -> int:
    """Obriše PRUNE iz site-packages prenosivog Pythona; vrati broj obrisanih bajtova."""
    removed = 0
    for site in [*Path(python_dir).glob("Lib/site-packages"), *Path(python_dir).glob("lib/python3*/site-packages")]:
        for pattern in PRUNE:
            for hit in site.glob(pattern):
                files = [hit] if hit.is_file() else [f for f in hit.rglob("*") if f.is_file()]
                removed += sum(f.stat().st_size for f in files)
                shutil.rmtree(hit) if hit.is_dir() else hit.unlink()
    return removed


def find_iscc() -> Path | None:
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        if base and (p := Path(base) / "Inno Setup 6" / "ISCC.exe").is_file():
            return p
    found = shutil.which("iscc")
    return Path(found) if found else None


def pe_is_gui(exe: Path) -> bool:
    """Windows .exe bez konzole (PE subsystem 2)."""
    b = Path(exe).read_bytes()[:4096]
    offset = int.from_bytes(b[0x3C:0x40], "little")
    return b[offset:offset + 4] == b"PE\0\0" and int.from_bytes(b[offset + 0x5C:offset + 0x5E], "little") == 2


def fix_venv_pythonw(repo: Path) -> bool:
    """uv zna napraviti .venv\\Scripts\\pythonw.exe kao kopiju konzolnog python.exe, pa prečica otvori konzolu.
    Tada ga zamijeni GUI pokretačem standardnog venv-a iz istog Pythona (home u pyvenv.cfg). True: zamijenjen."""
    exe = Path(repo) / ".venv" / "Scripts" / "pythonw.exe"
    if pe_is_gui(exe):
        return False
    cfg = (Path(repo) / ".venv" / "pyvenv.cfg").read_text(encoding="utf-8")
    home = next(line.split("=", 1)[1].strip() for line in cfg.splitlines() if line.split("=")[0].strip() == "home")
    gui = Path(home) / "Lib" / "venv" / "scripts" / "nt" / "pythonw.exe"
    if not gui.is_file() or not pe_is_gui(gui):
        raise RuntimeError(f"{exe} otvara konzolu, a u {home} nema GUI pokretača za venv")
    shutil.copy2(gui, exe)
    return True


def build_admin(repo: Path, server_url: str | None, web_url: str | None, out: Path) -> int:
    from desktop.runtime import detect
    if not server_url or not web_url:
        print("Greška: admin instalacija treba --server-url i --web-url", file=sys.stderr)
        return 1
    if not (repo / ".venv" / "Scripts" / "pythonw.exe").is_file():
        print(f"Greška: u {repo} nema .venv\\Scripts\\pythonw.exe", file=sys.stderr)
        return 1
    if sys.platform == "win32" and fix_venv_pythonw(repo):
        print("Ispravljen .venv/Scripts/pythonw.exe (bio je konzolni, prečica bi otvorila konzolu)", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    admin_file = out / "admin.json"
    admin_file.write_text(json.dumps(admin_json(repo, server_url, web_url), indent=1), encoding="utf-8")
    detect(repo, admin_json=admin_file)  # loš admin.json se vidi ovdje, ne pri pokretanju
    iscc = find_iscc()
    if iscc is None:
        print("Greška: Inno Setup 6 nije instaliran", file=sys.stderr)
        return 1
    iss = out / "GuitarLab-Admin.iss"
    iss.write_text(iss_admin_text(__version__, repo, admin_file, out), encoding="utf-8-sig")
    _run([iscc, "/Q", iss])
    print(f"Gotovo: {out / f'GuitarLab-Admin-{__version__}-setup.exe'}", flush=True)
    return 0


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.paket", description="Instalacija korisničke ili admin verzije")
    ap.add_argument("--admin", action="store_true", help="admin instalacija: pokretač za repo (--repo)")
    ap.add_argument("--repo", type=Path, default=REPO, help="repo koji admin pokreće (zadano ovaj)")
    ap.add_argument("--manifest-url", default=DEFAULT_MANIFEST_URL)
    ap.add_argument("--program-url", default=DEFAULT_PROGRAM_URL)
    ap.add_argument("--server-url", help="server GuitarLaba (nalog, objava verzija)")
    ap.add_argument("--web-url", help="web aplikacija (jedino porijeklo koje smije zvati program)")
    ap.add_argument("--izdanja-url", help="osnovni URL instalacija ove verzije (za program.json)")
    ap.add_argument("--napomene", default="")
    ap.add_argument("--out", type=Path, default=REPO / "build")
    ap.add_argument("--bez-frontenda", action="store_true", help="ne gradi app/dist ponovo")
    ap.add_argument("--bez-instalacije", action="store_true", help="samo folder, bez Inno Setupa / dmg-a")
    a = ap.parse_args(argv)
    if a.admin:
        return build_admin(a.repo.resolve(), a.server_url, a.web_url, a.out.resolve())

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
    py = install_python(root / "python")
    print(f"Izbačeno iz site-packages: {prune(root / 'python') / 1e6:.0f} MB", flush=True)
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
