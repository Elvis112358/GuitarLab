"""Poslovi u pozadini: razdvajanje traka (.venv-sep), analiza i priprema pregleda (.venv), kao zasebni procesi.

Dvije trake: „teski“ (razdvajanje, analiza: cijeli procesor) i „laki“ (priprema pregleda); u svakoj jedan posao
u isto vrijeme, redom predaje.
"""
import functools
import itertools
import json
import logging
import os
import shutil
import subprocess
import sys
import threading
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from desktop.child import PARENT_ENV
from desktop.envs import kill_tree, popen_kwargs, venv_python, watched
from desktop.library import MARKER, STEMS, SongRef, stems_ready
from desktop.runtime import NeedModels, Runtime
from tools.poravnaj_tekst import STEM_DIRS

KINDS = ("razdvajanje", "analiza", "priprema", "vokali", "klavir", "rijeci")  # vokali, klavir, rijeci: samo admin
SYSTEM_KINDS = ("modeli", "program")  # preuzimanja korisničke verzije, nisu vezana za pjesmu
# modeli u teškoj traci: ne mijenjaju se dok razdvajanje ili analiza koriste stare fajlove
LANE = {"razdvajanje": "teski", "analiza": "teski", "vokali": "teski", "klavir": "teski", "priprema": "laki", "rijeci": "teski",
        "modeli": "teski", "program": "laki"}
# korak koji smije pasti: greška ide u log, a posao nastavlja (stereo i note gitare su dodatak, akordi su glavni)
OPTIONAL_STEPS = {"stereo", "gitara"}
log = logging.getLogger(__name__)


@functools.lru_cache(maxsize=None)
def basic_pitch_ready(py: Path) -> bool:
    """Ima li Python (venv ili ugrađeni) paket basic_pitch, bez pokretanja interpretera."""
    py = Path(py)
    roots = (py.parent, py.parent.parent)  # ugrađeni Python: python.exe uz Lib; venv: Scripts/python.exe
    return any((r / "Lib" / "site-packages" / "basic_pitch").is_dir()
               or any(r.glob("lib/python3*/site-packages/basic_pitch")) for r in roots)


def _guitar(py: str, ref: SongRef, extra: tuple[str, ...] = ()) -> list[tuple[str, list[str]]]:
    """Korak „gitara“ (tools/note_gitare.py) samo kad okruženje ima basic-pitch."""
    if not basic_pitch_ready(Path(py)):
        return []
    src = ref.source
    return [("gitara", [py, "-m", "tools.note_gitare", ref.folder, "--training", str(src.training),
                        "--work", str(src.work), *extra, "--progress"])]


def commands_for(kind: str, ref: SongRef, root: Path) -> list[tuple[str, list[str]]]:
    src = ref.source
    if kind == "rijeci":  # Poravnaj s vokalom iz pogleda Uz pjesmu (tekst.txt), uvijek iznova
        return [("rijeci", [str(venv_python(root, ".venv-tekst")), "-m", "tools.poravnaj_tekst", ref.folder,
                            "--training", str(src.training), "--work", str(src.work), "--tekst", "--ponovo", "--progress"])]
    if kind == "priprema":
        return _priprema(ref, root)
    # .venv-sep se traži tek za poslove koji razdvajaju trake (priprema i rijeci ga ne koriste)
    split = ("razdvajanje", [str(venv_python(root, ".venv-sep")), "-m", "tools.razdvoji", ref.folder,
                             "--training", str(src.training), "--work", str(src.work), "--progress"])
    if kind == "razdvajanje":
        return [split]
    if kind == "analiza":
        chords = ("akordi", [sys.executable, "-m", "engine", "analyze-stems", str(ref.work_dir / STEMS)])
        guitar = _guitar(split[1][0], ref)
        # admin: stereo gitare (lijevo, desno) prije nota, samo kad se note gitare računaju; korisnik ga nema
        stereo = [("stereo", [sys.executable, "-m", "tools.gitare_stereo", ref.folder, "--training", str(src.training),
                              "--work", str(src.work), "--progress"])] if guitar else []
        return ([] if stems_ready(ref.work_dir) else [split]) + stereo + guitar + [chords]
    if kind in ("vokali", "klavir"):
        step = {"vokali": "karaoke", "klavir": "klavir"}[kind]
        extra = ("karaoke" if kind == "vokali" else "klavir_sw",
                 split[1][:-1] + ["--samo", step, "--progress"])
        # glavni vokal mijenja sloj Vokal, pa analiza ide ponovo; klavir ne mijenja analizu
        chords = ("akordi", [sys.executable, "-m", "engine", "analyze-stems", str(ref.work_dir / STEMS)])
        return [extra, chords] if kind == "vokali" else [extra]
    raise ValueError(f"Nepoznata vrsta posla: {kind}")


def _priprema(ref: SongRef, root: Path) -> list[tuple[str, list[str]]]:
    """Pripremi pregled: poravnanje akordi.txt sa snimkom; nacrt sa samo tekstom prvo dobija vremena riječi."""
    src = ref.source
    prep = [sys.executable, "-m", "desktop.priprema", ref.folder, "--training", str(src.training),
            "--work", str(src.work), "--gt", str(src.gt)]
    steps = [("priprema", prep)]
    if not lyrics_only_chart(ref.dir / "akordi.txt"):
        return steps
    words = ("rijeci", [str(venv_python(root, ".venv-tekst")), "-m", "tools.poravnaj_tekst", ref.folder,
                        "--training", str(src.training), "--work", str(src.work), "--progress"])
    if not any((ref.work_dir / d / "vocals.wav").is_file() for d in STEM_DIRS):
        steps.insert(0, ("trake", prep + ["--trake"]))
        return [steps[0], words, steps[1]]
    return [words] + steps


def lyrics_only_chart(path: Path) -> bool:
    """akordi.txt bez ijednog reda akorada: akorde predlaže model iznad riječi (faza 11)."""
    from tools.tekst_akordi import has_chord_rows

    return path.is_file() and not has_chord_rows(path.read_text(encoding="utf-8"))


def make_commands(rt: Runtime):
    """Komande poslova za način rada. Admin: kao commands_for. Korisnik: jedan Python, modeli iz manifesta,
    parametri akorada iz preuzetog engine fajla; bez pripreme pregleda (to je samo za Elvisa)."""
    if not rt.korisnik:
        return commands_for

    def commands(kind: str, ref: SongRef, root: Path) -> list[tuple[str, list[str]]]:
        from desktop.modeli import engine_config

        src = ref.source
        py = str(rt.sep_python())
        split = ("razdvajanje", [py, "-m", "tools.razdvoji", ref.folder, "--training", str(src.training),
                                 "--work", str(src.work), "--models", str(rt.models), "--progress"])
        if kind == "priprema":
            raise ValueError("Pregled akorada nije dio korisničke verzije")
        if kind in ("vokali", "klavir"):
            raise ValueError("Glavni i prateći vokal i SW klavir nisu dio korisničke verzije")
        if kind == "rijeci":
            raise ValueError("Poravnanje teksta nije dio korisničke verzije")
        if kind not in ("razdvajanje", "analiza"):
            raise ValueError(f"Nepoznata vrsta posla: {kind}")
        cfg = engine_config(rt.models)
        if cfg is None:
            raise NeedModels("Prvo preuzmi modele za analizu")
        if kind == "razdvajanje":
            return [split]
        chords = ("akordi", [py, "-m", "engine", "analyze-stems", str(ref.work_dir / STEMS), "--config", str(cfg)])
        guitar = _guitar(py, ref, ("--config", str(cfg)))
        return ([] if stems_ready(ref.work_dir) else [split]) + guitar + [chords]

    return commands


def cleanup_unfinished(work_dir: Path) -> None:
    """Folderi koraka s oznakom .nedovrseno (prekinut posao) se brišu."""
    dirs = [d for d in (Path(work_dir) / "sep").glob("*") if d.is_dir()] + [Path(work_dir) / STEMS]
    for d in dirs:
        if (d / MARKER).exists():
            shutil.rmtree(d, ignore_errors=True)


_ids = itertools.count(1)


@dataclass
class Job:
    song_id: str
    kind: str
    commands: list[tuple[str, list[str]]]
    work_dir: Path
    id: str = field(default_factory=lambda: f"p{next(_ids)}")
    state: str = "ceka"  # ceka | radi | gotovo | greska | otkazano
    command: str | None = None
    step: str | None = None
    progress: float = 0.0
    error: str | None = None
    proc: subprocess.Popen | None = field(default=None, repr=False)
    cancelled: bool = False

    @property
    def lane(self) -> str:
        return LANE[self.kind]

    @property
    def steps(self) -> list[str]:
        return [name for name, _ in self.commands]

    def to_dict(self) -> dict:
        return {"id": self.id, "song_id": self.song_id, "kind": self.kind, "lane": self.lane, "steps": self.steps,
                "state": self.state, "command": self.command, "step": self.step, "progress": self.progress,
                "error": self.error}


class JobQueue:
    def __init__(self, root: Path, commands=commands_for, popen=subprocess.Popen, path_dirs=()):
        self.root, self.commands, self.popen = Path(root), commands, popen
        self.path_dirs = tuple(str(p) for p in path_dirs)  # npr. ffmpeg iz instalacije
        self.jobs: list[Job] = []
        self.waiting = {lane: deque() for lane in ("teski", "laki")}
        self.cond = threading.Condition()
        self.closed = False
        self.workers = [threading.Thread(target=self._worker, args=(lane,), daemon=True) for lane in self.waiting]
        for w in self.workers:
            w.start()

    def submit(self, kind: str, ref: SongRef) -> Job:
        if kind not in KINDS:
            raise ValueError(f"Nepoznata vrsta posla: {kind}")
        with self.cond:
            for j in self.jobs:
                if j.song_id == ref.id and j.kind == kind and j.state in ("ceka", "radi"):
                    return j
            job = Job(ref.id, kind, self.commands(kind, ref, self.root), ref.work_dir)
            self.jobs.append(job)
            self.waiting[job.lane].append(job)
            self.cond.notify_all()
            return job

    def submit_system(self, kind: str, commands: list[tuple[str, list[str]]], work_dir: Path) -> Job:
        """Posao programa (preuzimanje modela ili nove verzije); ID „sistem:<vrsta>“, jedan u isto vrijeme."""
        if kind not in SYSTEM_KINDS:
            raise ValueError(f"Nepoznata vrsta posla: {kind}")
        key = f"sistem:{kind}"
        with self.cond:
            for j in self.jobs:
                if j.song_id == key and j.state in ("ceka", "radi"):
                    return j
            job = Job(key, kind, commands, Path(work_dir))
            self.jobs.append(job)
            self.waiting[job.lane].append(job)
            self.cond.notify_all()
            return job

    def get(self, job_id: str) -> Job:
        for j in self.jobs:
            if j.id == job_id:
                return j
        raise KeyError(job_id)

    def list(self) -> list[Job]:
        return list(self.jobs)

    def for_song(self, song_id: str) -> Job | None:
        mine = [j for j in self.jobs if j.song_id == song_id]
        active = [j for j in mine if j.state in ("ceka", "radi")]
        return (active or mine or [None])[-1]

    def cancel(self, job_id: str) -> Job:
        with self.cond:
            job = self.get(job_id)
            if job.state == "ceka":
                self.waiting[job.lane].remove(job)
                job.state = "otkazano"
                return job
            if job.state != "radi":
                return job
            job.cancelled = True
            proc = job.proc
        if proc is not None:
            kill_tree(proc)
        return job

    def shutdown(self) -> None:
        with self.cond:
            self.closed = True
            running = [j for j in self.jobs if j.state == "radi"]
            for lane in self.waiting.values():
                for j in lane:
                    j.state = "otkazano"
                lane.clear()
            self.cond.notify_all()
        for j in running:
            self.cancel(j.id)
        for w in self.workers:
            w.join(timeout=15)

    # --- rad ---
    def _worker(self, lane: str) -> None:
        while True:
            with self.cond:
                while not self.waiting[lane] and not self.closed:
                    self.cond.wait()
                if self.closed:
                    return
                job = self.waiting[lane].popleft()
                job.state = "radi"
            self._run(job)

    def _run(self, job: Job) -> None:
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
        if self.path_dirs:
            env["PATH"] = os.pathsep.join([*self.path_dirs, env.get("PATH", "")])
        for name, argv in job.commands:
            job.command, job.step, job.progress = name, name, 0.0
            err: list[str] = []
            with self.cond:
                if job.cancelled:
                    break
                # desktop.child prati ovaj proces i gasi posao kad program nestane (zatvoren prozor konzole)
                job.proc = self.popen(watched(argv), cwd=self.root, env={**env, PARENT_ENV: str(os.getpid())},
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      text=True, encoding="utf-8", errors="replace", **popen_kwargs())
            reader = threading.Thread(target=lambda: err.extend(job.proc.stderr), daemon=True)
            reader.start()
            for line in job.proc.stdout:
                self._progress(job, line)
            code = job.proc.wait()
            reader.join(timeout=5)
            if job.cancelled:
                break
            if code != 0 and name in OPTIONAL_STEPS:
                lines = [ln.strip() for ln in err if ln.strip()]
                log.warning("Korak %s nije uspio (%s): %s", name, code, lines[-1] if lines else "bez poruke")
                continue
            if code != 0:
                lines = [ln.strip() for ln in err if ln.strip()]
                job.error = lines[-1] if lines else f"Izlazni kod {code}"
                job.state = "greska"
                job.proc = None
                cleanup_unfinished(job.work_dir)
                return
        job.proc = None
        if job.cancelled:
            cleanup_unfinished(job.work_dir)
            job.state = "otkazano"
        else:
            job.state, job.progress = "gotovo", 1.0

    @staticmethod
    def _progress(job: Job, line: str) -> None:
        line = line.strip()
        if not line.startswith("{"):
            return
        try:
            msg = json.loads(line)
            job.step, job.progress = str(msg["korak"]), float(msg["gotovo"])
        except (ValueError, KeyError, TypeError):
            pass
