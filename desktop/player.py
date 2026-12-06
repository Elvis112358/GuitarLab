"""Podaci za Player: akordi (nacrt pregleda ili analiza), tekst, dijelovi, trake."""
import json
from urllib.parse import quote

from desktop.library import STEMS, SongRef, song_state, stems_ready
from tools.groundtruth import load_draft

MIX_STEMS = ("guitar", "vocals", "bass", "drums", "piano", "other")  # redoslijed u mikseru
SERVED_STEMS = MIX_STEMS + ("bez_gitare", "bez_vokala")


def song_url(song_id: str, *rest: str) -> str:
    return "/".join(["/api/songs", quote(song_id, safe=""), *rest])


def _from_analysis(ref: SongRef) -> list[dict] | None:
    try:
        an = json.loads((ref.work_dir / "analysis.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return [{"c": c["c"], "s": float(c["s"]), "e": float(c["e"]), "sec": -1, "flag": False, "confirmed": True}
            for c in an.get("chords", [])]


def song_draft(ref: SongRef) -> dict | None:
    """Nacrt pregleda (akordi s vremenima, dijelovi, tekst) ako pjesma ima akordi.txt i ground truth."""
    if not ((ref.dir / "akordi.txt").is_file() and (ref.source.gt / f"{ref.folder}.json").is_file()):
        return None
    try:
        return load_draft(ref.folder, ref.paths)
    except (OSError, ValueError, KeyError):
        return None


def player_data(ref: SongRef) -> dict:
    st = song_state(ref)
    out = {"id": ref.id, "title": st["title"], "artist": st["artist"], "key": st["key"], "tempo": st["tempo"],
           "transpose": 0, "chords": [], "lines": None, "sections": [], "audio": song_url(ref.id, "audio"),
           "stems": [], "guitar_model": st["guitar_model"], "chords_source": None, "akordi": st["akordi"]}
    draft = song_draft(ref)
    if draft:
        out.update(chords=[{k: c.get(k) for k in ("c", "s", "e", "sec", "flag", "confirmed")} for c in draft["chords"]],
                   lines=draft.get("lines"), sections=draft.get("sections", []),
                   transpose=draft.get("transpose", 0), chords_source="ground_truth")
    else:
        chords = _from_analysis(ref)
        if chords is not None:
            out.update(chords=chords, chords_source="analiza")
    if stems_ready(ref.work_dir):
        out["stems"] = [{"name": n, "url": song_url(ref.id, "stems", n)}
                        for n in MIX_STEMS if (ref.work_dir / STEMS / f"{n}.wav").is_file()]
    return out
