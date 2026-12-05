"""Provjereni akordi (ground truth): prijedlog iz poravnanja i spremanje.

training/<pjesma>/audio.mp3 + akordi.txt  ->  ground_truth/<pjesma>.json
U ground truth nikad ne ide tekst pjesme (autorska prava); tekst služi samo stranici za pregled.
"""
import copy
import json
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from engine.align import align_chart, transpose_label
from engine.beats import track_beats
from engine.chart import Chart, read_chart
from engine.chords import beat_bass, beat_loudness, beat_sync, compute_chroma, recognize_chords
from engine.config import AnalysisConfig
from engine.evaluate import is_chord_label
from engine.jsonio import read_json
from engine.pipeline import analyze_song
from engine.stems import REQUIRED, load_stems

AUDIO_NAMES = ("audio.mp3", "audio.wav")
COVERAGE_RATIO = 0.75   # tekst s manje akorada od ovog udjela promjena u snimku vjerovatno nema sva ponavljanja
MIN_CHANGE_SEC = 0.5    # kraći prepoznati akordi su bljeskovi, ne promjene


@dataclass
class Paths:
    training: Path
    work: Path
    gt: Path


def song_paths(song: str, p: Paths) -> tuple[Path, Path, Path]:
    folder = Path(p.training) / song
    audio = next((folder / n for n in AUDIO_NAMES if (folder / n).exists()), None)
    if audio is None:
        audio = next(iter(sorted(folder.glob("*.mp3")) + sorted(folder.glob("*.wav"))), None)
    if audio is None:
        raise FileNotFoundError(f"Nema audio fajla (mp3 ili wav) u {folder}")
    chart = folder / "akordi.txt"
    if not chart.exists():
        raise FileNotFoundError(f"Nema {chart}")
    return audio, chart, Path(p.gt) / f"{song}.json"


def chart_lines(chart: Chart, transpose: int) -> list[dict]:
    """Tekst po dijelovima za stranicu, s akordima pomjerenim u tonalitet snimka."""
    return [{"name": sec.name,
             "lines": [{"chords": [[col, transpose_label(lab, transpose)] for col, lab in ln.chords], "lyric": ln.lyric}
                       for ln in sec.lines]}
            for sec in chart.sections]


def sections_from_chords(chords: list[dict], names: list[str]) -> list[dict]:
    """Dijelovi pjesme iz akorada: svaki akord nosi indeks dijela (sec), X nema dio (-1)."""
    out: list[dict] = []
    for c in chords:
        sec = c.get("sec", -1)
        if sec is None or sec < 0:
            continue
        if out and out[-1]["sec"] == sec:
            out[-1]["e"] = c["e"]
        else:
            out.append({"name": names[sec], "s": c["s"], "e": c["e"], "sec": sec})
    return [{"name": o["name"], "s": round(float(o["s"]), 3), "e": round(float(o["e"]), 3)} for o in out]


def _attach_sections(chords: list[dict], chart: Chart) -> None:
    """Akordi bez X idu redom kao u tekstu; tako svaki dobija svoj dio."""
    real = [c for c in chords if c["c"] != "X"]
    if len(real) != len(chart.chords):
        for c in chords:
            c.setdefault("sec", -1)
        return
    for c in chords:
        c["sec"] = -1
    for c, cc in zip(real, chart.chords):
        c["sec"] = cc.section


def coverage_warning(n_chart: int, recognized: list[dict]) -> str | None:
    """Upozorenje kad tekst ima znatno manje akorada nego što se promjena čuje u snimku."""
    changes: list[str] = []
    for c in recognized:
        if c["e"] - c["s"] < MIN_CHANGE_SEC or c["c"] in ("N", "X"):
            continue
        if not changes or changes[-1] != c["c"]:
            changes.append(c["c"])
    if n_chart >= COVERAGE_RATIO * len(changes):
        return None
    return (f"Tekst ima {n_chart} akorada, a u snimku se čuje oko {len(changes)} promjena akorada. "
            "Vjerovatno fale ponavljanja (refren, strofa, instrumental); dopiši ih u akordi.txt pa „Učitaj tekst ponovo“.")


def build_candidate(song: str, p: Paths, cfg: AnalysisConfig) -> dict:
    audio, chart_path, _ = song_paths(song, p)
    chart = read_chart(chart_path)
    work = Path(p.work) / song
    stems = work / "stems"
    if not all((stems / f"{n}.wav").exists() for n in REQUIRED):
        analyze_song(audio, work, cfg)
    st = load_stems(stems, cfg.sr)
    beats = track_beats(st.mix, cfg.sr, cfg.hop, cfg.beats)
    chroma, bchroma = compute_chroma(st, cfg.hop, cfg.chords)
    C, B, times = beat_sync(chroma, bchroma, beats, st.duration)
    res = align_chart(chart, C, B, times, cfg.chords, beat_loudness(st, cfg.hop, beats),
                      beat_bass(st, cfg.hop, beats))
    cover = coverage_warning(len(chart.chords), recognize_chords(chroma, bchroma, beats, st.duration, cfg.chords))
    if cover:
        res.warnings.insert(0, cover)
    chords = [{"c": c["c"], "s": c["s"], "e": c["e"], "flag": c["flag"], "confirmed": False,
               "sec": chart.chords[c["src"]].section if c["src"] >= 0 else -1} for c in res.chords]
    return {
        "song": song,
        "source": "tekst",
        "transpose": res.transpose,
        "reviewed": False,
        "chords": chords,
        "sections": res.sections,
        "beat_grid": [round(float(t), 3) for t in beats.times],
        "align": {"score_margin": res.score_margin, "flagged": sum(c["flag"] for c in chords)},
        "warnings": res.warnings,
        "lines": chart_lines(chart, res.transpose),
    }


def reload_chart(old: dict | None, song: str, p: Paths, cfg: AnalysisConfig) -> tuple[dict, bool]:
    """Ponovo pročita akordi.txt. Ako su akordi isti kao u trenutnoj verziji (promijenjen samo tekst
    pjesme ili nazivi dijelova), vremena i potvrde ostaju; inače se poravna iznova. Vraća (podaci, zadržano)."""
    _, chart_path, _ = song_paths(song, p)
    chart = read_chart(chart_path)
    if old and old.get("chords"):
        t = old.get("transpose", 0)
        want = [(transpose_label(c.label, t % 12), c.section) for c in chart.chords]
        have = [(c["c"], c.get("sec", -1)) for c in old["chords"] if c["c"] != "X"]
        same = [w for w, _ in want] == [h for h, _ in have]
        deleted = len(want) - len(have) == old.get("deleted", 0) > 0 and _subsequence(have, want)
        if same or deleted:  # isti akordi, ili su tačno toliko izbrisani na stranici
            data = copy.deepcopy(old)
            if same:
                _attach_sections(data["chords"], chart)
                data["deleted"] = 0  # izbrisani su sad izbačeni i iz akordi.txt
            data["lines"] = chart_lines(chart, t)
            return data, True
    return build_candidate(song, p, cfg), False


def _subsequence(have: list, want: list) -> bool:
    it = iter(want)
    return all(any(h == w for w in it) for h in have)


def load_draft(song: str, p: Paths) -> dict | None:
    _, chart_path, gt_path = song_paths(song, p)
    if not gt_path.exists():
        return None
    data = read_json(gt_path)
    pending = set(data.get("pending", []))
    data["chords"] = [{**c, "flag": i in pending, "confirmed": i not in pending} for i, c in enumerate(data["chords"])]
    data.setdefault("warnings", [])
    chart = read_chart(chart_path)
    secs = data.pop("secs", None)
    real = sum(c["c"] != "X" for c in data["chords"])
    if real != len(chart.chords) and secs and len(secs) == len(data["chords"]):
        for c, sec in zip(data["chords"], secs):  # akordi izbrisani na stranici: dijelovi iz nacrta
            c["sec"] = sec
    else:
        _attach_sections(data["chords"], chart)
    data["lines"] = chart_lines(chart, data.get("transpose", 0))
    return data


def _sections_for_save(data: dict) -> list[dict]:
    if data.get("lines") and any(c.get("sec", -1) >= 0 for c in data["chords"]):
        return sections_from_chords(data["chords"], [sec["name"] for sec in data["lines"]])
    return data.get("sections", [])


def check_chords(chords: list[dict]) -> None:
    """Akordi idu redom, bez rupa i preklapanja, s poznatim oznakama; inače greška prije upisa."""
    if not chords:
        raise ValueError("Nema nijednog akorda")
    prev_e = None
    for i, c in enumerate(chords, start=1):
        lab, s, e = c.get("c"), c.get("s"), c.get("e")
        if not isinstance(lab, str) or not is_chord_label(lab):
            raise ValueError(f"Akord {i}: nepoznata oznaka {lab!r}")
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (s, e)) or not 0 <= s < e:
            raise ValueError(f"Akord {i} ({lab}): neispravno vrijeme {s!r}–{e!r}")
        if prev_e is not None and abs(s - prev_e) > 1e-3:
            raise ValueError(f"Akord {i} ({lab}): počinje u {s} a prethodni završava u {prev_e}")
        prev_e = e


def save_ground_truth(data: dict, p: Paths, *, confirm: bool) -> Path:
    check_chords(data.get("chords") or [])
    pending = [i for i, c in enumerate(data["chords"]) if c.get("flag") and not c.get("confirmed")]
    if confirm and pending:
        raise ValueError(f"Ostalo je {len(pending)} nepotvrđenih akorada; potvrdi ih prije potvrde pjesme")
    out = {
        "song": data["song"],
        "source": data.get("source", "tekst"),
        "transpose": data.get("transpose", 0),
        "reviewed": bool(confirm),
        "chords": [{"c": c["c"], "s": round(float(c["s"]), 3), "e": round(float(c["e"]), 3)} for c in data["chords"]],
        "sections": _sections_for_save(data),
        "beat_grid": data.get("beat_grid", []),
        "align": data.get("align", {}),
    }
    if not confirm:
        out["pending"] = pending
        out["secs"] = [c.get("sec", -1) for c in data["chords"]]  # samo nacrt: dio teksta za svaki akord
        out["deleted"] = int(data.get("deleted", 0))              # koliko je akorada iz teksta izbrisano
    gt_dir = Path(p.gt)
    gt_dir.mkdir(parents=True, exist_ok=True)
    path = gt_dir / f"{data['song']}.json"
    if path.exists():
        archive = gt_dir / ".arhiva"
        archive.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = archive / f"{data['song']}-{stamp}.json"
        n = 2
        while target.exists():
            target = archive / f"{data['song']}-{stamp}-{n}.json"
            n += 1
        shutil.copy2(path, target)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
