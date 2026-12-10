"""GP note → vremena u snimku (faza 11 B, samo admin i interno).

Chroma iz GP nota (po GP tempu) i chroma snimka (CQT, bez bubnjeva) idu kroz DTW s podnizom (GP smije pokrivati samo
dio snimka), uz pomak tona (snimak u drugom štimu). Početak note se primakne najbližem onsetu u traci tog
instrumenta (±50 ms). Kvalitet se računa po GP taktu; takt ispod BAR_OK ne ulazi u mjere, a pjesma kojoj je
ispod praga više od polovine taktova nije uspjela.

Izlaz: work/<pjesma>/gp_poravnat.json. To je praktično GP tab, pa nikad ne ide u git ni na server.

    python -m tools.gp_poravnaj [<pjesma> ...] --training training/batch2 --work work/batch2
"""
import argparse
import bisect
import json
import sys
from pathlib import Path

import librosa
import numpy as np

from tools.gp_citaj import GpSong, read_gp

DT = 0.1            # s po okviru za DTW (10 Hz); fino vrijeme daju onseti
BAR_OK = 0.6        # najmanja prosječna sličnost chrome u taktu
SONG_OK = 0.5       # najmanji udio dobrih taktova
SNAP_TOL = 0.05
SR, HOP = 22050, 512
STEM_DIRS = ("stems_model", "stems")
ROLE_STEM = {"vokal": "vocals", "lead": "guitar", "gitara": "guitar", "ritam": "guitar", "bas": "bass"}
ROLE_ORDER = ("lead", "ritam", "gitara", "vokal", "bas", "ostalo")
TRACKS_MAP = Path(__file__).resolve().parents[1] / "docs" / "trening-modela" / "gp-trake.json"



def shift_position(string: int, fret: int, shift: int, tuning: list[int],
                   max_fret: int = 24) -> tuple[int, int] | None:
    """Žica i prag GP note pomjerene za shift polutonova: ista žica ako može, inače najbliža žica koja dohvata ton."""
    target = tuning[string] + fret + shift
    if 0 <= fret + shift <= max_fret:
        return string, fret + shift
    options = [(abs(s - string), s) for s, open_ in enumerate(tuning) if 0 <= target - open_ <= max_fret]
    if not options:
        return None
    s = min(options)[1]
    return s, target - tuning[s]

def output_path(work: Path, folder: str) -> Path:
    return Path(work) / folder / "gp_poravnat.json"


def _norm(c: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(c, axis=0, keepdims=True)
    return np.divide(c, n, out=np.zeros_like(c, dtype=float), where=n > 1e-9)


def gp_chroma(song: GpSong, frame_times: np.ndarray, skip: set[int] = frozenset()) -> np.ndarray:
    """12 × N: koliko dugo svaki ton zvuči u okviru [t, t + DT), iz svih ne-bubanj traka; normirano po stupcu."""
    c = np.zeros((12, len(frame_times)))
    for tr in song.tracks:
        if tr.drums or tr.idx in skip:
            continue
        for n in tr.notes:
            a = max(0, int(np.floor(n.s / DT)))
            b = min(len(frame_times), int(np.ceil(n.e / DT)))
            for k in range(a, b):
                t0 = frame_times[k]
                c[n.p % 12, k] += max(0.0, min(n.e, t0 + DT) - max(n.s, t0))
    return _norm(c)


def audio_chroma(stem_dir: Path) -> np.ndarray:
    """12 × M na DT: CQT chroma snimka bez bubnjeva (vokal, bas, ostalo, gitara, klavir), prosjek po okviru."""
    from engine.stems import load_stems

    st = load_stems(stem_dir, SR)
    tuning = librosa.estimate_tuning(y=st.mix, sr=SR, bins_per_octave=36)
    ch = librosa.feature.chroma_cqt(y=st.mix - st.drums, sr=SR, hop_length=HOP, bins_per_octave=36, tuning=tuning)
    per = DT * SR / HOP
    m = int(np.ceil(ch.shape[1] / per))
    out = np.zeros((12, m))
    for k in range(m):
        out[:, k] = ch[:, int(k * per):max(int(k * per) + 1, int((k + 1) * per))].mean(axis=1)
    return _norm(out)


def best_shift(gp: np.ndarray, audio: np.ndarray) -> int:
    """Polutonovi (−6 … +5) za koliko je snimak iznad GP-a: rotacija ukupnog profila tonova."""
    g, a = gp.sum(axis=1), audio.sum(axis=1)
    a = a / (np.linalg.norm(a) or 1.0)
    score = {k: float(np.roll(g, k) @ a / (np.linalg.norm(g) or 1.0)) for k in range(-6, 6)}
    return max(score, key=lambda k: (score[k], -abs(k)))


def choose_shift(gp: np.ndarray, audio: np.ndarray, top: int = 4) -> int:
    """Pomak iz najboljih kandidata po profilu (i 0): onaj s najvećom sličnošću duž DTW puta. Sam profil zna
    pogriješiti za kvartu ili kvintu (Toma: +5 umjesto 0)."""
    g, a = gp.sum(axis=1), audio.sum(axis=1)
    a = a / (np.linalg.norm(a) or 1.0)
    score = {k: float(np.roll(g, k) @ a) for k in range(-6, 6)}
    cands = sorted(score, key=lambda k: -score[k])[:top]
    if 0 not in cands:
        cands.append(0)
    gn, an = _norm(gp), _norm(audio)
    best, best_k = -1.0, 0
    for k in cands:
        rolled = np.roll(gn, k, axis=0)
        path = align(rolled, an)
        sim = np.einsum("ij,ij->j", rolled[:, path[:, 0]], an[:, path[:, 1]])
        sounding = np.linalg.norm(rolled[:, path[:, 0]], axis=0) > 1e-9
        q = float(sim[sounding].mean()) if sounding.any() else 0.0
        if q > best + 1e-9 or (abs(q - best) <= 1e-9 and abs(k) < abs(best_k)):
            best, best_k = q, k
    return best_k


def align(gp: np.ndarray, audio: np.ndarray) -> np.ndarray:
    """DTW put (K × 2: GP okvir, okvir snimka), rastući; GP je podniz snimka, nagib između 1/2 i 2."""
    C = 1.0 - gp.T @ audio
    C[np.linalg.norm(gp, axis=0) < 1e-9, :] = 0.5   # tišina u GP-u: neutralno
    _, wp = librosa.sequence.dtw(C=C, subseq=True, step_sizes_sigma=np.array([[1, 1], [1, 2], [2, 1]]))
    if C.shape[0] > C.shape[1]:  # librosa tada snimak traži kao podniz GP-a i vraća ose obrnuto
        wp = wp[:, ::-1]
    return wp[::-1]


def map_time(t_gp: float, path: np.ndarray, gp_times: np.ndarray, audio_times: np.ndarray) -> float:
    xs, idx = np.unique(path[:, 0], return_inverse=True)
    ys = np.bincount(idx, weights=path[:, 1]) / np.bincount(idx)
    x = t_gp / DT
    if x <= xs[0]:
        return float(audio_times[0] + (ys[0] + x - xs[0]) * DT) if len(audio_times) else 0.0
    return float(np.interp(x, xs, ys) * DT + (x - xs[-1]) * DT * (x > xs[-1]))


def snap_onsets(times: list[float], onsets: np.ndarray, tol: float = SNAP_TOL) -> list[float]:
    out = []
    for t in times:
        k = int(np.searchsorted(onsets, t))
        near = [onsets[j] for j in (k - 1, k) if 0 <= j < len(onsets) and abs(onsets[j] - t) <= tol]
        out.append(float(min(near, key=lambda o: abs(o - t))) if near else float(t))
    return out


def bar_quality(path: np.ndarray, gp: np.ndarray, audio: np.ndarray, bars_frames: list[tuple[int, int]]) -> list[float | None]:
    """Prosječna kosinusna sličnost duž puta po taktu (samo GP okviri koji nisu tišina); None ako takt nema tonova."""
    gp, audio = _norm(gp), _norm(audio)
    sim = np.einsum("ij,ij->j", gp[:, path[:, 0]], audio[:, path[:, 1]])
    sounding = np.linalg.norm(gp[:, path[:, 0]], axis=0) > 1e-9
    out: list[float | None] = []
    for a, b in bars_frames:
        m = (path[:, 0] >= a) & (path[:, 0] < b) & sounding
        out.append(round(float(sim[m].mean()), 3) if m.any() else None)
    return out


def _stem_dir(work_dir: Path) -> Path:
    for d in STEM_DIRS:
        if (work_dir / d / "vocals.wav").is_file():
            return work_dir / d
    raise FileNotFoundError(f"Nema traka u {work_dir}")


def _onsets(stem: Path) -> np.ndarray:
    if not stem.is_file():
        return np.array([])
    y, _ = librosa.load(str(stem), sr=SR)
    return librosa.onset.onset_detect(y=y, sr=SR, hop_length=HOP, units="time")


def _gp_file(song_dir: Path) -> Path:
    files = sorted(song_dir.glob("pjesma.gp*"))
    if not files:
        raise FileNotFoundError(f"Nema GP fajla u {song_dir}")
    return files[0]


def align_song(folder: str, training: Path, work: Path, tracks_map: dict) -> dict:
    song = read_gp(_gp_file(Path(training) / folder))
    work_dir = Path(work) / folder
    stem_dir = _stem_dir(work_dir)
    audio = audio_chroma(stem_dir)
    gp_t = np.arange(0, song.duration, DT)
    gp = gp_chroma(song, gp_t)
    shift = choose_shift(gp, audio)
    gp = np.roll(gp, shift, axis=0)
    path = align(gp, audio)
    au_t = np.arange(audio.shape[1]) * DT

    bar_ends = song.bars[1:] + [song.duration]
    frames = [(int(a / DT), max(int(a / DT) + 1, int(b / DT))) for a, b in zip(song.bars, bar_ends)]
    q = bar_quality(path, gp, audio, frames)
    ok = [x is None or x >= BAR_OK for x in q]
    judged = [x for x in q if x is not None]
    good = sum(1 for x in judged if x >= BAR_OK) / len(judged) if judged else 0.0

    roles = tracks_map.get(folder, {})
    onsets: dict[str, np.ndarray] = {}
    trake = []
    for tr in song.tracks:
        if tr.drums or not tr.notes:
            continue
        role = roles.get(str(tr.idx), "bas" if tr.bass else "ostalo")
        stem = ROLE_STEM.get(role)
        if stem and stem not in onsets:
            onsets[stem] = _onsets(stem_dir / f"{stem}.wav")
        starts = [map_time(n.s, path, gp_t, au_t) for n in tr.notes]
        if stem:
            starts = snap_onsets(starts, onsets[stem])
        notes = []
        for n, s in zip(tr.notes, starts):
            e = max(s + 0.02, map_time(n.e, path, gp_t, au_t))
            bar = max(0, bisect.bisect_right(song.bars, n.s + 1e-6) - 1)
            pos = shift_position(n.str, n.fret, shift, tr.tuning)
            item = {"s": round(s, 3), "e": round(e, 3), "p": n.p + shift}
            if pos:  # prag pomjeren za pomak tonaliteta, da se GP sloj poklapa sa zvukom snimka
                item["str"], item["fret"] = pos
            if not ok[bar]:
                item["ok"] = False
            notes.append(item)
        trake.append({"idx": tr.idx, "naziv": tr.name, "uloga": role, "stim": tr.tuning, "notes": notes})
    trake.sort(key=lambda t: (ROLE_ORDER.index(t["uloga"]), t["idx"]))

    taktovi = [{"s": round(map_time(a, path, gp_t, au_t), 3), "e": round(map_time(b, path, gp_t, au_t), 3),
                "src": src, "ok": o, "q": x} for a, b, src, o, x in zip(song.bars, bar_ends, song.bar_src, ok, q)]
    result = {"verzija": 1, "pomak": shift, "uspjelo": good >= SONG_OK, "kvalitet": round(float(np.mean(judged)), 3)
              if judged else 0.0, "dobri_taktovi": round(good, 3), "taktovi": taktovi, "trake": trake,
              "upozorenja": song.warnings}
    out = output_path(work, folder)
    out.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return result


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.gp_poravnaj", description=__doc__.split("\n")[0])
    ap.add_argument("songs", nargs="*")
    ap.add_argument("--training", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    tracks_map = json.loads(TRACKS_MAP.read_text(encoding="utf-8"))
    songs = a.songs or sorted(d.name for d in a.training.iterdir() if d.is_dir() and any(d.glob("pjesma.gp*")))
    print("| Pjesma | Pomak | Kvalitet | Dobri taktovi | Uspjelo |\n|---|---|---|---|---|")
    for folder in songs:
        try:
            r = align_song(folder, a.training, a.work, tracks_map)
        except (FileNotFoundError, ValueError) as e:
            print(f"| {folder} | greška: {e} | | | |")
            continue
        print(f"| {folder} | {r['pomak']:+d} | {r['kvalitet']:.2f} | {100 * r['dobri_taktovi']:.0f} % | "
              f"{'da' if r['uspjelo'] else 'ne'} |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
