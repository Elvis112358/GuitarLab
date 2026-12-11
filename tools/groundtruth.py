"""Provjereni akordi (ground truth): prijedlog iz poravnanja i spremanje.

training/<pjesma>/audio.mp3 + akordi.txt  ->  ground_truth/<pjesma>.json
U ground truth nikad ne ide tekst pjesme (autorska prava); tekst služi samo stranici za pregled.
"""
import copy
import json
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import soundfile as sf

from engine.align import align_chart, transpose_label
from engine.beats import track_beats
from engine.chart import Chart, ChartError, is_instrumental, parse_chart, read_chart
from engine.chords import beat_bass, beat_loudness, beat_sync, compute_chroma, recognize_chords
from engine.config import AnalysisConfig
from engine.evaluate import is_chord_label
from engine.jsonio import read_json
from engine.pipeline import analyze_song
from engine.vocal import frame_db, instrumental_spans
from tools.chartmerge import describe_changes, merge_chart
from tools.chartprep import placeholder_lines, prepare_for_editing, strip_placeholders
from tools.charttranspose import rewrite_tokens, transpose_text
from tools.sections import move_boundary, set_solo
from engine.stems import REQUIRED, load_stems
from tools.rijeci import RIJECI  # vremena riječi (tools/rijeci.py; piše ih tools/poravnaj_tekst.py)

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
    return [{"name": o["name"], "s": round(float(o["s"]), 3), "e": round(float(o["e"]), 3),
             "instrumental": is_instrumental(o["name"])} for o in out]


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


MODEL_STEMS = "stems_model"  # trake aktivne analize (desktop/library.STEMS)
UNFINISHED = ".nedovrseno"  # desktop/library.MARKER: trake se još pišu


def candidate_stems(work: Path, audio: Path, cfg: AnalysisConfig) -> Path:
    """Trake za nacrt: trake aktivne analize (stems_model) kad su gotove, da startna analiza bude startna tačka;
    inače stare trake (work/stems), koje se prvo naprave (DSP / demucs-onnx) kad ih nema."""
    work = Path(work)
    model = work / MODEL_STEMS
    if (model / "info.json").is_file() and not (model / UNFINISHED).exists() \
            and all((model / f"{n}.wav").exists() for n in REQUIRED):
        return model
    stems = work / "stems"
    if not all((stems / f"{n}.wav").exists() for n in REQUIRED):
        analyze_song(audio, work, cfg)
    return stems


def build_candidate(song: str, p: Paths, cfg: AnalysisConfig) -> dict:
    audio, chart_path, _ = song_paths(song, p)
    chart = read_chart(chart_path)
    work = Path(p.work) / song
    st = load_stems(candidate_stems(work, audio, cfg), cfg.sr)
    beats = track_beats(st.mix, cfg.sr, cfg.hop, cfg.beats)
    chroma, bchroma = compute_chroma(st, cfg.hop, cfg.chords)
    C, B, times = beat_sync(chroma, bchroma, beats, st.duration)
    res = align_chart(chart, C, B, times, cfg.chords, beat_loudness(st, cfg.hop, beats),
                      beat_bass(st, cfg.hop, beats))
    cover = coverage_warning(len(chart.chords), recognize_chords(chroma, bchroma, beats, st.duration, cfg.chords))
    if cover:
        res.warnings.insert(0, cover)
    chords = [{"c": c["c"], "s": c["s"], "e": c["e"], "flag": c["flag"], "conf": c["conf"], "confirmed": False,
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


TEKST = "tekst.txt"      # zalijepljeni tekst bez akorada, prije nego program upiše akorde u akordi.txt
MODEL_WARNING = ("Akorde je predložio model iz teksta bez akorada: provjeri ih (Poslušaj, dupli klik za ispravku) "
                 "prije potvrde.")


def lyrics_only(song: str, p: Paths) -> bool:
    """akordi.txt bez ijednog reda akorada ili taktova: samo zalijepljen tekst."""
    from tools.tekst_akordi import has_chord_rows

    _, chart_path, _ = song_paths(song, p)
    return not has_chord_rows(chart_path.read_text(encoding="utf-8"))


def chords_from_lyrics(song: str, p: Paths, cfg: AnalysisConfig) -> dict:
    """Tekst bez akorada -> akordi.txt s akordima modela iznad riječi (spec faze 11).

    Treba work/<pjesma>/rijeci.json za isti tekst. Zalijepljeni tekst ostaje u tekst.txt, a stari akordi.txt
    ide u .arhiva. Vraća sažetak (nesigurni stihovi, instrumentali) za upozorenja kandidata.
    """
    from tools.rijeci import ucitaj
    from tools.tekst_akordi import place_chords
    from tools.tekst_pjesme import lyrics_sha, read_lyrics

    audio, chart_path, _ = song_paths(song, p)
    original = chart_path.read_text(encoding="utf-8")
    lyrics = read_lyrics(original)
    if not lyrics.lines:
        raise ValueError("akordi.txt nema nijednog stiha")
    work = Path(p.work) / song
    words = ucitaj(work, lyrics_sha(lyrics))  # oštećena vremena popravi iz arhive i ostavi poruku za player
    if words is None:
        raise FileNotFoundError("Nema vremena riječi (rijeci.json): pokreni Pripremi pregled ponovo")
    if words.get("tekst_sha") != lyrics_sha(lyrics):
        raise ValueError("Vremena riječi su za drugi tekst: pokreni Pripremi pregled ponovo")
    st = load_stems(candidate_stems(work, audio, cfg), cfg.sr)
    beats = track_beats(st.mix, cfg.sr, cfg.hop, cfg.beats)
    chroma, bchroma = compute_chroma(st, cfg.hop, cfg.chords)
    recognized = recognize_chords(chroma, bchroma, beats, st.duration, cfg.chords)
    placed = place_chords(lyrics, words["words"], recognized, list(beats.times), st.duration)
    parse_chart(placed.text)  # izlaz mora biti ispravan akordi.txt prije nego što se išta upiše
    (chart_path.parent / TEKST).write_text(original, encoding="utf-8")
    _archive(chart_path, "akordi")
    chart_path.write_text(placed.text, encoding="utf-8")
    return {"nesigurni": [lyrics.lines[i] for i in placed.unsure], "instrumentala": len(placed.instrumental)}


def build_candidate_any(song: str, p: Paths, cfg: AnalysisConfig) -> dict:
    """Kandidat za pregled: akordi iz teksta kao do sada, a za tekst bez akorada prvo akordi modela iznad riječi."""
    if not lyrics_only(song, p):
        return build_candidate(song, p, cfg)
    info = chords_from_lyrics(song, p, cfg)
    data = build_candidate(song, p, cfg)
    data["source"] = "model"
    warn = [MODEL_WARNING]
    if info["nesigurni"]:
        warn.append("Ovi stihovi nisu nađeni u snimku i nemaju akorde; poslušaj gdje se pjevaju: "
                    + " / ".join(info["nesigurni"]))
    data["warnings"] = warn + data["warnings"]
    return data


MAX_CHART_TEXT = 200_000  # znakova; akordi.txt je par KB


def _matched(have: list, want: list) -> list[int] | None:
    """Indeksi u want koje redom pokriva have (pohlepno), ili None ako have nije podniz."""
    out, j = [], 0
    for h in have:
        while j < len(want) and want[j] != h:
            j += 1
        if j == len(want):
            return None
        out.append(j)
        j += 1
    return out


def chart_text_for_page(text: str, old: dict | None) -> str:
    """Tekst akordi.txt kakav je na stranici: bez akorada izbrisanih na traci (njihovi tokeni postanu razmaci).

    Briše samo kad je razlika tačno broj izbrisanih na stranici, da akord dodan u fajl ne nestane."""
    if not old or not old.get("deleted"):
        return text
    chart = parse_chart(text)
    t = old.get("transpose", 0)
    want = [transpose_label(c.label, t % 12) for c in chart.chords]
    have = [c["c"] for c in old["chords"] if c["c"] != "X"]
    keep = _matched(have, want)
    if keep is None or len(want) - len(have) != old["deleted"]:
        return text
    lines = text.lstrip("﻿").split("\n")  # "\r" ostaje na kraju reda, kolone se ne mijenjaju
    for k in sorted(set(range(len(want))) - set(keep)):
        cc = chart.chords[k]
        for lineno, col in cc.tokens:
            ln = lines[lineno - 1]
            tok = re.match(r"\S+", ln[col:]).group()
            lines[lineno - 1] = ln[:col] + " " * len(tok) + ln[col + len(tok):]
    return "\n".join(lines)


def _merged(old: dict, chart: Chart) -> tuple[dict, dict]:
    data = copy.deepcopy(old)
    data["chords"], summary = merge_chart(old, chart)
    data["lines"] = chart_lines(chart, data.get("transpose", 0))
    return data, summary


def reload_chart(old: dict | None, song: str, p: Paths, cfg: AnalysisConfig) -> tuple[dict, dict | None]:
    """Ponovo pročita akordi.txt i spoji ga s trakom (tools/chartmerge.py): vremena i potvrde ostaju gdje
    se akordi nisu mijenjali. Ako nijedan akord nije zadržan, poravna iznova. Vraća (podaci, sažetak ili None)."""
    _, chart_path, _ = song_paths(song, p)
    chart = read_chart(chart_path)
    if old and old.get("chords"):
        text = chart_text_for_page(chart_path.read_text(encoding="utf-8-sig"), old)
        data, summary = _merged(old, parse_chart(text))
        if summary["zadrzano"]:
            return data, summary
    return build_candidate(song, p, cfg), None


def editor_text(old: dict | None, song: str, p: Paths) -> str:
    """Tekst za editor na stranici: akordi.txt bez akorada izbrisanih na traci, s mjestima za stihove i akorde."""
    _, chart_path, _ = song_paths(song, p)
    return prepare_for_editing(chart_text_for_page(chart_path.read_text(encoding="utf-8-sig"), old))


def _synced_text(old: dict, song: str, p: Paths) -> str:
    """Tekst za editor, ali samo kad mu niz akorada odgovara traci (inače indeksi dijelova i akorada ne važe)."""
    text = editor_text(old, song, p)
    t = old.get("transpose", 0) % 12
    want = [transpose_label(c.label, t) for c in parse_chart(text).chords]
    have = [c["c"] for c in old["chords"] if c["c"] != "X"]
    if want != have:
        raise ValueError("Tekst i traka nisu usklađeni: otvori „Uredi tekst i akorde“ i klikni Primijeni")
    return text


def solo_proposal(old: dict, song: str, p: Paths, sec: int, solo: bool) -> tuple[str, dict]:
    """Prijedlog teksta za editor: dio `sec` označen kao solo (ili bez oznake), stihovi pomjereni."""
    return set_solo(_synced_text(old, song, p), int(sec), bool(solo))


def boundary_proposal(old: dict, song: str, p: Paths, sec: int, k: int) -> tuple[str, dict]:
    """Prijedlog teksta za editor: dio `sec` počinje od k-tog akorda trake (bez X)."""
    return move_boundary(_synced_text(old, song, p), int(sec), int(k))


_VOCAL_CACHE: dict = {}


def vocal_suggestions(old: dict, song: str, p: Paths, cfg: AnalysisConfig) -> list[int]:
    """Dijelovi (indeksi) u kojima vokalna traka skoro ne pjeva, a nisu već instrumentalni po nazivu."""
    path = Path(p.work) / song / "stems" / "vocals.wav"
    if not path.exists():
        return []
    key = (str(path), path.stat().st_mtime_ns, cfg.vocal.hop)
    if key not in _VOCAL_CACHE:
        _VOCAL_CACHE.clear()
        y, sr = sf.read(str(path), always_2d=True)
        _VOCAL_CACHE[key] = frame_db(y, sr, cfg.vocal.hop)
    db, times = _VOCAL_CACHE[key]
    spans: dict[int, list[float]] = {}
    for c in old["chords"]:
        sec = c.get("sec", -1)
        if sec is None or sec < 0:
            continue
        spans.setdefault(sec, [c["s"], c["e"]])[1] = c["e"]
    names = [s.get("name") for s in old.get("lines", [])]
    secs = [k for k in sorted(spans) if not is_instrumental(names[k] if k < len(names) else None)]
    flags = instrumental_spans(db, times, [tuple(spans[k]) for k in secs], cfg.vocal)
    return [k for k, f in zip(secs, flags) if f]


_LINE = re.compile(r"red (\d+)")


def check_chart_text(text: str, old: dict) -> dict:
    """Provjera dok se kuca, bez upisa: greška s redom, ili izmjene akorada na traci i nepopunjena mjesta."""
    if len(text) > MAX_CHART_TEXT:
        raise ValueError("Tekst je prevelik")
    try:
        chart = parse_chart(text)
    except ChartError as e:
        m = _LINE.search(str(e))
        return {"error": str(e), "line": int(m.group(1)) if m else None}
    return {"changes": describe_changes(old, chart), "empty": placeholder_lines(text)}


def archive_file(path: Path, prefix: str) -> None:
    _archive(path, prefix)


def _archive(path: Path, prefix: str) -> None:
    """Kopija fajla u .arhiva pored njega (<prefix>-<vrijeme>), prije nego se prepiše."""
    if not path.exists():
        return
    archive = path.parent / ".arhiva"
    archive.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target, n = archive / f"{prefix}-{stamp}{path.suffix}", 2
    while target.exists():
        target, n = archive / f"{prefix}-{stamp}-{n}{path.suffix}", n + 1
    shutil.copy2(path, target)


def apply_chart_text(text: str, old: dict, song: str, p: Paths, cfg: AnalysisConfig) -> tuple[dict, dict | None]:
    """Tekst iz editora na stranici: provjeri, sačuvaj staru verziju u .arhiva, upiši akordi.txt i spoji s trakom."""
    if len(text) > MAX_CHART_TEXT:
        raise ValueError("Tekst je prevelik")
    parse_chart(text)  # ChartError s brojem reda kako ga vidi editor; fajl se ne dira
    text = strip_placeholders(text)  # neiskorištena mjesta „…“ i „-“ ne idu u fajl
    chart = parse_chart(text)
    _, chart_path, _ = song_paths(song, p)
    _archive(chart_path, "akordi")
    chart_path.write_text(text, encoding="utf-8")
    data, summary = _merged(old, chart)
    if not summary["zadrzano"]:
        return build_candidate(song, p, cfg), None
    data["deleted"] = 0  # tekst je sad tačno ono što je na traci
    return data, summary


def change_chord(old: dict, song: str, p: Paths, cfg: AnalysisConfig, k: int, label: str,
                 confirm: bool = True) -> tuple[dict, dict]:
    """Akord k na traci (bez X) dobija oznaku `label` kako se čuje na snimku (dupli klik na stranici).

    Upisuje se u akordi.txt u tonalitetu teksta, na svako mjesto gdje taj akord stoji; vrijeme ostaje,
    a akord je potvrđen jer ga je izabrao čovjek. Sa confirm=False (usvojen prijedlog zajednice) ostaje
    označen i nepotvrđen dok ga Elvis ne potvrdi."""
    if not isinstance(label, str) or label in ("N", "X") or not is_chord_label(label):
        raise ValueError(f"Nepoznat akord: '{label}'")
    real = [c for c in old["chords"] if c["c"] != "X"]
    if isinstance(k, bool) or not isinstance(k, int) or not 0 <= k < len(real):
        raise ValueError(f"Nema akorda broj {k} na traci")
    text = _synced_text(old, song, p)
    t = old.get("transpose", 0)
    cc = parse_chart(text).chords[k]
    if transpose_label(cc.label, t) == transpose_label(label, 0):  # ista oznaka (i Bb = A#): ništa se ne upisuje
        return copy.deepcopy(old), {"zadrzano": len(real), "izbrisano": 0, "dodano": 0, "promijenjeno": 0}
    new = transpose_label(label, -t)
    data, summary = apply_chart_text(rewrite_tokens(text, {tok: new for tok in cc.tokens}), old, song, p, cfg)
    if not confirm:
        return data, summary
    start, heard = real[k]["s"], transpose_label(new, t)  # oznaka kakvu traka piše (Bb -> A#)
    for c in data["chords"]:
        if c["c"] == heard and c["s"] <= start < c["e"]:
            c["flag"], c["confirmed"] = False, True
    return data, summary


MAX_SHIFT = (-5, 6)  # polutona: od −2½ do +3 tona


def transpose_chart(old: dict, song: str, p: Paths, shift: int) -> dict:
    """Akordi u akordi.txt pomjereni tako da je tekst `shift` polutona iznad snimka (za pjesmaricu i izvoz).

    Traka, vremena i akordi u ground truth ostaju u tonalitetu snimka; mijenja se samo tekst i `transpose`."""
    if isinstance(shift, bool) or not isinstance(shift, int) or not MAX_SHIFT[0] <= shift <= MAX_SHIFT[1]:
        raise ValueError(f"Transpozicija mora biti cijeli broj polutona od {MAX_SHIFT[0]} do +{MAX_SHIFT[1]}")
    _, chart_path, gt_path = song_paths(song, p)
    text = chart_path.read_text(encoding="utf-8-sig")
    new = transpose_text(text, shift + old.get("transpose", 0))
    data = copy.deepcopy(old)
    data["transpose"] = -shift
    data["lines"] = chart_lines(parse_chart(new), -shift)
    if new != text:
        _archive(chart_path, "akordi")
        chart_path.write_text(new, encoding="utf-8")
    if gt_path.exists():  # spremljeni nacrt mora ostati usklađen s tekstom i kad se stranica ne spremi
        saved = json.loads(gt_path.read_text(encoding="utf-8"))
        if saved.get("transpose", 0) != -shift:
            _archive(gt_path, song)
            saved["transpose"] = -shift
            gt_path.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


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
    _archive(path, data["song"])
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
