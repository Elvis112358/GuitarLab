"""Podaci za Player: akordi (nacrt pregleda ili analiza), tekst, dijelovi, trake."""
import json
from pathlib import Path
from urllib.parse import quote

from desktop.library import STEMS, SongRef, song_state, stems_ready
from desktop.rijeci import word_times
from tools.rijeci import poruka
from tools.groundtruth import load_draft

MIX_STEMS = ("guitar", "guitar_a", "guitar_b", "vocals", "vocals_lead", "vocals_back", "bass", "drums", "piano", "other")  # redoslijed u mikseru;
# guitar_a / guitar_b: stereo gitare (lijevo, desno), tools/gitare_stereo.py
SERVED_STEMS = MIX_STEMS + ("bez_gitare", "bez_vokala")
NOTE_KEYS = ("s", "e", "p", "gp", "str", "fret", "c")  # nota za vrat i tab; c je sigurnost 0–1 (nema = 1)
FLOAT_KEYS = ("s", "e", "c")
GP_ORDER = ("lead", "ritam", "gitara", "vokal", "bas", "ostalo")  # admin sloj GP (referenca): lead traka prva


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
        n = {**n, "gp": n.get("gp", n.get("p")), "c": n.get("c", 1.0)}
        try:
            out.append({k: (float(n[k]) if k in FLOAT_KEYS else int(n[k])) for k in NOTE_KEYS})
        except (KeyError, TypeError, ValueError):
            continue  # jedna loša nota ne ruši player
    return out


def _gp_reference(ref: SongRef) -> list[dict] | None:
    """Poravnat GP (tools/gp_poravnaj.py) za admin sloj „GP (referenca)“: samo kad je poravnanje uspjelo; note iz
    taktova koji se ne poklapaju sa snimkom ispadaju. GP je interni i nikad ne ide korisniku ni na server."""
    try:
        gp = json.loads((ref.work_dir / "gp_poravnat.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(gp, dict) or gp.get("uspjelo") is not True:
        return None
    def order(t: dict) -> tuple[int, int]:
        role = t.get("uloga")
        return (GP_ORDER.index(role) if role in GP_ORDER else len(GP_ORDER), t.get("idx", 0))

    trake = sorted(gp.get("trake", []), key=order)
    return [{"naziv": t.get("naziv") or f"Traka {t.get('idx', 0) + 1}", "uloga": t.get("uloga", "ostalo"),
             "notes": _notes(n for n in t.get("notes", []) if n.get("ok") is not False)} for t in trake]


def song_draft(ref: SongRef) -> dict | None:
    """Nacrt pregleda (akordi s vremenima, dijelovi, tekst) ako pjesma ima akordi.txt i ground truth."""
    if not ((ref.dir / "akordi.txt").is_file() and (ref.source.gt / f"{ref.folder}.json").is_file()):
        return None
    try:
        return load_draft(ref.folder, ref.paths)
    except (OSError, ValueError, KeyError):
        return None


def song_prijedlog(ref: SongRef) -> dict | None:
    """Prijedlog pripreme (pregled_kandidat.json) za zalijepljen tekst, dok nema nacrta: tekst teče u playeru prije
    pregleda (spec 2026-12-11-dodaj-tekst). Treba akordi.txt s akordima iznad riječi i bar jedan stih."""
    from desktop.priprema import KANDIDAT
    from engine.chart import read_chart
    from tools.groundtruth import chart_lines
    from tools.tekst_akordi import has_chord_rows

    chart = ref.dir / "akordi.txt"
    if (ref.source.gt / f"{ref.folder}.json").is_file() or not (ref.work_dir / KANDIDAT).is_file():
        return None
    try:
        if not has_chord_rows(chart.read_text(encoding="utf-8")):
            return None
        data = json.loads((ref.work_dir / KANDIDAT).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("chords"), list):
            return None
        data["lines"] = chart_lines(read_chart(chart), data.get("transpose", 0))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return data if data["lines"] else None


def _guitars(g) -> dict | None:
    """Izvori gitara iz analysis.json (Lead i Ritam po izvoru), note normalizovane; neispravan sloj se preskače."""
    if not isinstance(g, dict) or not isinstance(g.get("izvori"), dict):
        return None
    izvori = {}
    for name, src in g["izvori"].items():
        layers = [{"id": sl["id"], "naziv": str(sl.get("naziv", "")), "uloga": sl.get("uloga", sl["id"]),
                   "traka": str(sl.get("traka", "guitar")), "notes": _notes(sl.get("notes"))}
                  for sl in (src or {}).get("slojevi", []) if isinstance(sl, dict) and sl.get("id") in ("lead", "ritam")]
        if layers:
            izvori[str(name)] = {"slojevi": layers}
    if not izvori:
        return None
    zadano = g.get("zadano") if g.get("zadano") in izvori else next(iter(izvori))
    return {"zadano": zadano, "izvori": izvori}


LEAD_BACK = ("vocals_lead", "vocals_back")  # glavni i prateći vokal (faza 11 C): zajedno zamjenjuju vocals u mikseru


def _mix_stems(stem_dir) -> list[str]:
    """Trake za mikser: glavni i prateći vokal umjesto cijelog vokala samo kad postoje oba (inače bi pola vokala
    falilo ili bi se čulo dvaput)."""
    have = [n for n in MIX_STEMS if (stem_dir / f"{n}.wav").is_file()]
    if all(n in have for n in LEAD_BACK):
        return [n for n in have if n != "vocals"]
    return [n for n in have if n not in LEAD_BACK]


def dodaci(st: dict, models, work_dir: Path) -> dict:
    """Dugmad admina za dodatne korake: trake su gotove, korak nije urađen, model postoji (models=None: korisnik).
    gitare: note gitara (Lead i Ritam) još nisu izračunate, npr. poslije Brze analize.
    becruily: gitara je glavni instrument, a trake imaju Demucs gitaru (Brza i Srednja razdvajaju bez becruilyja)."""
    from tools import razdvoji

    ok = st["trake"] == "gotove" and models is not None
    have = lambda *names: all((models / n).is_file() for n in names)  # noqa: E731
    return {"vokali": bool(ok and not st["vokali"] and have(razdvoji.KARAOKE_CKPT, razdvoji.KARAOKE_YAML)),
            "klavir": bool(ok and st["klavir"] != "sw" and have(razdvoji.SW_CKPT, razdvoji.SW_YAML)),
            "gitare": bool(ok and not (Path(work_dir) / "note_gitare.json").is_file()),
            "becruily": bool(ok and st.get("guitar_model") != "becruily"
                             and (st.get("guitar_share") or 0) >= razdvoji.GUITAR_MAIN
                             and have(razdvoji.GUITAR_CKPT, razdvoji.GUITAR_YAML))}


PREUZETO = (("note gitara", ("note_gitare.json",)),
            ("glavni vokal", ("stems_model/vocals_lead.wav", "stems_model/vocals_back.wav")),
            ("stereo gitare", ("stems_model/guitar_a.wav", "stems_model/guitar_b.wav")))  # šta aktivna uzima iz druge


def _analize(ref: SongRef, admin: bool, model: str) -> dict:
    """Admin: sačuvane analize, aktivna, startna (osnova) i šta je preuzeto iz druge analize; stara pjesma se prvo
    prenese (spec 2026-12-11-aktivna-analiza). Korisnik: prazno."""
    out = {"analize": [], "aktivna": None, "osnova": None, "preuzeto": []}
    if not admin:
        return out
    from desktop.analize import prenesi, stanje

    try:
        prenesi(ref.work_dir, ima_nacrt=(ref.source.gt / f"{ref.folder}.json").is_file(), model=model)
    except OSError:
        pass  # player radi i bez sačuvanih analiza
    st = stanje(ref.work_dir)
    out.update(aktivna=st["aktivna"], osnova=st["osnova"],
               analize=[{"nivo": a["nivo"], "datum": a.get("datum"), "model": a.get("model"),
                         "dodaci": a.get("dodaci", []), "startna": a["nivo"] == st["osnova"]} for a in st["analize"]])
    seen = []
    for sta, fajlovi in PREUZETO:
        for f in fajlovi:
            if f in st["preuzeto"] and (item := {"sta": sta, "iz": st["preuzeto"][f]}) not in seen:
                seen.append(item)
    out["preuzeto"] = seen
    return out


def _gitare_iz(ref: SongRef, an: dict | None, preuzeto: list[dict]) -> dict | None:
    """Kad aktivna nema note gitara, a ostale su iz druge analize: Lead, Ritam i izvori gitara iz njenog analysis.json."""
    src = next((x["iz"] for x in preuzeto if x["sta"] == "note gitara"), None)
    if src is None or (an or {}).get("gitare") or (an or {}).get("lead"):
        return an
    try:
        other = json.loads((ref.work_dir / "analize" / src / "analysis.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return an
    if not isinstance(other, dict):
        return an
    return {**(an or {}), **{k: other[k] for k in ("gitare", "lead", "ritam") if k in other}}


def _bez_teksta(ref: SongRef) -> bool:
    """Dodaj tekst: nema nacrta, a akordi.txt ne postoji ili je samo tekst (pa se smije zalijepiti iznova)."""
    from tools.tekst_akordi import has_chord_rows

    if (ref.source.gt / f"{ref.folder}.json").is_file():
        return False
    chart = ref.dir / "akordi.txt"
    try:
        return not chart.is_file() or not has_chord_rows(chart.read_text(encoding="utf-8"))
    except OSError:
        return False


def player_data(ref: SongRef, admin: bool = False, models=None, model: str = "?") -> dict:
    """models: folder s modelima admina (.venv-sep/models); bez njega nema dugmadi za vokale i klavir.
    model: verzija modela za prvu sačuvanu analizu stare pjesme (admin)."""
    izbor = _analize(ref, admin, model)
    st = song_state(ref)
    out = {"id": ref.id, "title": st["title"], "artist": st["artist"], "key": st["key"], "tempo": st["tempo"],
           "transpose": 0, "chords": [], "lines": None, "sections": [], "audio": song_url(ref.id, "audio"),
           "stems": [], "guitar_model": st["guitar_model"], "chords_source": None, "akordi": st["akordi"],
           "words": None, "words_notice": None,
           "vokali": st["vokali"], "klavir": st["klavir"], "dodaci": dodaci(st, models if admin else None, ref.work_dir),
           **izbor}
    an = _gitare_iz(ref, _analysis(ref), izbor["preuzeto"])
    # akordi se uređuju samo na startnoj analizi: nacrt se pokazuje kad je aktivna startna (ili startne nema)
    draft = song_draft(ref) if izbor["osnova"] is None or izbor["aktivna"] == izbor["osnova"] else None
    startna = izbor["osnova"] is None or izbor["aktivna"] == izbor["osnova"]
    prijedlog = song_prijedlog(ref) if startna and not draft else None
    if prijedlog:  # tekst teče prije pregleda; „Spremi nacrt“ u editoru ga potvrđuje
        draft = {**prijedlog, "chords": [{**c, "confirmed": False} for c in prijedlog["chords"]]}
    if draft:
        out.update(chords=[{k: c.get(k) for k in ("c", "s", "e", "sec", "flag", "confirmed")} for c in draft["chords"]],
                   lines=draft.get("lines"), sections=draft.get("sections", []),
                   transpose=draft.get("transpose", 0), chords_source="prijedlog" if prijedlog else "ground_truth")
        out["words"] = word_times(ref.dir, ref.work_dir, out["lines"])  # vremena riječi uz stihove (rijeci.json)
        out["words_notice"] = poruka(ref.work_dir)  # šta je popravka vratila; stoji do „U redu“
    elif an is not None:
        out.update(chords=_chords(an), chords_source="analiza")
    # udarci iz istog izvora kao objava (desktop/objava.song_source): mreža nacrta, inače analiza
    beats = (draft or {}).get("beat_grid") or (an or {}).get("beats") or []
    nes = (an or {}).get("nesigurno") or {}
    gitare = _guitars((an or {}).get("gitare"))
    out.update(notes=_notes((an or {}).get("notes")), lead=_notes((an or {}).get("lead")),
               ritam=_notes((an or {}).get("ritam")), gitare=gitare,
               bass=_notes((an or {}).get("bass")), beats=[float(b) for b in beats], analiza=an is not None,
               nesigurno={k: float(nes.get(k, 0.0)) for k in ("vokal", "lead", "ritam")})
    out["stara_gitara"] = gitare is None and bool(out["lead"])
    out["dodaci"]["tekst"] = bool(admin and st["trake"] == "gotove" and not out["lines"] and _bez_teksta(ref))
    if admin and (gp := _gp_reference(ref)):
        out["gp"] = gp
    if stems_ready(ref.work_dir):
        out["stems"] = [{"name": n, "url": song_url(ref.id, "stems", n)}
                        for n in _mix_stems(ref.work_dir / STEMS)]
    return out
