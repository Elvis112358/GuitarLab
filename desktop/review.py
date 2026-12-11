"""Rute pregleda akorada za sve pjesme (zamjena za stari server pregleda po pjesmi).

Server ne drži stanje: GET čita disk (nacrt iz ground_truth ili kandidat iz pripreme), a svaki POST nosi `data`.
Tako stari i novi pregled na istoj pjesmi ne mogu jedan drugom tiho pregaziti nacrt u memoriji.
"""
import json
import threading
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from desktop.library import SongRef, resolve
from desktop.player import _analize
from desktop.priprema import KANDIDAT
from desktop.rijeci import (chart_lyrics, rename_in_lyrics, set_line_start, set_line_starts, set_word_time, sync_lyrics, vocal_track,
                            word_times)
from engine.align import transpose_label
from engine.chart import parse_chart, read_chart
from engine.evaluate import is_chord_label
from tools.groundtruth import (TEKST, MAX_CHART_TEXT, apply_chart_text, archive_file, boundary_proposal, change_chord,
                               chart_lines, check_chart_text, editor_text, load_draft, reload_chart,
                               save_ground_truth, solo_proposal, transpose_chart, vocal_suggestions)
from tools import uzpjesmu
from tools.lrc import match_lines, parse_lrc
from tools.lyricfill import fill_lyrics
from tools.rijeci import poruka, ucitaj
from tools.tekst_akordi import has_chord_rows, place_draft_chords, spread_words
from tools.tekst_pjesme import lyrics_sha, read_lyrics

BOM, CRLF = "\ufeff", "\r\n"


def review_data(ref: SongRef) -> dict | None:
    if (ref.source.gt / f"{ref.folder}.json").is_file():
        return load_draft(ref.folder, ref.paths)
    cand = ref.work_dir / KANDIDAT
    if not cand.is_file():
        return None
    data = json.loads(cand.read_text(encoding="utf-8"))
    data["lines"] = chart_lines(read_chart(ref.dir / "akordi.txt"), data.get("transpose", 0))
    return data


def _text(body: dict, key: str) -> str:
    value = body[key]
    if not isinstance(value, str):
        raise TypeError(f"{key} mora biti string")
    if len(value) > MAX_CHART_TEXT:
        raise HTTPException(413, "Tekst je prevelik")
    return value


def _routes(ref: SongRef, cfg, body: dict, data: dict) -> dict:
    song, p = ref.folder, ref.paths
    return {
        "realign": lambda: _merged(reload_chart(data, song, p, cfg)),
        "chart/text": lambda: {"text": editor_text(data, song, p)},
        "sections/solo": lambda: _proposal(solo_proposal(data, song, p, body["sec"], body["solo"])),
        "sections/boundary": lambda: _proposal(boundary_proposal(data, song, p, body["sec"], body["k"])),
        "sections/vocal": lambda: {"suggest": vocal_suggestions(data, song, p, cfg)},
        "chord": lambda: _merged(change_chord(data, song, p, cfg, body["k"], body["label"],
                                              confirm=body.get("potvrdi", True) is not False)),
        "chart/transpose": lambda: _transpose(ref, data, body["shift"]),
        "chart/check": lambda: check_chart_text(_text(body, "text"), data),
        "chart": lambda: _merged(apply_chart_text(_text(body, "text"), data, song, p, cfg)),
        "save": lambda: _save(ref, data, bool(body.get("confirm"))),
        # pogled „Uz pjesmu“: akord iznad riječi i tekst riječi, adresa kao u data["lines"]
        "uz/move": lambda: _uz(ref, cfg, data, uzpjesmu.move_chord, *_ints(body, "sec", "li", "ci", "word")),
        "uz/delete": lambda: _uz(ref, cfg, data, uzpjesmu.delete_chord, *_ints(body, "sec", "li", "ci")),
        "uz/add": lambda: _uz(ref, cfg, data, uzpjesmu.add_chord, *_ints(body, "sec", "li", "word"),
                              _text_label(body, data)),
        "uz/word": lambda: _uz_word(ref, cfg, data, *_ints(body, "sec", "li", "word"), _text(body, "text")),
        "tekst/pripremi": lambda: _tekst_pripremi(ref, data),
        "tekst/lrc": lambda: _tekst_lrc(ref, data, _text(body, "text")),
        "tekst/zalijepi": lambda: _tekst_zalijepi(ref, cfg, data, _text(body, "text")),
        "tekst/akordi": lambda: _tekst_akordi(ref, cfg, data),
        "rijeci/stih": lambda: _line_start(ref, data, *_ints(body, "sec", "li"), body["s"]),
        "rijeci/rijec": lambda: _word_time(ref, data, *_ints(body, "sec", "li", "word"), body["s"], body["e"]),
    }


def _ints(body: dict, *keys: str) -> list[int]:
    out = []
    for k in keys:
        v = body[k]
        if isinstance(v, bool) or not isinstance(v, int):
            raise TypeError(f"{k} mora biti cijeli broj")
        out.append(v)
    return out


def _text_label(body: dict, data: dict) -> str:
    """Oznaka sa stranice (tonalitet snimka) u tonalitetu teksta, kao ruta chord."""
    label = body["label"]
    if not isinstance(label, str) or label in ("N", "X") or not is_chord_label(label):
        raise ValueError(f"Nepoznat akord: '{label}'")
    return transpose_label(label, -data.get("transpose", 0))


def _uz_text(ref: SongRef, data: dict) -> str:
    """akordi.txt s diska, samo kad odgovara podacima stranice: inače adrese dio/red/akord/riječ ne vrijede."""
    if data.get("deleted"):
        raise ValueError("Na traci su obrisani akordi koji još nisu u tekstu: u pogledu Tekst klikni Primijeni")
    text = (ref.dir / "akordi.txt").read_text(encoding="utf-8-sig")
    chart = parse_chart(text)
    t = data.get("transpose", 0)
    have = [c["c"] for c in data["chords"] if c["c"] != "X"]
    if chart_lines(chart, t) != data.get("lines") or [transpose_label(c.label, t % 12) for c in chart.chords] != have:
        raise ValueError("Tekst na disku se razlikuje od editora: osvježi editor")
    return text


_CHART_LOCKS: dict[str, threading.Lock] = {}
_CHART_LOCKS_GUARD = threading.Lock()


def chart_lock(song_dir: Path) -> threading.Lock:
    """Ključ za akordi.txt jedne pjesme: izmjene iz pogleda Uz pjesmu čitaju, provjere i pišu jedna po jedna."""
    with _CHART_LOCKS_GUARD:
        return _CHART_LOCKS.setdefault(str(Path(song_dir).resolve()), threading.Lock())


def _uz(ref: SongRef, cfg, data: dict, fn, *args) -> dict:
    with chart_lock(ref.dir):
        new = fn(_uz_text(ref, data), *args)
        return _merged(apply_chart_text(new, data, ref.folder, ref.paths, cfg))


def _uz_word(ref: SongRef, cfg, data: dict, sec: int, li: int, word: int, new: str) -> dict:
    """Tekst riječi: prvo provjera (novi akordi.txt), pa tekst.txt i vremena riječi (stari stihovi), pa akordi.txt."""
    with chart_lock(ref.dir):  # rename_in_lyrics uzima svoj ključ (rijeci.json), drugi od ovog
        text = uzpjesmu.rename_word(_uz_text(ref, data), sec, li, word, new)
        rename_in_lyrics(ref.dir, ref.work_dir, data["lines"], sec, li, word, new)
        return _merged(apply_chart_text(text, data, ref.folder, ref.paths, cfg))


def _word_time(ref: SongRef, data: dict, sec: int, li: int, word: int, s, e) -> dict:
    """Početak riječi pomjeren rukom; podaci editora se ne mijenjaju, samo vremena riječi."""
    set_word_time(ref.dir, ref.work_dir, data.get("lines") or [], sec, li, word, s, e)
    return {"words": word_times(ref.dir, ref.work_dir, data.get("lines")), "words_notice": poruka(ref.work_dir)}


def _tekst_pripremi(ref: SongRef, data: dict) -> dict:
    """Prije poravnanja s vokalom: tekst.txt = stihovi nacrta (vremena istih riječi ostaju)."""
    with chart_lock(ref.dir):
        if not chart_lyrics(data.get("lines") or [])[1]:
            raise ValueError("Pjesma nema teksta: prvo Zalijepi tekst")
        _uz_text(ref, data)
        changed = sync_lyrics(ref.dir, ref.work_dir, data["lines"])
    return {"tekst": "promijenjen" if changed else "isti", **_words(ref, data)}


def _tekst_lrc(ref: SongRef, data: dict, text: str) -> dict:
    """Uvezi .lrc: počeci poklopljenih stihova postaju vremena riječi (izvor „lrc“), ostale riječi se procjenjuju."""
    lrc = parse_lrc(text)
    with chart_lock(ref.dir):
        lyric = [ln["lyric"] for si, li in chart_lyrics(data.get("lines") or [])[1]
                 for ln in [data["lines"][si]["lines"][li]]]
        if not lyric:
            raise ValueError("Pjesma nema teksta: prvo Zalijepi tekst")
        _uz_text(ref, data)
        starts = match_lines(lrc, lyric)
        if not starts:
            raise ValueError("Nijedan red iz .lrc ne odgovara stihovima pjesme: provjeri da li je to .lrc ove pjesme")
        set_line_starts(ref.dir, ref.work_dir, data["lines"], starts, "lrc")
    return {"lrc": {"poklopljeno": len(starts), "stihova": len(lyric)}, **_words(ref, data)}


def _tekst_zalijepi(ref: SongRef, cfg, data: dict, text: str) -> dict:
    """Tekst u nacrt bez stihova (npr. iz GP-a): tekst.txt, pa akordi nacrta iznad riječi.

    .lrc ima vremena stihova, pa akordi idu odmah; običan tekst čeka Poravnaj s vokalom (posao „rijeci“),
    a onda ruta tekst/akordi."""
    with chart_lock(ref.dir):
        if chart_lyrics(data.get("lines") or [])[1]:
            raise ValueError("Pjesma već ima tekst: riječi ispravljaš klikom, a vremena Kucaj uz pjesmu "
                             "ili Poravnaj s vokalom")
        _uz_text(ref, data)
        try:
            lrc = parse_lrc(text)
        except ValueError:
            lrc = None
        lyrics_text = "".join(f"{w}\n" for _, w in lrc) if lrc else text
        lyr = read_lyrics(lyrics_text)
        if not lyr.lines:
            raise ValueError("Tekst nema nijednog stiha")
        starts = []
        for line, (t, _) in enumerate(lrc or []):
            if not starts or t > starts[-1][1]:
                starts.append((line, t))
        new = place_draft_chords(lyr, spread_words(lyr, starts), data) if lrc else None
        (ref.dir / TEKST).write_text(lyrics_text, encoding="utf-8")
        if not lrc:
            return {"tekst": "ceka_poravnanje"}
        set_line_starts(ref.dir, ref.work_dir, None, starts, "lrc")  # tekst.txt je upravo upisan
        return _merged(apply_chart_text(new, data, ref.folder, ref.paths, cfg))


def _tekst_akordi(ref: SongRef, cfg, data: dict) -> dict:
    """Poslije Poravnaj s vokalom: akordi nacrta iznad riječi zalijepljenog teksta (tekst.txt)."""
    with chart_lock(ref.dir):
        _uz_text(ref, data)
        try:
            lyr = read_lyrics((ref.dir / TEKST).read_text(encoding="utf-8"))
        except OSError:
            raise ValueError("Pjesma nema teksta: prvo Zalijepi tekst")
        words = ucitaj(ref.work_dir, lyrics_sha(lyr))
        if words is None or words.get("tekst_sha") != lyrics_sha(lyr):
            raise ValueError("Nema vremena riječi za ovaj tekst: klikni Poravnaj s vokalom")
        new = place_draft_chords(lyr, words["words"], data)
        return _merged(apply_chart_text(new, data, ref.folder, ref.paths, cfg))


def _words(ref: SongRef, data: dict) -> dict:
    return {"words": word_times(ref.dir, ref.work_dir, data.get("lines")), "words_notice": poruka(ref.work_dir),
            "words_vokal": vocal_track(ref.work_dir)}


def _line_start(ref: SongRef, data: dict, sec: int, li: int, s) -> dict:
    """Kucaj uz pjesmu, Početak stihova: stih počinje u s (izvor „kucanje“); s=None briše vremena stiha."""
    with chart_lock(ref.dir):
        _uz_text(ref, data)  # tekst.txt se usklađuje sa stihovima sa stranice: moraju biti oni s diska
        cleared = set_line_start(ref.dir, ref.work_dir, data.get("lines") or [], sec, li, s, "kucanje")
    return {**_words(ref, data), "obrisano": cleared}


def with_words(ref: SongRef, out: dict) -> dict:
    """Vremena riječi uz stihove (rijeci.json preko tools/rijeci.py) i poruka o popravci, kao u playeru."""
    out["words"] = word_times(ref.dir, ref.work_dir, out.get("lines"))
    out["words_notice"] = poruka(ref.work_dir)
    out["words_vokal"] = vocal_track(ref.work_dir)
    return out


def _transpose(ref: SongRef, data: dict, shift) -> dict:
    """Tekst se pomjera od transpozicije zapisane na disku, ne od one u `data` (druga kartica, stranica bez nacrta).

    Bez spremljenog nacrta nova transpozicija ide u kandidat, da je GET i sljedeći izbor vide."""
    gt = ref.source.gt / f"{ref.folder}.json"
    cand = ref.work_dir / KANDIDAT
    disk = gt if gt.is_file() else cand if cand.is_file() else None
    current = json.loads(disk.read_text(encoding="utf-8")).get("transpose", 0) if disk else data.get("transpose", 0)
    out = transpose_chart({**data, "transpose": current}, ref.folder, ref.paths, shift)
    if disk is cand:
        saved = json.loads(cand.read_text(encoding="utf-8"))
        saved["transpose"] = out["transpose"]
        cand.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    return out


def _merged(res) -> dict:
    data, summary = res
    return {**data, "summary": summary}


def _proposal(res) -> dict:
    text, report = res
    return {"text": text, "report": report}


def _save(ref: SongRef, data: dict, confirm: bool) -> dict:
    path = save_ground_truth(data, ref.paths, confirm=confirm)
    (ref.work_dir / KANDIDAT).unlink(missing_ok=True)  # nacrt je sad u ground_truth
    return {"path": str(path), "reviewed": confirm}


def make_router(app_state) -> APIRouter:
    router = APIRouter(prefix="/api/songs/{song_id}/review")

    def song(song_id: str) -> SongRef:
        try:
            ref = resolve(app_state.settings, song_id)
        except KeyError:
            raise HTTPException(404, "Nema te pjesme")
        return ref

    def with_chart(song_id: str) -> SongRef:
        ref = song(song_id)
        if not (ref.dir / "akordi.txt").is_file():
            raise HTTPException(404, "Pjesma nema akordi.txt")
        return ref

    @router.get("")
    def get(song_id: str):
        from desktop.analize import zakljucaj

        ref = song(song_id)
        with zakljucaj(ref.work_dir):  # kuka na kraju posla ili promjena startne ne smiju biti napola pročitane
            return _get(ref)

    def _get(ref: SongRef):
        # izbor startne analize (spec 2026-12-11-aktivna-analiza): uz pregled i uz 409 „pripremi“
        izbor = {k: v for k, v in _analize(ref, True, getattr(app_state, "model", "?")).items() if k != "preuzeto"}
        if not (ref.dir / "akordi.txt").is_file():  # prvo zalijepi tekst (faza 11)
            return JSONResponse({"error": "Pjesma nema teksta", "priprema": True, "tekst": True, **izbor},
                                status_code=409)
        try:
            data = review_data(ref)
        except (ValueError, FileNotFoundError) as e:
            raise HTTPException(400, str(e))
        if data is None:
            return JSONResponse({"error": "Pregled nije pripremljen", "priprema": True, **izbor}, status_code=409)
        return {**with_words(ref, data), **izbor}

    @router.post("/{route:path}")
    async def post(song_id: str, route: str, request: Request):
        ref = song(song_id)
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "Neispravan JSON")
        if not isinstance(body, dict):
            raise HTTPException(400, "Očekujem JSON objekat")
        if route == "tekst":
            return paste_lyrics(ref, body)
        ref = with_chart(song_id)
        # Rute čitaju audio i znaju poravnavati iznova (desetine sekundi): van petlje događaja, da zvuk i poslovi rade dalje.
        return await run_in_threadpool(handle, ref, route, body)

    def handle(ref: SongRef, route: str, body: dict):
        try:
            if route == "chart/fill":  # samo raspored u editoru; ništa se ne upisuje
                filled, report = fill_lyrics(_text(body, "text"), _text(body, "lyrics"))
                return {"text": filled, "report": report}
            data = body.get("data")
            if not isinstance(data, dict):
                raise HTTPException(400, "Nedostaju podaci pjesme (data)")
            data["song"] = ref.folder  # naziv određuje server, nikad stranica
            handler = _routes(ref, app_state.cfg, body, data).get(route)
            if handler is None:
                raise HTTPException(404, "Nema te adrese")
            out = handler()
            return with_words(ref, out) if isinstance(out, dict) and "lines" in out else out
        except (ValueError, FileNotFoundError, KeyError, TypeError) as e:
            raise HTTPException(400, str(e))

    def paste_lyrics(ref: SongRef, body: dict) -> dict:
        """Zalijepljen tekst bez akorada postaje akordi.txt; akorde poslije predloži model (Pripremi pregled).

        Ne prepisuje akordi.txt koji već ima akorde ni pjesmu s ground truth: to se mijenja u editoru."""
        text = _text(body, "text")
        lyrics = read_lyrics(text)
        if not lyrics.lines:
            raise HTTPException(400, "Tekst nema nijednog stiha")
        if has_chord_rows(text):
            raise HTTPException(400, "Tekst već ima akorde: zalijepi samo tekst, bez redova akorada")
        chart = ref.dir / "akordi.txt"
        if (ref.source.gt / f"{ref.folder}.json").is_file():
            raise HTTPException(409, "Pjesma već ima nacrt u ground_truth: tekst se mijenja u editoru")
        if chart.is_file() and has_chord_rows(chart.read_text(encoding="utf-8")):
            raise HTTPException(409, "akordi.txt već ima akorde: tekst se mijenja u editoru")
        if chart.is_file():
            archive_file(chart, "akordi")
        chart.write_text(text.lstrip(BOM).replace(CRLF, "\n"), encoding="utf-8")
        (ref.work_dir / KANDIDAT).unlink(missing_ok=True)
        return {"stihova": len(lyrics.lines)}

    return router
