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
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from desktop.child import PARENT_ENV
from desktop.envs import kill_tree, popen_kwargs, venv_python, watched
from desktop.library import MARKER, STEMS, SongRef, stems_ready
from desktop.runtime import NeedModels, Runtime
from desktop.trajanja import Brzine, duzina_pjesme
from tools.poravnaj_tekst import STEM_DIRS

KINDS = ("razdvajanje", "analiza", "priprema", "vokali", "klavir", "rijeci", "gitare", "becruily", "tekst")  # vokali … tekst: admin
SYSTEM_KINDS = ("modeli", "program")  # preuzimanja korisničke verzije, nisu vezana za pjesmu
# modeli u teškoj traci: ne mijenjaju se dok razdvajanje ili analiza koriste stare fajlove
LANE = {"razdvajanje": "teski", "analiza": "teski", "vokali": "teski", "klavir": "teski", "priprema": "laki", "rijeci": "teski",
        "gitare": "teski", "becruily": "teski", "tekst": "teski",
        "modeli": "teski", "program": "laki"}
# korak koji smije pasti: greška ide u log, a posao nastavlja (stereo i note gitare su dodatak, akordi su glavni)
OPTIONAL_STEPS = {"stereo", "gitara"}
# nivoi analize (admin, spec 2026-12-11-nivoi-analize): sastav je fiksan, nivo se pretvara u korake ovdje
NIVOI = ("brza", "srednja", "duboka", "korisnicka")  # korisnicka: isto što dobija korisnik (2026-12-11)
ZADANI_NIVO = "srednja"
# korak posla analize → faza na kartici pjesme
FAZA = {"razdvajanje": "razdvajanje", "karaoke": "vokali", "klavir_sw": "klavir", "stereo": "gitare", "gitara": "gitare",
        "akordi": "akordi", "rijeci": "tekst", "priprema": "tekst", "trake": "tekst"}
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


def commands_for(kind: str, ref: SongRef, root: Path, nivo: str | None = None) -> list[tuple[str, list[str]]]:
    """nivo važi samo za „analiza“ (None = zadani nivo); ostale vrste ga ignorišu."""
    src = ref.source
    if kind == "rijeci":  # Poravnaj s vokalom iz pogleda Uz pjesmu (tekst.txt), uvijek iznova
        return [("rijeci", [str(venv_python(root, ".venv-tekst")), "-m", "tools.poravnaj_tekst", ref.folder,
                            "--training", str(src.training), "--work", str(src.work), "--tekst", "--ponovo", "--progress"])]
    if kind == "priprema":
        return _priprema(ref, root)
    if kind == "tekst":  # „Dodaj tekst“ (spec 2026-12-11-dodaj-tekst): vremena riječi, pa akordi iznad riječi
        if not lyrics_only_chart(ref.dir / "akordi.txt"):
            raise ValueError("Pjesma nema zalijepljen tekst bez akorada")
        return _priprema(ref, root)
    # .venv-sep se traži tek za poslove koji razdvajaju trake (priprema i rijeci ga ne koriste)
    split = ("razdvajanje", [str(venv_python(root, ".venv-sep")), "-m", "tools.razdvoji", ref.folder,
                             "--training", str(src.training), "--work", str(src.work), "--progress"])
    if kind == "razdvajanje":
        return [split]
    if kind == "analiza":
        return _analiza(ref, root, split, ZADANI_NIVO if nivo is None else nivo)
    if kind == "gitare":  # dugme „Dodaj note gitara“ u playeru
        return _gitare(ref, split[1][0]) + [_chords(ref)]
    if kind == "becruily":  # dugme „Becruily gitara“ poslije Brze ili Srednje: nova gitara, pa note (ako su bile) i akordi
        notes = _gitare(ref, split[1][0]) if (ref.work_dir / "note_gitare.json").is_file() else []
        return [split] + notes + [_chords(ref)]
    if kind in ("vokali", "klavir"):
        step = {"vokali": "karaoke", "klavir": "klavir"}[kind]
        extra = ("karaoke" if kind == "vokali" else "klavir_sw",
                 split[1][:-1] + ["--samo", step, "--progress"])
        # glavni vokal mijenja sloj Vokal, pa analiza ide ponovo; klavir ne mijenja analizu
        chords = ("akordi", [sys.executable, "-m", "engine", "analyze-stems", str(ref.work_dir / STEMS)])
        return [extra, chords] if kind == "vokali" else [extra]
    raise ValueError(f"Nepoznata vrsta posla: {kind}")


def _chords(ref: SongRef) -> tuple[str, list[str]]:
    """Akordi, tempo i tonalitet (admin): engine javlja pod-korake za karticu pjesme."""
    return ("akordi", [sys.executable, "-m", "engine", "analyze-stems", str(ref.work_dir / STEMS), "--progress"])


def _gitare(ref: SongRef, py: str) -> list[tuple[str, list[str]]]:
    """Admin: stereo gitare (lijevo, desno) prije nota, samo kad se note gitare računaju; korisnik ga nema."""
    src = ref.source
    guitar = _guitar(py, ref)
    stereo = [("stereo", [sys.executable, "-m", "tools.gitare_stereo", ref.folder, "--training", str(src.training),
                          "--work", str(src.work), "--progress"])] if guitar else []
    return stereo + guitar


def _have_models(root: Path, *names: str) -> bool:
    d = Path(root) / ".venv-sep" / "models"  # isti folder kao dugmad za dodatke u playeru
    return all((d / n).is_file() for n in names)


def _analiza(ref: SongRef, root: Path, split: tuple[str, list[str]], nivo: str) -> list[tuple[str, list[str]]]:
    """Koraci analize po nivou: brza (trake bez becruilyja, akordi), srednja (+ note gitara), duboka (sve)."""
    from tools import razdvoji

    if nivo not in NIVOI:
        raise ValueError(f"Nepoznat nivo analize: {nivo}")
    deep = nivo == "duboka"
    # admin kuka prije posla skloni aktivne trake (desktop/analize.py), pa razdvajanje ide uvijek: izlazi modela
    # (Demucs, becruily, karaoke, SW) su u kešu sep/, pa se ponovo samo slaže traka
    base = split[1][:-1]  # bez --progress
    steps = [("razdvajanje", base + ([] if deep else ["--bez-becruily"]) + ["--progress"])]
    if nivo == "korisnicka":  # trake bez becruilyja i akordi s modelom korisnika, bez nota gitara
        from desktop.analize import model_verzija

        cfg = Path(root) / "engine" / "verzije" / f"{model_verzija(root)}.json"
        return steps + [(_chords(ref)[0], _chords(ref)[1][:-1] + ["--config", str(cfg), "--progress"])]
    if deep:
        if _have_models(root, razdvoji.KARAOKE_CKPT, razdvoji.KARAOKE_YAML):
            steps.append(("karaoke", base + ["--samo", "karaoke", "--progress"]))
        if _have_models(root, razdvoji.SW_CKPT, razdvoji.SW_YAML):
            steps.append(("klavir_sw", base + ["--samo", "klavir", "--progress"]))
    if nivo != "brza":
        steps += _gitare(ref, split[1][0])
    steps.append(_chords(ref))
    if deep and lyrics_only_chart(ref.dir / "akordi.txt"):
        steps += _tekst_steps(ref, root)
    return steps


def _tekst_steps(ref: SongRef, root: Path) -> list[tuple[str, list[str]]]:
    """Vremena riječi (Whisper) pa priprema pregleda: nacrt sa samo tekstom dobija akorde iznad riječi (faza 11A)."""
    src = ref.source
    words = ("rijeci", [str(venv_python(root, ".venv-tekst")), "-m", "tools.poravnaj_tekst", ref.folder,
                        "--training", str(src.training), "--work", str(src.work), "--progress"])
    prep = ("priprema", [sys.executable, "-m", "desktop.priprema", ref.folder, "--training", str(src.training),
                         "--work", str(src.work), "--gt", str(src.gt)])
    return [words, prep]


def _priprema(ref: SongRef, root: Path) -> list[tuple[str, list[str]]]:
    """Pripremi pregled: poravnanje akordi.txt sa snimkom; nacrt sa samo tekstom prvo dobija vremena riječi."""
    src = ref.source
    prep = [sys.executable, "-m", "desktop.priprema", ref.folder, "--training", str(src.training),
            "--work", str(src.work), "--gt", str(src.gt)]
    steps = [("priprema", prep)]
    if not lyrics_only_chart(ref.dir / "akordi.txt"):
        return steps
    words = _tekst_steps(ref, root)[0]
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

    def commands(kind: str, ref: SongRef, root: Path, nivo: str | None = None) -> list[tuple[str, list[str]]]:
        from desktop.modeli import engine_config  # nivo: korisnička verzija ga nema, analiza je uvijek ista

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
    nivo: str | None = None
    phases: list[dict] = field(default_factory=list)
    pocetak: float = field(default_factory=time.time)
    korak_pocetak: float | None = None
    pjesma_s: float | None = None

    @property
    def lane(self) -> str:
        return LANE[self.kind]

    @property
    def steps(self) -> list[str]:
        return [name for name, _ in self.commands]

    def to_dict(self) -> dict:
        return {"id": self.id, "song_id": self.song_id, "kind": self.kind, "lane": self.lane, "steps": self.steps,
                "state": self.state, "command": self.command, "step": self.step, "progress": self.progress,
                "error": self.error, "nivo": self.nivo, "phases": self.phases, "pocetak": self.pocetak,
                "korak_pocetak": self.korak_pocetak}


def phases_of(kind: str, steps: list[str]) -> list[dict]:
    """Faze posla: za analizu uzastopni koraci iste faze (FAZA) u jednu; za ostale vrste jedna faza po koraku."""
    out: list[dict] = []
    for name in steps:
        pid = FAZA.get(name, name) if kind == "analiza" else name
        if kind == "analiza" and out and out[-1]["id"] == pid:
            out[-1]["koraci"].append(name)
        else:
            out.append({"id": pid, "koraci": [name], "procjena_s": None, "trajanje_s": None, "stanje": "ceka"})
    return out


def speed_key(step: str, work_dir: Path) -> str:
    """Ključ brzine koraka: razdvajanje s becruilyjem traje oko četiri puta duže pa ima svoju brzinu."""
    if step == "razdvajanje":
        try:
            info = json.loads((Path(work_dir) / STEMS / "info.json").read_text(encoding="utf-8"))
            if info.get("guitar_model") == "becruily":
                return "razdvajanje_becruily"
        except (OSError, ValueError, AttributeError):
            pass
    return step


class JobQueue:
    def __init__(self, root: Path, commands=commands_for, popen=subprocess.Popen, path_dirs=(),
                 brzine: Brzine | None = None, duzina=duzina_pjesme, kuke=None):
        self.root, self.commands, self.popen = Path(root), commands, popen
        self.kuke = kuke  # admin: pocetak(job) prije prvog koraka, kraj(job) poslije konačnog stanja (desktop/analize.py)
        self.brzine, self.duzina = brzine, duzina  # izmjerene brzine koraka i dužina pjesme za procjene
        self.path_dirs = tuple(str(p) for p in path_dirs)  # npr. ffmpeg iz instalacije
        self.jobs: list[Job] = []
        self.waiting = {lane: deque() for lane in ("teski", "laki")}
        self.cond = threading.Condition()
        self.closed = False
        self.workers = [threading.Thread(target=self._worker, args=(lane,), daemon=True) for lane in self.waiting]
        for w in self.workers:
            w.start()

    def submit(self, kind: str, ref: SongRef, nivo: str | None = None) -> Job:
        if kind not in KINDS:
            raise ValueError(f"Nepoznata vrsta posla: {kind}")
        nivo = nivo if kind == "analiza" else None
        with self.cond:
            for j in self.jobs:
                if j.song_id == ref.id and j.kind == kind and j.state in ("ceka", "radi"):
                    return j
            # admin (kuke): jedan posao po pjesmi, jer kuke sklanjaju i vraćaju aktivnu analizu iste pjesme
            drugi = next((j for j in self.jobs if self.kuke is not None and j.song_id == ref.id
                          and j.state in ("ceka", "radi")), None)
            if drugi is not None:
                raise ValueError("Na pjesmi već radi drugi posao; sačekaj da završi")
            cmds = self.commands(kind, ref, self.root) if nivo is None else self.commands(kind, ref, self.root, nivo=nivo)
            job = Job(ref.id, kind, cmds, ref.work_dir, nivo=nivo)
            self._estimate(job, ref)
            self.jobs.append(job)
            self.waiting[job.lane].append(job)
            self.cond.notify_all()
            return job

    def _estimate(self, job: Job, ref: SongRef) -> None:
        job.phases = phases_of(job.kind, job.steps)
        if self.brzine is None:
            return
        job.pjesma_s = self.duzina(ref)
        for ph in job.phases:
            becruily = job.nivo == "duboka" or job.kind == "becruily"
            keys = ["razdvajanje_becruily" if k == "razdvajanje" and becruily else k for k in ph["koraci"]]
            ph["procjena_s"] = self.brzine.procjena(keys, job.pjesma_s)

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
            job.phases = phases_of(kind, job.steps)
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
        if self.kuke is None:
            self._steps(job)
            return
        try:
            self.kuke.pocetak(job)
        except Exception as e:  # noqa: BLE001 - kuka ne smije srušiti radnika; posao je greška, koraci se ne pokreću
            log.warning("Kuka na početku posla %s: %s", job.id, e)
            job.error, job.state = str(e) or type(e).__name__, "greska"
        else:
            self._steps(job)
        try:
            self.kuke.kraj(job)
        except Exception as e:  # noqa: BLE001
            log.exception("Kuka na kraju posla %s: %s", job.id, e)

    def _steps(self, job: Job) -> None:
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
        if self.path_dirs:
            env["PATH"] = os.pathsep.join([*self.path_dirs, env.get("PATH", "")])
        phase_of = [ph for ph in job.phases for _ in ph["koraci"]]
        for i, (name, argv) in enumerate(job.commands):
            job.command, job.step, job.progress = name, name, 0.0
            ph = phase_of[i] if i < len(phase_of) else None
            if ph is not None:
                ph["stanje"] = "radi"
            job.korak_pocetak, t0 = time.time(), time.monotonic()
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
            elapsed = time.monotonic() - t0
            if code != 0 and name in OPTIONAL_STEPS:
                lines = [ln.strip() for ln in err if ln.strip()]
                log.warning("Korak %s nije uspio (%s): %s", name, code, lines[-1] if lines else "bez poruke")
                self._step_done(job, ph, name, elapsed, record=False)
                continue
            if code != 0:
                lines = [ln.strip() for ln in err if ln.strip()]
                job.error = lines[-1] if lines else f"Izlazni kod {code}"
                if ph is not None:
                    ph["stanje"] = "greska"
                job.state = "greska"
                job.proc = None
                cleanup_unfinished(job.work_dir)
                return
            self._step_done(job, ph, name, elapsed, record=True)
        job.proc = None
        if job.cancelled:
            cleanup_unfinished(job.work_dir)
            job.state = "otkazano"
        else:
            job.state, job.progress = "gotovo", 1.0

    def _step_done(self, job: Job, ph: dict | None, name: str, elapsed: float, record: bool) -> None:
        """Uspješan (ili preskočen opcioni) korak: trajanje faze i, samo za uspješan, izmjerena brzina."""
        if ph is not None:
            ph["trajanje_s"] = round((ph["trajanje_s"] or 0) + elapsed, 1)
            if name == ph["koraci"][-1]:
                ph["stanje"] = "gotovo"
        if record and self.brzine is not None and job.pjesma_s:
            try:
                self.brzine.zabiljezi(speed_key(name, job.work_dir), elapsed, job.pjesma_s)
            except OSError as e:  # procjena nije vrijedna rušenja posla
                log.warning("Brzina koraka %s nije zapisana: %s", name, e)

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
