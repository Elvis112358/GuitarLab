"""Poravnanje stihova s vokalnom trakom, riječ po riječ (stable-ts + Whisper). Radi u `.venv-tekst`.

  python -m tools.poravnaj_tekst "<pjesma>" --training <folder> --work <folder> [--model medium] [--progress]

Ulaz: training/<pjesma>/akordi.txt bez akorada (samo tekst) i vokal iz work/<pjesma>/stems_model/ (Demucs),
a ako njega nema, iz work/<pjesma>/stems/. Izlaz: work/<pjesma>/rijeci.json
    {"tekst_sha", "model", "jezik", "vokal", "words": [{"line", "i", "s", "e", "p"}], "ponovo": [[od, do, s, e]]}
Riječ se pamti brojem stiha i riječi (tools/tekst_pjesme.py), bez teksta.

Elvis je 2026-12-09 izabrao Whisper `medium`, bez VAD-a i bez pomaka vremena (Smak i Bajaga na sluh).
Stih je sumnjiv kad su mu riječi bez trajanja ili bez sigurnosti, kad ima rupu dužu od 3 s ili pada gdje je
vokal tih; uzastopni sumnjivi stihovi se poravnaju još jednom, samo u prozoru između susjednih dobrih stihova.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

from tools.rijeci import RIJECI, NeispravnaVremena, los_unosi, spremi, struktura_ok, ucitaj
from tools.tekst_pjesme import Lyrics, lyrics_sha, norm_word, read_lyrics

SR = 16000
FPS = 20           # okvira glasnoće u sekundi
QUIET_DB = 25.0    # ispod (percentil 90 vokala − ovoliko) vokal je tih
MAX_GAP = 3.0      # s; rupa unutar stiha duža od ovoga znači da riječi nisu nađene
STEM_DIRS = ("stems_model", "stems")


def map_words(words, lines: list[str], offset: float = 0.0, line0: int = 0) -> list[dict]:
    """Riječi iz poravnanja (`.word`, `.start`, `.end`, `.probability`) -> stih i riječ, po slovima bez interpunkcije.

    Whisper riječ zna podijeliti ili spojiti drugačije od teksta; slova su ista, pa se broje slova.
    """
    target = [(li + line0, wi, norm_word(w)) for li, l in enumerate(lines) for wi, w in enumerate(l.split())]
    target = [t for t in target if t[2]]
    out: list[dict] = []
    k, buf, start, probs = 0, "", None, []
    for w in words:
        n = norm_word(w.word)
        if not n:
            continue
        if start is None:
            start = w.start
        buf += n
        probs.append(w.probability)
        end = w.end
        while k < len(target) and buf.startswith(target[k][2]):
            li, wi, tn = target[k]
            out.append({"line": li, "i": wi, "s": round(float(start) + offset, 3),
                        "e": round(float(end) + offset, 3), "p": round(float(min(probs)), 3)})
            buf = buf[len(tn):]
            k += 1
            start = w.start if buf else None
            probs = probs[-1:] if buf else []
    return out


def vocal_db(y: np.ndarray) -> np.ndarray:
    hop = SR // FPS
    n = len(y) // hop
    rms = np.sqrt((y[:n * hop].reshape(n, hop) ** 2).mean(axis=1)) if n else np.zeros(0)
    return 20 * np.log10(rms + 1e-9)


def suspicious(ws: list[dict], db: np.ndarray, ref: float) -> bool:
    if not ws:
        return True
    ws = sorted(ws, key=lambda w: w["s"])
    dur = np.array([w["e"] - w["s"] for w in ws])
    p = np.array([w["p"] for w in ws])
    loud = []
    for w in ws:
        a = int(w["s"] * FPS)
        seg = db[a:max(int(w["e"] * FPS), a + 1)]
        loud.append(bool(len(seg)) and float(seg.max()) > ref - QUIET_DB)
    gap = max((b["s"] - a["e"] for a, b in zip(ws, ws[1:])), default=0.0)
    return bool(np.mean(dur < 0.05) >= 0.5 or np.median(p) < 0.05 or np.mean(loud) < 0.5 or gap > MAX_GAP)


def realign_suspicious(words: list[dict], lines: list[str], y: np.ndarray, align_fn) -> tuple[list[dict], list]:
    """Uzastopni sumnjivi stihovi se poravnaju još jednom u prozoru između susjednih dobrih stihova.

    `align_fn(audio_isječak, stihovi)` vraća riječi kao poravnanje; vremena su od početka isječka.
    """
    db = vocal_db(y)
    ref = float(np.percentile(db, 90)) if len(db) else 0.0
    by: dict[int, list[dict]] = {}
    for w in words:
        by.setdefault(w["line"], []).append(w)
    bad = [suspicious(by.get(i, []), db, ref) for i in range(len(lines))]
    done = []
    i = 0
    while i < len(lines):
        if not bad[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(lines) and bad[j + 1]:
            j += 1
        lo = max((w["e"] for k in range(i) if not bad[k] for w in by.get(k, [])), default=0.0)
        hi = min((w["s"] for k in range(j + 1, len(lines)) if not bad[k] for w in by.get(k, [])),
                 default=len(y) / SR)
        if hi - lo > 1.0:
            new = map_words(align_fn(y[int(lo * SR):int(hi * SR)], lines[i:j + 1]), lines[i:j + 1],
                            offset=lo, line0=i)
            words = [w for w in words if not (i <= w["line"] <= j)] + new
            done.append([i, j, round(lo, 2), round(hi, 2)])
        i = j + 1
    words.sort(key=lambda w: (w["line"], w["i"]))
    return words, done


def vocal_path(work_song: Path, glavni: bool = True) -> Path:
    """Vokalna traka za poravnanje: glavni vokal (faza 11 C, bez pratećih) kad postoji, inače cijeli vokal."""
    names = ("vocals_lead.wav", "vocals.wav") if glavni else ("vocals.wav",)
    for name in names:
        for d in STEM_DIRS:
            p = Path(work_song) / d / name
            if p.is_file():
                return p
    raise FileNotFoundError("Nema vokalne trake: prvo razdvoji trake (Razdvoji trake u biblioteci)")


def align_song(lyrics: Lyrics, vocal: Path, model_name: str = "medium", lang: str = "hr",
               progress=lambda korak, gotovo: None) -> dict:
    import stable_whisper  # samo u .venv-tekst
    import whisper.audio

    progress("whisper", 0.0)
    model = stable_whisper.load_model(model_name, device="cpu")
    progress("rijeci", 0.1)

    def align_fn(audio, lines):
        res = model.align(audio, "\n".join(lines), language=lang, original_split=True)
        return res.all_words() if res else []

    y = np.asarray(whisper.audio.load_audio(str(vocal), sr=SR), dtype=np.float32)
    words = map_words(align_fn(y, lyrics.lines), lyrics.lines)
    progress("rijeci", 0.7)
    words, again = realign_suspicious(words, lyrics.lines, y, align_fn)
    progress("rijeci", 1.0)
    return {"tekst_sha": lyrics_sha(lyrics), "model": model_name, "jezik": lang, "vokal": vocal.parent.name,
            "words": words, "ponovo": again}


def keep_manual(new: list[dict], old: list[dict]) -> list[dict]:
    """Riječi postavljene rukom (`rucno: true`, pogled „Uz pjesmu“) zamijene nova vremena iste riječi."""
    manual = {(x["line"], x["i"]): x for x in old if x.get("rucno") is True}
    out = [manual.pop((x["line"], x["i"]), x) for x in new]
    return sorted(out + list(manual.values()), key=lambda x: (x["line"], x["i"]))


def is_current(path: Path, lyrics: Lyrics, model_name: str) -> bool:
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not struktura_ok(d) or los_unosi(d["words"]):
        return False  # oštećena vremena se računaju ponovo (spremi sačuva oštećeni fajl u arhivi)
    return d.get("tekst_sha") == lyrics_sha(lyrics) and d.get("model") == model_name


def _lyrics_text(song_dir: Path, tekst: bool) -> str:
    """Stihovi za poravnanje: akordi.txt bez akorada (faza 11 A), ili tekst.txt (--tekst, pogled Uz pjesmu ga piše).

    Bez uvoza engine paketa: .venv-tekst nema mir_eval."""
    if not tekst:
        return (song_dir / "akordi.txt").read_text(encoding="utf-8")
    try:
        return (song_dir / "tekst.txt").read_text(encoding="utf-8")
    except OSError:
        raise FileNotFoundError("Nema tekst.txt: u editoru, pogled Uz pjesmu, klikni Poravnaj s vokalom")


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.poravnaj_tekst", description="Vremena riječi teksta pjesme")
    ap.add_argument("song")
    ap.add_argument("--training", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--model", default="medium")
    ap.add_argument("--jezik", default="hr")
    ap.add_argument("--progress", action="store_true", help="JSON redovi {korak, gotovo} za program")
    ap.add_argument("--ponovo", action="store_true", help="računa i kad su vremena aktuelna (Poravnaj s vokalom)")
    ap.add_argument("--tekst", action="store_true", help="stihovi iz tekst.txt (pogled Uz pjesmu), ne iz akordi.txt")
    a = ap.parse_args(argv)

    def progress(korak, gotovo):
        if a.progress:
            print(json.dumps({"korak": korak, "gotovo": gotovo}), flush=True)

    try:
        lyrics = read_lyrics(_lyrics_text(a.training / a.song, a.tekst))
        if not lyrics.lines:
            raise ValueError("akordi.txt nema nijednog stiha")
        out = a.work / a.song / RIJECI
        if not a.ponovo and is_current(out, lyrics, a.model):
            progress("rijeci", 1.0)
            print(out)
            return 0
        vocal = vocal_path(a.work / a.song)
        data = align_song(lyrics, vocal, a.model, a.jezik, progress)
        data["vokal_traka"] = "glavni" if vocal.name == "vocals_lead.wav" else "cijeli"
        # Whisper traje minutama, a pogled Uz pjesmu za to vrijeme smije mijenjati tekst i vremena riječi:
        # tekst i ručna vremena se čitaju tek sada, pa izmjena tokom poravnanja ne nestaje.
        if lyrics_sha(read_lyrics(_lyrics_text(a.training / a.song, a.tekst))) != data["tekst_sha"]:
            raise ValueError("Tekst je mijenjan tokom poravnanja: pokreni Poravnaj s vokalom ponovo")
        old = ucitaj(out.parent, data["tekst_sha"])  # oštećen fajl: popravka iz arhive, da ručna vremena ostanu
        if old is not None and old.get("tekst_sha") == data["tekst_sha"]:
            data["words"] = keep_manual(data["words"], old["words"])
        spremi(out.parent, data)  # NeispravnaVremena je ValueError: ništa se ne upiše
    except (ValueError, FileNotFoundError) as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
