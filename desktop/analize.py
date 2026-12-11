"""Sačuvane analize po nivou (admin; spec docs/superpowers/specs/2026-12-11-aktivna-analiza-design.md).

Aktivna analiza je na starom mjestu (work/<pjesma>/stems_model/, analysis.json, note_gitare.json), pa sav ostali kod
radi kao i prije. Svaki urađen nivo ima kopiju u work/<pjesma>/analize/<nivo>/ s analiza.json
    {"nivo", "datum", "model", "fajlovi", "dodaci", "prenesena"}
Unutar analize/ se isti fajlovi dijele hardlinkom; aktivna (top-level) je uvijek prava kopija, jer je alati prepisuju.
Stanje je u work/<pjesma>/aktivna.json {"aktivna", "osnova", "preuzeto"}: osnova je startna analiza za akorde, a
preuzeto kaže koji fajl aktivne nije iz nje nego je ostao iz ranije aktivne (putanja -> nivo).
"""
import hashlib
import json
import os
import shutil
import threading
from datetime import datetime
from pathlib import Path

from desktop.library import MARKER, STEMS

NIVOI_SVI = ("duboka", "srednja", "brza", "korisnicka")  # od najdubljeg
IZLAZI = (STEMS, "analysis.json", "note_gitare.json")
FOLDER = "analize"
AKTIVNA = "aktivna.json"
META = "analiza.json"
INFO = "info.json"


def _read(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write(path: Path, data) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _izlazi(base: Path) -> list[str]:
    """Relativne (posix) putanje izlaza analize u base; nedovršene trake (oznaka) se ne broje."""
    base = Path(base)
    out = [f for f in IZLAZI[1:] if (base / f).is_file()]
    sm = base / STEMS
    if sm.is_dir() and not (sm / MARKER).exists():
        out += [p.relative_to(base).as_posix() for p in sm.rglob("*") if p.is_file()]
    return sorted(out)


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _isti(a: Path, b: Path) -> bool:
    return a.is_file() and b.is_file() and a.stat().st_size == b.stat().st_size and _sha(a) == _sha(b)


def _meta(d: Path) -> dict | None:
    m = _read(Path(d) / META)
    if isinstance(m, dict) and m.get("nivo") == Path(d).name and isinstance(m.get("fajlovi"), list):
        return m
    return None


def sacuvaj(work_dir: Path, nivo: str, model: str, dodaci: list[str] | None = None,
            prenesena: bool = False, izostavi=()) -> dict:
    """Kopija aktivne analize u analize/<nivo>/ (stara kopija istog nivoa se zamijeni).
    izostavi: putanje koje nisu iz ove analize (preuzete iz druge), pa ne ulaze u kopiju."""
    if nivo not in NIVOI_SVI:
        raise ValueError(f"Nepoznat nivo analize: {nivo}")
    work_dir = Path(work_dir)
    root = work_dir / FOLDER
    root.mkdir(exist_ok=True)
    tmp = root / f".{nivo}.novo"
    shutil.rmtree(tmp, ignore_errors=True)
    druge = [d for d in root.iterdir() if d.is_dir() and not d.name.startswith(".") and d.name != nivo]
    fajlovi = [r for r in _izlazi(work_dir) if r not in set(izostavi)]
    for rel in fajlovi:
        src, dst = work_dir / rel, tmp / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        twin = next((d / rel for d in druge if _isti(d / rel, src)), None)
        if twin is not None:
            try:
                os.link(twin, dst)
                continue
            except OSError:
                pass
        shutil.copy2(src, dst)
    meta = {"nivo": nivo, "datum": datetime.now().isoformat(timespec="seconds"), "model": model,
            "fajlovi": fajlovi, "dodaci": list(dodaci or []), "prenesena": bool(prenesena)}
    tmp.mkdir(parents=True, exist_ok=True)
    _write(tmp / META, meta)
    old = root / nivo
    if old.exists():
        shutil.rmtree(old)
    os.replace(tmp, old)
    return meta


def _copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        dst.unlink()  # nikad ne pisati kroz link: prava kopija
    shutil.copy2(src, dst)


def vrati(work_dir: Path, nivo: str) -> dict[str, str]:
    """Sačuvana analiza postaje aktivna. Fajlovi koje ona nema ostaju iz dosadašnje aktivne (vraća se odakle su)."""
    work_dir = Path(work_dir)
    d = work_dir / FOLDER / nivo
    meta = _meta(d) if nivo in NIVOI_SVI else None
    if meta is None:
        raise FileNotFoundError(f"Nema sačuvane analize: {nivo}")
    st = stanje(work_dir)
    prije = st["aktivna"] or "ranija"
    ima = set(meta["fajlovi"])
    preuzeto = {rel: st["preuzeto"].get(rel, prije) for rel in _izlazi(work_dir) if rel not in ima}
    trake = [r for r in meta["fajlovi"] if r.startswith(STEMS + "/")]
    if trake:
        sm = work_dir / STEMS
        sm.mkdir(parents=True, exist_ok=True)
        (sm / MARKER).write_text("", encoding="utf-8")
        info = f"{STEMS}/{INFO}"
        for rel in [r for r in trake if r != info] + [r for r in trake if r == info]:
            _copy(d / rel, work_dir / rel)
        (sm / MARKER).unlink()
    for rel in meta["fajlovi"]:
        if not rel.startswith(STEMS + "/"):
            _copy(d / rel, work_dir / rel)
    postavi(work_dir, aktivna=nivo, preuzeto=preuzeto)
    return preuzeto


def skloni(work_dir: Path) -> None:
    """Briše izlaze aktivne analize (prije novog nivoa: da posao ne naslijedi trake i note druge analize)."""
    work_dir = Path(work_dir)
    shutil.rmtree(work_dir / STEMS, ignore_errors=True)
    for f in IZLAZI[1:]:
        (work_dir / f).unlink(missing_ok=True)


def _aktivna_raw(work_dir: Path) -> dict:
    a = _read(Path(work_dir) / AKTIVNA)
    return a if isinstance(a, dict) else {}


def stanje(work_dir: Path) -> dict:
    work_dir = Path(work_dir)
    a = _aktivna_raw(work_dir)
    analize = [m for n in NIVOI_SVI if (m := _meta(work_dir / FOLDER / n)) is not None]
    nivo = lambda v: v if v in NIVOI_SVI else None  # noqa: E731
    pre = a.get("preuzeto")
    pre = {str(k): str(v) for k, v in pre.items()} if isinstance(pre, dict) else {}
    return {"aktivna": nivo(a.get("aktivna")), "osnova": nivo(a.get("osnova")), "preuzeto": pre, "analize": analize}


def postavi(work_dir: Path, **polja) -> dict:
    work_dir = Path(work_dir)
    a = _aktivna_raw(work_dir)
    a.update(polja)
    work_dir.mkdir(parents=True, exist_ok=True)
    _write(work_dir / AKTIVNA, a)
    return a


def zadana(st: dict) -> str | None:
    """Startna (osnova) kad ima kopiju, inače najdublja urađena."""
    ima = {a.get("nivo") for a in st.get("analize", [])}
    if st.get("osnova") in ima:
        return st["osnova"]
    return next((n for n in NIVOI_SVI if n in ima), None)


def nivo_po_sadrzaju(work_dir: Path) -> str:
    """Nivo stare pjesme (prije čuvanja analiza) po onome što ima."""
    work_dir = Path(work_dir)
    info = _read(work_dir / STEMS / INFO)
    info = info if isinstance(info, dict) else {}
    if info.get("guitar_model") == "becruily" or info.get("vokali") or info.get("klavir") == "sw":
        return "duboka"
    if (work_dir / "note_gitare.json").is_file():
        return "srednja"
    return "brza"


_BRAVE: dict[str, threading.RLock] = {}
_BRAVE_STRAZA = threading.Lock()


def zakljucaj(work_dir: Path) -> threading.RLock:
    """Brava pjesme: kuke posla, promjena aktivne ili startne i čitanje playera ne miješaju fajlove iste pjesme."""
    key = os.path.normcase(os.path.abspath(work_dir))
    with _BRAVE_STRAZA:
        return _BRAVE.setdefault(key, threading.RLock())


def prenesi(work_dir: Path, ima_nacrt: bool, model: str) -> bool:
    """Stara pjesma: postojeća analiza (s akordima) postaje prva sačuvana (jednom). Vraća da li je nešto preneseno.
    Prvi posao na pjesmi napravi folder analiza, pa se poslije ništa ne prenosi (njegov rezultat čuva kuka)."""
    work_dir = Path(work_dir)
    if (work_dir / FOLDER).exists() or not (work_dir / "analysis.json").is_file() or not _izlazi(work_dir):
        return False
    nivo = nivo_po_sadrzaju(work_dir)
    sacuvaj(work_dir, nivo, model, prenesena=True)
    postavi(work_dir, aktivna=nivo, osnova=nivo if ima_nacrt else None, preuzeto={})
    return True


# --- kuke posla (admin): JobQueue(kuke=Kuke(...)) ---
DODACI = ("vokali", "klavir", "gitare", "becruily")  # dugmad u playeru: dopunjavaju aktivnu analizu
PRIPREMA = ("priprema", "tekst")  # poslovi poslije kojih aktivna postaje startna (osnova), ako je još nema


def model_verzija(root: Path) -> str:
    """Zadnja verzija modela (engine/verzije/vN.json), npr. „v4“."""
    from tools.objavi_modele import latest_engine

    return latest_engine(Path(root) / "engine" / "verzije").stem


def _vrati_s_preuzetim(work_dir: Path, nivo: str, preuzeto: dict) -> None:
    """Vrati nivo, a prije njega analize iz kojih su bili preuzeti fajlovi (da ih aktivna opet ima)."""
    ima = {a["nivo"] for a in stanje(work_dir)["analize"]}
    for src in sorted(set(preuzeto.values())):
        if src != nivo and src in ima:
            vrati(work_dir, src)
    vrati(work_dir, nivo)


def popravi(work_dir: Path) -> bool:
    """Aktivna je pokvarena (prekinuto vraćanje: oznaka .nedovrseno, ili fali njen fajl), a kopija postoji: vrati je."""
    work_dir = Path(work_dir)
    st = stanje(work_dir)
    meta = next((a for a in st["analize"] if a["nivo"] == st["aktivna"]), None)
    if meta is None:
        return False
    fali = any(not (work_dir / rel).is_file() for rel in meta.get("fajlovi", []))
    if not fali and not (work_dir / STEMS / MARKER).exists():
        return False
    skloni(work_dir)
    _vrati_s_preuzetim(work_dir, st["aktivna"], st["preuzeto"])
    return True


class Kuke:
    """pocetak: stara pjesma se prenese; analiza sklanja aktivnu. kraj: analiza se sačuva i vrati se zadana;
    dodatak dopuni aktivnu; priprema postavi startnu; greška ili otkaz vrati aktivnu."""

    def __init__(self, model: str, ima_nacrt):
        self.model, self.ima_nacrt = model, ima_nacrt  # ima_nacrt(job) -> bool: pjesma ima ground_truth

    def pocetak(self, job) -> None:
        w = Path(job.work_dir)
        with zakljucaj(w):
            prenesi(w, ima_nacrt=bool(self.ima_nacrt(job)), model=self.model)
            (w / FOLDER).mkdir(parents=True, exist_ok=True)  # ono što posao napravi čuva kraj, ne prenos u playeru
            if job.kind == "analiza":
                skloni(w)

    def kraj(self, job) -> None:
        w = Path(job.work_dir)
        with zakljucaj(w):
            self._kraj(job, w)

    def _kraj(self, job, w: Path) -> None:
        st = stanje(w)
        if job.kind == "analiza":
            if job.state == "gotovo":
                nivo = job.nivo or "srednja"
                sacuvaj(w, nivo, self.model)
                st = stanje(w)
                z = zadana(st)
                if z == nivo:
                    postavi(w, aktivna=nivo, preuzeto={})
                else:
                    skloni(w)
                    _vrati_s_preuzetim(w, z, st["preuzeto"] if st["aktivna"] == z else {})
            elif st["aktivna"] and any(a["nivo"] == st["aktivna"] for a in st["analize"]):
                skloni(w)
                _vrati_s_preuzetim(w, st["aktivna"], st["preuzeto"])
            return
        if job.state != "gotovo":
            popravi(w)  # npr. pala traka dodatka: cleanup_unfinished je obrisao stems_model aktivne
            return
        if not st["aktivna"]:
            return
        if job.kind in DODACI:
            meta = next((a for a in st["analize"] if a["nivo"] == st["aktivna"]), None)
            if meta is None:
                return
            novo = {rel for rel in st["preuzeto"] if _mtime(w / rel) >= job.pocetak}
            ostalo = {k: v for k, v in st["preuzeto"].items() if k not in novo}
            dodaci = list(dict.fromkeys([*meta.get("dodaci", []), job.kind]))
            sacuvaj(w, st["aktivna"], meta.get("model") or self.model, dodaci=dodaci,
                    prenesena=bool(meta.get("prenesena")), izostavi=ostalo)
            postavi(w, preuzeto=ostalo)
        elif job.kind in PRIPREMA and st["osnova"] is None:
            postavi(w, osnova=st["aktivna"])


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0
