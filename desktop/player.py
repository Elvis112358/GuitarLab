"""Podaci za Player: akordi (nacrt pregleda ili analiza), tekst, dijelovi, trake."""
import json
from urllib.parse import quote

from desktop.library import STEMS, SongRef, song_state, stems_ready
from tools.groundtruth import load_draft

MIX_STEMS = ("guitar", "vocals", "bass", "drums", "piano", "other")  # redoslijed u mikseru
SERVED_STEMS = MIX_STEMS + ("bez_gitare", "bez_vokala")
NOTE_KEYS = ("s", "e", "p", "gp", "str", "fret")  # nota za vrat i tab; novi podatak o noti (npr. sigurnost) ide ovdje


def song_url(song_id: str, *rest: str) -> str:
    return "/".join(["/api/songs", quote(song_id, safe=""), *rest])


def _analysis(ref: SongRef) -> dict | None:
    try:
        an = json.loads((ref.work_dir / "analysis.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return an if isinstance(an, dict) else None


def _chords(an: dict) -> list[dict]:
    return [{"c": c["c"], "s": float(c["s"]), "e": float(c["e"]), "sec": -1, "flag": False, "confirmed": True}
            for c in an.get("chords", [])]


def _notes(items) -> list[dict]:
    """Note sa žicom i pragom (melodija ili bas); gp je ton kako se svira na gitari (bas zna biti oktavu više)."""
    out = []
    for n in items or []:
        if n.get("str") is None or n.get("fret") is None:
            continue
        n = {**n, "gp": n.get("gp", n["p"])}
        out.append({k: (float(n[k]) if k in ("s", "e") else int(n[k])) for k in NOTE_KEYS})
    return out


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
    an = _analysis(ref)
    draft = song_draft(ref)
    if draft:
        out.update(chords=[{k: c.get(k) for k in ("c", "s", "e", "sec", "flag", "confirmed")} for c in draft["chords"]],
                   lines=draft.get("lines"), sections=draft.get("sections", []),
                   transpose=draft.get("transpose", 0), chords_source="ground_truth")
    elif an is not None:
        out.update(chords=_chords(an), chords_source="analiza")
    # udarci iz istog izvora kao objava (desktop/objava.song_source): mreža nacrta, inače analiza
    beats = (draft or {}).get("beat_grid") or (an or {}).get("beats") or []
    out.update(notes=_notes((an or {}).get("notes")), bass=_notes((an or {}).get("bass")),
               beats=[float(b) for b in beats], analiza=an is not None)
    if stems_ready(ref.work_dir):
        out["stems"] = [{"name": n, "url": song_url(ref.id, "stems", n)}
                        for n in MIX_STEMS if (ref.work_dir / STEMS / f"{n}.wav").is_file()]
    return out
