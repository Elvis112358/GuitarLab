"""Stanje korisničke verzije za ekran: modeli (manifest) i nova verzija programa; poslovi preuzimanja i instalacija.

Manifest i program.json se čitaju u pozadini (pri pokretanju i na zahtjev), a zadnji manifest se čuva u
<podaci>/manifest.json, pa ekran radi i bez mreže. Na mrežu idu samo GET zahtjevi za ta dva fajla.
"""
import json
import sys
import threading
import time
from pathlib import Path

from desktop import __version__, izmjene
from desktop.azuriranje import check, install_command
from desktop.jobs import JobQueue
from desktop.modeli import ManifestError, fetch_manifest, parse_manifest, status
from desktop.preuzimanje import sha256_file
from desktop.runtime import Runtime

UPDATES = "azuriranje"


class SistemError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class Sistem:
    def __init__(self, rt: Runtime, jobs: JobQueue, platform: str = sys.platform):
        self.rt, self.jobs, self.platform = rt, jobs, platform
        self.lock = threading.Lock()
        self.manifest = self._cached_manifest()
        self.program: dict | None = None
        self._thread: threading.Thread | None = None

    # --- čitanje s mreže ---
    def _cached_manifest(self) -> dict | None:
        try:
            return parse_manifest(json.loads((self.rt.data / "manifest.json").read_text(encoding="utf-8")))
        except (OSError, ValueError, ManifestError):
            return None

    def _refresh(self) -> None:
        if self.rt.manifest_url:
            try:
                m = fetch_manifest(self.rt.manifest_url)
                self.rt.data.mkdir(parents=True, exist_ok=True)
                (self.rt.data / "manifest.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
                with self.lock:
                    self.manifest = m
            except (ManifestError, OSError):
                pass
        if self.rt.program_url:
            found = check(self.rt.program_url, __version__, self.rt.data / "program.json", time.time(), self.platform)
            with self.lock:
                self.program = found

    def refresh(self, wait: bool = False) -> None:
        if not self.rt.korisnik:
            return
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._refresh, daemon=True)
            self._thread.start()
        if wait:
            self._thread.join(timeout=60)

    # --- stanje ---
    def _job(self, kind: str) -> dict | None:
        j = self.jobs.for_song(f"sistem:{kind}")
        return j.to_dict() if j else None

    def installer_path(self) -> Path | None:
        if not self.program:
            return None
        return self.rt.data / UPDATES / self.program["fajl"]["url"].rsplit("/", 1)[-1]

    def info(self) -> dict:
        if not self.rt.korisnik:
            return {"nacin": "admin", "verzija": __version__, "modeli": None, "program": None, "izmjene": izmjene()}
        with self.lock:
            m, prog = self.manifest, self.program
        modeli = {**status(self.rt.models, "korisnik", m, __version__), "posao": self._job("modeli")}
        program = None
        if prog:
            path = self.installer_path()
            job = self._job("program")
            done = bool(path and path.is_file() and job and job["state"] == "gotovo")
            program = {"verzija": prog["verzija"], "napomene": prog["napomene"], "velicina": prog["fajl"]["size"],
                       "preuzeto": done, "posao": job}
        return {"nacin": "korisnik", "verzija": __version__, "modeli": modeli, "program": program,
                "izmjene": izmjene()}

    def models_ready(self) -> bool:
        return status(self.rt.models, "korisnik", None, __version__)["spremno"]

    # --- radnje ---
    def _need_user(self) -> None:
        if not self.rt.korisnik:
            raise SistemError(400, "Samo u korisničkoj verziji programa")

    def start_models(self):
        self._need_user()
        if not self.rt.manifest_url:
            raise SistemError(400, "Adresa manifesta modela nije podešena")
        cmd = [str(self.rt.sep_python()), "-m", "desktop.modeli", "--manifest", self.rt.manifest_url,
               "--dir", str(self.rt.models), "--mode", "korisnik", "--progress"]
        return self.jobs.submit_system("modeli", [("modeli", cmd)], self.rt.data)

    def start_program(self):
        self._need_user()
        with self.lock:
            prog = self.program
        if not prog:
            raise SistemError(409, "Nema nove verzije programa")
        f = prog["fajl"]
        cmd = [str(self.rt.sep_python()), "-m", "desktop.preuzimanje", f["url"], str(self.installer_path()),
               "--sha256", f["sha256"], "--size", str(f["size"]), "--progress"]
        return self.jobs.submit_system("program", [("preuzimanje", cmd)], self.rt.data)

    def install(self, launcher) -> None:
        """Provjeri skinutu instalaciju i pokrene je (launcher dobija komandu); poslije toga se program gasi."""
        self._need_user()
        info = self.info()["program"]
        if not info or not info["preuzeto"]:
            raise SistemError(409, "Nova verzija još nije preuzeta")
        path = self.installer_path()
        if sha256_file(path) != self.program["fajl"]["sha256"]:
            path.unlink(missing_ok=True)
            raise SistemError(409, "Preuzeta instalacija nije ispravna; preuzmi je ponovo")
        launcher(install_command(path, self.platform))
