"""Cijela analiza: trake → udarci, akordi, tonalitet, vokal, lead gitara, bas → pozicije na vratu."""
import json
from pathlib import Path

from engine import __version__
from engine.beats import track_beats
from engine.chords import compute_chroma, recognize_chords
from engine.config import AnalysisConfig
from engine.fretboard import assign_positions, fold_bass
from engine.key import estimate_key
from engine.lead import clean_notes, note_confidence, read_guitar_notes
from engine.notes import contour, pitch_track, segment_notes
from engine.stems import REQUIRED, load_stems


def _with_positions(notes: list[dict], pref: int, cfg: AnalysisConfig, **kw) -> list[dict]:
    for n, pos in zip(notes, assign_positions(notes, pref, cfg.fret, **kw)):
        if pos:
            n.update(pos)
    return notes


def analyze_stems(stem_dir: Path, cfg: AnalysisConfig, guitar_notes: Path | None = None) -> dict:
    """guitar_notes: izlaz tools/note_gitare.py (zadano <folder pjesme>/note_gitare.json); bez njega lead je prazan."""
    st = load_stems(stem_dir, cfg.sr)
    beats = track_beats(st.mix, cfg.sr, cfg.hop, cfg.beats)
    chroma, bchroma = compute_chroma(st, cfg.hop, cfg.chords)
    chords = recognize_chords(chroma, bchroma, beats, st.duration, cfg.chords)

    mel = pitch_track(st.vocals, cfg.sr, cfg.melody)
    notes = segment_notes(mel, cfg.sr, cfg.melody)
    note_confidence(notes, mel)
    _with_positions(notes, cfg.fret.melody_pref, cfg)
    raw = read_guitar_notes(guitar_notes or Path(stem_dir).parent / "note_gitare.json")
    lead = clean_notes(raw, cfg.guitar) if raw else []
    _with_positions(lead, cfg.fret.lead_pref, cfg, max_fret=cfg.fret.lead_max_fret, fold=False)
    bass = segment_notes(pitch_track(st.bass, cfg.sr, cfg.bass), cfg.sr, cfg.bass)
    fold_bass(bass, cfg.fret.bass_min_midi)
    _with_positions(bass, cfg.fret.bass_pref, cfg)

    return {
        "tempo": beats.tempo,
        "key": estimate_key(chroma),
        "duration": st.duration,
        "beats": [round(float(b), 3) for b in beats.times],
        "chords": chords,
        "notes": notes,
        "contour": contour(mel, cfg.melody, cfg.contour_step),
        "bass": bass,
        "lead": lead,
        "nesigurno": {"vokal": cfg.melody.nesigurno, "lead": cfg.guitar.nesigurno},
        "engine": {"version": __version__, "config": cfg.to_dict()},
    }


def write_analysis(result: dict, path: Path) -> Path:
    path.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def analyze_song(song: Path, work: Path, cfg: AnalysisConfig) -> Path:
    from engine.separate import separate

    stems = Path(work) / "stems"
    if not all((stems / f"{n}.wav").exists() for n in REQUIRED):
        stems = separate(Path(song), stems)["vocals"].parent  # Demucs može pisati u podfolder
    return write_analysis(analyze_stems(stems, cfg), Path(work) / "analysis.json")
