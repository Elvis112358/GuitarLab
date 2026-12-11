"""Cijela analiza: trake → udarci, akordi, tonalitet, vokal, lead gitara, bas → pozicije na vratu."""
import json
from pathlib import Path

from engine import __version__
from engine.beats import track_beats
from engine.chords import compute_chroma, recognize_chords
from engine.config import AnalysisConfig
from engine.fretboard import assign_positions, fold_bass
from engine.gitare import split_roles, stereo_layers
from engine.key import estimate_key
from engine.lead import clean_notes, note_confidence, read_guitar_notes
from engine.notes import contour, pitch_track, segment_notes
from engine.stems import REQUIRED, load_stems


def _with_positions(notes: list[dict], pref: int, cfg: AnalysisConfig, **kw) -> list[dict]:
    for n, pos in zip(notes, assign_positions(notes, pref, cfg.fret, **kw)):
        if pos:
            n.update(pos)
    return notes


def analyze_stems(stem_dir: Path, cfg: AnalysisConfig, guitar_notes: Path | None = None, progress=None) -> dict:
    """guitar_notes: izlaz tools/note_gitare.py (zadano <folder pjesme>/note_gitare.json); bez njega lead je prazan.
    progress(korak, 0.0) se javlja prije svakog dijela (nivoi analize: pod-koraci na kartici); rezultat se ne mijenja."""
    report = progress or (lambda korak, gotovo: None)
    st = load_stems(stem_dir, cfg.sr)
    report("udarci", 0.0)
    beats = track_beats(st.mix, cfg.sr, cfg.hop, cfg.beats)
    report("akordi", 0.0)
    chroma, bchroma = compute_chroma(st, cfg.hop, cfg.chords)
    chords = recognize_chords(chroma, bchroma, beats, st.duration, cfg.chords)

    # sloj Vokal: glavni vokal kad pjesma ima tu traku (Elvis 2026-12-11), inače cijeli vokal
    report("melodija", 0.0)
    mel = pitch_track(st.lead_vocal if st.lead_vocal is not None else st.vocals, cfg.sr, cfg.melody)
    notes = segment_notes(mel, cfg.sr, cfg.melody)
    note_confidence(notes, mel)
    _with_positions(notes, cfg.fret.melody_pref, cfg)
    report("bas", 0.0)
    bass = segment_notes(pitch_track(st.bass, cfg.sr, cfg.bass), cfg.sr, cfg.bass)
    fold_bass(bass, cfg.fret.bass_min_midi)
    _with_positions(bass, cfg.fret.bass_pref, cfg)
    report("gitare", 0.0)
    trake = read_guitar_notes(guitar_notes or Path(stem_dir).parent / "note_gitare.json") or {}
    guitar = clean_notes(trake["guitar"], cfg.guitar) if trake.get("guitar") else []
    beat_times = [float(b) for b in beats.times]
    roles = split_roles(guitar, chords, beat_times, bass, cfg.split)
    lead = [n for n, r in zip(guitar, roles) if r == "lead"]
    ritam = [n for n, r in zip(guitar, roles) if r == "ritam"]
    pref = {"lead": cfg.fret.lead_pref, "ritam": cfg.fret.ritam_pref}

    def fret(notes: list[dict], uloga: str) -> list[dict]:
        return _with_positions(notes, pref[uloga], cfg, max_fret=cfg.fret.lead_max_fret, fold=False)

    fret(lead, "lead")
    fret(ritam, "ritam")
    izvori = {}
    if trake:  # izvori gitara (spec dvije gitare): note = podjela nota cijele gitarske trake
        izvori["note"] = {"slojevi": [
            {"id": "lead", "naziv": "Lead gitara", "uloga": "lead", "traka": "guitar", "notes": lead},
            {"id": "ritam", "naziv": "Ritam gitara", "uloga": "ritam", "traka": "guitar", "notes": ritam}]}
    if trake.get("guitar_a") and trake.get("guitar_b"):  # stereo: lijeva i desna gitara (tools/gitare_stereo.py)
        sides = {n: clean_notes(trake[n], cfg.guitar) for n in ("guitar_a", "guitar_b")}
        layers = stereo_layers(sides, guitar, roles, chords, beat_times, bass, cfg.split)
        for sl in layers:
            fret(sl["notes"], sl["uloga"])
        izvori["stereo"] = {"slojevi": layers}
        lead, ritam = layers[0]["notes"], layers[1]["notes"]

    report("tonalitet", 0.0)
    key = estimate_key(chroma)
    out = {
        "tempo": beats.tempo,
        "key": key,
        "duration": st.duration,
        "beats": [round(float(b), 3) for b in beats.times],
        "chords": chords,
        "notes": notes,
        "contour": contour(mel, cfg.melody, cfg.contour_step),
        "bass": bass,
        "lead": lead,
        "ritam": ritam,
        "nesigurno": {"vokal": cfg.melody.nesigurno, "lead": cfg.guitar.nesigurno, "ritam": cfg.guitar.nesigurno},
        "engine": {"version": __version__, "config": cfg.to_dict()},
    }
    if izvori:
        out["gitare"] = {"zadano": "stereo" if "stereo" in izvori else "note", "izvori": izvori}
    return out


def write_analysis(result: dict, path: Path) -> Path:
    path.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def analyze_song(song: Path, work: Path, cfg: AnalysisConfig) -> Path:
    from engine.separate import separate

    stems = Path(work) / "stems"
    if not all((stems / f"{n}.wav").exists() for n in REQUIRED):
        stems = separate(Path(song), stems)["vocals"].parent  # Demucs može pisati u podfolder
    return write_analysis(analyze_stems(stems, cfg), Path(work) / "analysis.json")
