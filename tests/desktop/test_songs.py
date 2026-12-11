"""Spisak pjesama, audio i trake s Range, podaci za Player."""
import json
from urllib.parse import quote

import pytest

from desktop.library import resolve
from tests.desktop.conftest import DJ, QUEEN, SMAK, make_client, make_library, write_wav


def url(song_id, *rest):
    return "/".join(["/api/songs", quote(song_id, safe=""), *rest])


@pytest.fixture
def lib(tmp_path):
    s = make_library(tmp_path)
    with make_client(s, dist=tmp_path / "nema") as c:
        yield c, s, tmp_path


def _stems(work_dir, names=("guitar", "vocals", "bass", "drums", "other")):
    for n in names:
        write_wav(work_dir / "stems_model" / f"{n}.wav", seconds=0.1)
    for n in ("bez_gitare", "bez_vokala"):
        write_wav(work_dir / "stems_model" / f"{n}.wav", seconds=0.1)
    (work_dir / "stems_model" / "info.json").write_text(json.dumps({"guitar_share": 0.3, "guitar_model": "becruily"}),
                                                        encoding="utf-8")


def test_songs_list(lib):
    c, _, _ = lib
    songs = c.get("/api/songs").json()["songs"]
    assert [x["id"] for x in songs] == [f"training:{DJ}", f"training:{SMAK}", f"batch2:{QUEEN}"]
    assert songs[1]["akordi"] == "nacrt"


def test_audio_supports_range(lib):
    c, s, root = lib
    size = (root / "training" / SMAK / "audio.wav").stat().st_size
    r = c.get(url(f"training:{SMAK}", "audio"), headers={"Range": "bytes=0-99"})
    assert r.status_code == 206 and len(r.content) == 100
    assert r.headers["content-range"] == f"bytes 0-99/{size}"
    assert r.headers["content-type"].startswith("audio/wav")
    r = c.get(url(f"training:{SMAK}", "audio"), headers={"Range": "bytes=-10"})
    assert r.status_code == 206 and len(r.content) == 10
    r = c.get(url(f"training:{SMAK}", "audio"), headers={"Range": "bytes=999999999-"})
    assert r.status_code == 416
    r = c.get(url(f"training:{SMAK}", "audio"))
    assert r.status_code == 200 and len(r.content) == size


def test_audio_route_with_unicode_id(lib):
    c, _, _ = lib
    r = c.get(url(f"training:{DJ}", "audio"))
    assert r.status_code == 200 and r.headers["content-type"].startswith("audio/mpeg")
    assert c.get(url(f"batch2:{QUEEN}", "audio")).status_code == 200


def test_unknown_song_404(lib):
    c, _, _ = lib
    assert c.get(url("training:nema", "audio")).status_code == 404
    assert c.get(url("training:nema", "player")).status_code == 404
    assert "error" in c.get(url("training:nema", "player")).json()


def test_unknown_stem_404(lib):
    c, s, _ = lib
    _stems(resolve(s, f"training:{SMAK}").work_dir)
    assert c.get(url(f"training:{SMAK}", "stems", "guitar")).status_code == 200
    assert c.get(url(f"training:{SMAK}", "stems", "bez_vokala")).status_code == 200
    for bad in ("audio", "info", "..%2F..%2Fx", "piano"):
        assert c.get(url(f"training:{SMAK}", "stems", bad)).status_code == 404


def test_player_without_stems_plays_original(lib):
    c, _, _ = lib
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    assert d["stems"] == [] and d["audio"] == url(f"batch2:{QUEEN}", "audio")
    assert (d["title"], d["artist"]) == ("You Don't Fool Me", "Queen")


def test_player_without_piano(lib):
    c, s, _ = lib
    _stems(resolve(s, f"training:{SMAK}").work_dir)
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert [x["name"] for x in d["stems"]] == ["guitar", "vocals", "bass", "drums", "other"]
    assert d["stems"][0]["url"] == url(f"training:{SMAK}", "stems", "guitar")
    assert d["guitar_model"] == "becruily"


def test_player_with_piano_keeps_order(lib):
    c, s, _ = lib
    _stems(resolve(s, f"training:{SMAK}").work_dir, ("piano", "other", "guitar", "vocals", "bass", "drums"))
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert [x["name"] for x in d["stems"]] == ["guitar", "vocals", "bass", "drums", "piano", "other"]


def test_player_without_chart_uses_analysis(lib):
    c, s, _ = lib
    ref = resolve(s, f"batch2:{QUEEN}")
    ref.work_dir.mkdir(parents=True)
    (ref.work_dir / "analysis.json").write_text(json.dumps({"key": "D", "tempo": 120.4, "chords": [
        {"c": "D", "s": 0.0, "e": 1.5}, {"c": "A", "s": 1.5, "e": 3.0}]}), encoding="utf-8")
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    assert d["chords_source"] == "analiza" and d["lines"] is None and d["sections"] == []
    assert [(x["c"], x["s"], x["e"]) for x in d["chords"]] == [("D", 0.0, 1.5), ("A", 1.5, 3.0)]
    assert d["key"] == "D" and d["tempo"] == 120


def test_player_nothing(lib):
    c, _, _ = lib
    d = c.get(url(f"training:{DJ}", "player")).json()
    assert d["chords"] == [] and d["chords_source"] is None and d["lines"] is None
    assert d["words"] is None


def test_player_with_draft(lib):
    c, s, root = lib
    gt = {"song": SMAK, "source": "tekst", "transpose": 0, "reviewed": False,
          "chords": [{"c": "Am", "s": 0.0, "e": 0.5}, {"c": "C", "s": 0.5, "e": 1.0}],
          "sections": [{"name": "Strofa", "s": 0.0, "e": 1.0, "instrumental": False}],
          "beat_grid": [], "align": {}, "pending": [1], "secs": [0, 0], "deleted": 0}
    (root / "ground_truth" / f"{SMAK}.json").write_text(json.dumps(gt), encoding="utf-8")
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert d["chords_source"] == "ground_truth"
    assert [x["c"] for x in d["chords"]] == ["Am", "C"] and d["chords"][1]["flag"] is True
    assert d["lines"] and d["lines"][0]["name"] == "Strofa"
    assert d["sections"][0]["name"] == "Strofa"
    assert d["words"] is None  # nema tekst.txt ni rijeci.json


def test_player_words_from_rijeci(lib):
    from tools.groundtruth import TEKST
    from tools.tekst_pjesme import lyrics_sha, read_lyrics
    c, s, root = lib
    gt = {"song": SMAK, "source": "tekst", "transpose": 0, "reviewed": False,
          "chords": [{"c": "Am", "s": 0.0, "e": 0.5}, {"c": "C", "s": 0.5, "e": 1.0}],
          "sections": [{"name": "Strofa", "s": 0.0, "e": 1.0, "instrumental": False}],
          "beat_grid": [], "align": {}, "pending": [], "secs": [0, 0], "deleted": 0}
    (root / "ground_truth" / f"{SMAK}.json").write_text(json.dumps(gt), encoding="utf-8")
    text = "la la\n"
    (root / "training" / SMAK / TEKST).write_text(text, encoding="utf-8")
    work = resolve(s, f"training:{SMAK}").work_dir
    work.mkdir(parents=True, exist_ok=True)
    words = [{"line": 0, "i": 0, "s": 0.1, "e": 0.3, "p": 0.9}, {"line": 0, "i": 1, "s": 0.5, "e": 0.8, "p": 0.2}]
    (work / "rijeci.json").write_text(json.dumps({"tekst_sha": lyrics_sha(read_lyrics(text)), "words": words}),
                                      encoding="utf-8")
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert d["words"] == [[[{"s": 0.1, "e": 0.3, "p": 0.9, "izvor": "whisper"}, {"s": 0.5, "e": 0.8, "p": 0.2, "izvor": "whisper"}]]]
    assert d["words_notice"] is None


def test_player_words_notice_i_zatvori(lib):
    from tools.groundtruth import TEKST
    from tools.tekst_pjesme import lyrics_sha, read_lyrics
    c, s, root = lib
    gt = {"song": SMAK, "source": "tekst", "transpose": 0, "reviewed": False,
          "chords": [{"c": "Am", "s": 0.0, "e": 1.0}],
          "sections": [{"name": "Strofa", "s": 0.0, "e": 1.0, "instrumental": False}],
          "beat_grid": [], "align": {}, "pending": [], "secs": [0, 0], "deleted": 0}
    (root / "ground_truth" / f"{SMAK}.json").write_text(json.dumps(gt), encoding="utf-8")
    text = "la la\n"
    (root / "training" / SMAK / TEKST).write_text(text, encoding="utf-8")
    work = resolve(s, f"training:{SMAK}").work_dir
    work.mkdir(parents=True, exist_ok=True)
    words = [{"line": 0, "i": 0, "s": 0.1, "e": 0.3, "p": 0.9}, {"line": 0, "i": 1, "s": 0.9, "e": 0.8, "p": 0.2}]
    (work / "rijeci.json").write_text(json.dumps({"tekst_sha": lyrics_sha(read_lyrics(text)), "words": words}),
                                      encoding="utf-8")
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert d["words"] == [[[{"s": 0.1, "e": 0.3, "p": 0.9, "izvor": "whisper"}, None]]]
    assert d["words_notice"] == {"vrsta": "rijeci", "verzija": None, "vraceno": 0, "procjena": 1}
    r = c.post(url(f"training:{SMAK}", "rijeci", "poruka", "zatvori"), json={})
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert c.get(url(f"training:{SMAK}", "player")).json()["words_notice"] is None
    assert c.post(url("training:nema", "rijeci", "poruka", "zatvori"), json={}).status_code == 404


def test_player_sends_notes_bass_beats(lib):
    c, s, _ = lib
    ref = resolve(s, f"batch2:{QUEEN}")
    ref.work_dir.mkdir(parents=True)
    (ref.work_dir / "analysis.json").write_text(json.dumps({"chords": [{"c": "D", "s": 0.0, "e": 2.0}],
        "beats": [0.5, 1.0, 1.5],
        "notes": [{"s": 0.1, "e": 0.4, "p": 62, "str": 3, "fret": 7, "gp": 62}, {"s": 0.5, "e": 0.6, "p": 30}],
        "bass": [{"s": 0.0, "e": 0.5, "p": 38, "str": 1, "fret": 5, "gp": 50}]}), encoding="utf-8")
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    # nota bez žice/praga ispada; stari analysis.json nema c, pa je nota sigurna (c = 1)
    assert d["notes"] == [{"s": 0.1, "e": 0.4, "p": 62, "gp": 62, "str": 3, "fret": 7, "c": 1.0}]
    assert d["bass"] == [{"s": 0.0, "e": 0.5, "p": 38, "gp": 50, "str": 1, "fret": 5, "c": 1.0}]  # stvarni i gitarski ton
    assert d["beats"] == [0.5, 1.0, 1.5] and d["analiza"] is True


def _draft(root, beat_grid=()):
    gt = {"song": SMAK, "source": "tekst", "transpose": 0, "reviewed": False,
          "chords": [{"c": "Am", "s": 0.0, "e": 0.5}, {"c": "C", "s": 0.5, "e": 1.0}],
          "sections": [{"name": "Strofa", "s": 0.0, "e": 1.0, "instrumental": False}],
          "beat_grid": list(beat_grid), "align": {}, "pending": [1], "secs": [0, 0], "deleted": 0}
    (root / "ground_truth" / f"{SMAK}.json").write_text(json.dumps(gt), encoding="utf-8")


def test_player_draft_without_analysis_has_empty_layers(lib):
    c, _, root = lib
    _draft(root)
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert d["chords_source"] == "ground_truth"
    assert d["notes"] == [] and d["bass"] == [] and d["beats"] == [] and d["analiza"] is False


def test_player_beats_prefer_draft_grid(lib):
    c, s, root = lib
    _draft(root, beat_grid=[0.0, 0.5])
    ref = resolve(s, f"training:{SMAK}")
    ref.work_dir.mkdir(parents=True)
    (ref.work_dir / "analysis.json").write_text(json.dumps({"beats": [9.0], "notes": [], "bass": []}), encoding="utf-8")
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert d["beats"] == [0.0, 0.5] and d["analiza"] is True  # isti izvor kao objava (desktop/objava.song_source)


LEAD = {"s": 0.2, "e": 0.5, "p": 64, "gp": 64, "str": 5, "fret": 0, "c": 0.4}


def _analysis(ref, **extra):
    ref.work_dir.mkdir(parents=True, exist_ok=True)
    an = {"chords": [], "beats": [], "notes": [], "bass": [], **extra}
    (ref.work_dir / "analysis.json").write_text(json.dumps(an), encoding="utf-8")


def _gp(ref, uspjelo=True):
    gp = {"verzija": 1, "pomak": 0, "uspjelo": uspjelo, "taktovi": [], "trake": [
        {"idx": 3, "naziv": "Bass", "uloga": "bas", "stim": [28, 33, 38, 43], "notes": [{"s": 0, "e": 1, "p": 40,
                                                                                       "str": 0, "fret": 12}]},
        {"idx": 2, "naziv": "Solo", "uloga": "lead", "stim": [40, 45, 50, 55, 59, 64], "notes": [
            {"s": 0.0, "e": 0.5, "p": 64, "str": 5, "fret": 0}, {"s": 1.0, "e": 1.5, "p": 66, "str": 5, "fret": 2,
                                                                "ok": False}]}]}
    (ref.work_dir / "gp_poravnat.json").write_text(json.dumps(gp), encoding="utf-8")


def test_player_data_lead_and_confidence(lib):
    c, s, _ = lib
    ref = resolve(s, f"batch2:{QUEEN}")
    _analysis(ref, lead=[LEAD], notes=[{**LEAD, "c": 0.9}], nesigurno={"vokal": 0.3, "lead": 0.5})
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    assert d["lead"] == [LEAD]
    assert d["notes"][0]["c"] == 0.9
    assert d["nesigurno"] == {"vokal": 0.3, "lead": 0.5, "ritam": 0.0}


def test_old_analysis_without_lead(lib):
    c, s, _ = lib
    _analysis(resolve(s, f"batch2:{QUEEN}"))
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    assert d["lead"] == [] and d["nesigurno"] == {"vokal": 0.0, "lead": 0.0, "ritam": 0.0}
    assert "gp" not in d


def test_gp_only_for_admin(lib):
    from desktop.player import player_data

    _, s, _ = lib
    ref = resolve(s, f"batch2:{QUEEN}")
    _analysis(ref)
    _gp(ref)
    assert "gp" not in player_data(ref)
    gp = player_data(ref, admin=True)["gp"]
    assert [t["naziv"] for t in gp] == ["Solo", "Bass"]  # lead prvi
    assert gp[0]["uloga"] == "lead"
    _gp(ref, uspjelo=False)
    assert "gp" not in player_data(ref, admin=True)


def test_gp_skips_bad_bars(lib):
    from desktop.player import player_data

    _, s, _ = lib
    ref = resolve(s, f"batch2:{QUEEN}")
    _analysis(ref)
    _gp(ref)
    [solo, _] = player_data(ref, admin=True)["gp"]
    assert solo["notes"] == [{"s": 0.0, "e": 0.5, "p": 64, "gp": 64, "str": 5, "fret": 0, "c": 1.0}]


def test_player_route_sends_gp_in_admin(lib):
    c, s, _ = lib
    ref = resolve(s, f"batch2:{QUEEN}")
    _analysis(ref)
    _gp(ref)
    assert [t["naziv"] for t in c.get(url(f"batch2:{QUEEN}", "player")).json()["gp"]] == ["Solo", "Bass"]


RIT = {"s": 0.0, "e": 0.4, "p": 52, "gp": 52, "str": 2, "fret": 2, "c": 0.9}


def _gitare():
    lay = lambda i, naziv, uloga, traka, notes: {"id": i, "naziv": naziv, "uloga": uloga, "traka": traka,  # noqa: E731
                                                 "notes": notes}
    return {"zadano": "stereo", "izvori": {
        "note": {"slojevi": [lay("lead", "Lead gitara", "lead", "guitar", [LEAD]),
                             lay("ritam", "Ritam gitara", "ritam", "guitar", [RIT])]},
        "stereo": {"slojevi": [lay("lead", "Lead gitara", "lead", "guitar_b", [LEAD]),
                               lay("ritam", "Ritam gitara", "ritam", "guitar_a", [{**RIT, "c": "x"}, RIT])]}}}


def test_player_data_ritam_and_sources(lib):
    c, s, _ = lib
    _analysis(resolve(s, f"batch2:{QUEEN}"), lead=[LEAD], ritam=[RIT], gitare=_gitare(),
              nesigurno={"vokal": 0.3, "lead": 0.5, "ritam": 0.4})
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    assert d["ritam"] == [RIT]
    assert d["nesigurno"]["ritam"] == 0.4
    assert d["gitare"]["zadano"] == "stereo"
    st = d["gitare"]["izvori"]["stereo"]["slojevi"]
    assert [(x["id"], x["traka"]) for x in st] == [("lead", "guitar_b"), ("ritam", "guitar_a")]
    assert st[1]["notes"] == [RIT]  # loša nota se preskače kao i drugdje
    assert d["stara_gitara"] is False


def test_old_lead_marks_stara_gitara(lib):
    c, s, _ = lib
    _analysis(resolve(s, f"batch2:{QUEEN}"), lead=[LEAD])
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    assert d["stara_gitara"] is True and d["ritam"] == [] and d["gitare"] is None


def test_stereo_stems_served(lib):
    c, s, _ = lib
    ref = resolve(s, f"batch2:{QUEEN}")
    _stems(ref.work_dir, ("guitar", "guitar_a", "guitar_b", "vocals", "bass", "drums", "other"))
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    names = [x["name"] for x in d["stems"]]
    assert names[:3] == ["guitar", "guitar_a", "guitar_b"]
    assert c.get(url(f"batch2:{QUEEN}", "stems", "guitar_a")).status_code == 200


# --- faza 11 C: glavni i prateći vokal, SW klavir ---

def test_player_sends_lead_and_back_instead_of_vocals(lib):
    c, s, _ = lib
    _stems(resolve(s, f"training:{SMAK}").work_dir, ("guitar", "vocals", "vocals_lead", "vocals_back", "bass", "drums", "other"))
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert [x["name"] for x in d["stems"]] == ["guitar", "vocals_lead", "vocals_back", "bass", "drums", "other"]
    assert c.get(url(f"training:{SMAK}", "stems", "vocals_back")).status_code == 200


def test_player_half_vocals_falls_back_to_vocals(lib):
    c, s, _ = lib
    _stems(resolve(s, f"training:{SMAK}").work_dir, ("guitar", "vocals", "vocals_lead", "bass", "drums", "other"))
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert [x["name"] for x in d["stems"]] == ["guitar", "vocals", "bass", "drums", "other"]


def test_player_dodaci_admin_and_user(lib, tmp_path):
    from desktop.player import player_data
    from tools import razdvoji

    _, s, _ = lib
    ref = resolve(s, f"training:{SMAK}")
    models = tmp_path / "modeli"
    models.mkdir()
    for n in (razdvoji.KARAOKE_CKPT, razdvoji.KARAOKE_YAML, razdvoji.SW_CKPT, razdvoji.SW_YAML):
        (models / n).write_text("x")
    assert player_data(ref, admin=True, models=models)["dodaci"] == {"vokali": False, "klavir": False, "gitare": False, "becruily": False, "tekst": False}  # nema traka
    _stems(ref.work_dir)
    assert player_data(ref, admin=True, models=models)["dodaci"] == {"vokali": True, "klavir": True, "gitare": True, "becruily": False, "tekst": False}
    assert player_data(ref, admin=False)["dodaci"] == {"vokali": False, "klavir": False, "gitare": False, "becruily": False, "tekst": False}
    (ref.work_dir / "stems_model" / "info.json").write_text(json.dumps({"vokali": "anvuew", "klavir": "sw"}))
    d = player_data(ref, admin=True, models=models)
    assert d["dodaci"] == {"vokali": False, "klavir": False, "gitare": True, "becruily": False, "tekst": False} and (d["vokali"], d["klavir"]) == ("anvuew", "sw")
    (models / razdvoji.SW_CKPT).unlink()
    (ref.work_dir / "stems_model" / "info.json").write_text("{}")
    assert player_data(ref, admin=True, models=models)["dodaci"] == {"vokali": True, "klavir": False, "gitare": True, "becruily": False, "tekst": False}


# --- aktivna analiza (spec 2026-12-11-aktivna-analiza) ---
GT = {"song": SMAK, "source": "tekst", "transpose": 0, "reviewed": False,
      "chords": [{"c": "Am", "s": 0.0, "e": 0.5}, {"c": "C", "s": 0.5, "e": 1.0}],
      "sections": [{"name": "Strofa", "s": 0.0, "e": 1.0, "instrumental": False}],
      "beat_grid": [], "align": {}, "pending": [], "secs": [0, 0], "deleted": 0}
LEAD2 = {"s": 0.5, "e": 1.0, "p": 64, "gp": 64, "str": 5, "fret": 0, "c": 1.0}


def _nivo(ref, nivo, chord, lead=None, note=False, glavni=False):
    """Analiza nivoa u work/ (aktivna), pa sačuvana kopija."""
    from desktop.analize import sacuvaj

    import shutil
    shutil.rmtree(ref.work_dir / "stems_model", ignore_errors=True)
    (ref.work_dir / "note_gitare.json").unlink(missing_ok=True)
    _stems(ref.work_dir)
    if glavni:
        for n in ("vocals_lead", "vocals_back"):
            write_wav(ref.work_dir / "stems_model" / f"{n}.wav", seconds=0.1)
    _analysis(ref, chords=[{"c": chord, "s": 0.0, "e": 1.0}], lead=lead or [],
              **({"gitare": {"zadano": "note", "izvori": {"note": {"slojevi": [
                  {"id": "lead", "naziv": "Lead", "notes": lead}]}}}} if lead else {}))
    if note:
        (ref.work_dir / "note_gitare.json").write_text("{}", encoding="utf-8")
    sacuvaj(ref.work_dir, nivo, "v4")


def _dvije(s, root, nacrt=True):
    """Pjesma s Dubokom (note gitara, glavni vokal) i Brzom; aktivna Duboka, startna Duboka."""
    from desktop.analize import postavi, vrati

    ref = resolve(s, f"training:{SMAK}")
    _nivo(ref, "brza", "E")
    _nivo(ref, "duboka", "Am", lead=[LEAD2], note=True, glavni=True)
    postavi(ref.work_dir, aktivna="duboka", osnova="duboka" if nacrt else None, preuzeto={})
    vrati(ref.work_dir, "duboka")
    if nacrt:
        (root / "ground_truth" / f"{SMAK}.json").write_text(json.dumps(GT), encoding="utf-8")
    return ref


def test_player_aktivna_je_osnova_pokazuje_nacrt(lib):
    c, s, root = lib
    _dvije(s, root)
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert d["chords_source"] == "ground_truth" and d["aktivna"] == "duboka" and d["osnova"] == "duboka"
    assert [(a["nivo"], a["startna"]) for a in d["analize"]] == [("duboka", True), ("brza", False)]
    assert {"datum", "model", "dodaci"} <= set(d["analize"][0])


def test_player_aktivna_nije_osnova_pokazuje_analizu(lib):
    c, s, root = lib
    _dvije(s, root)
    r = c.post(url(f"training:{SMAK}", "aktivna"), json={"nivo": "brza"})
    assert r.status_code == 200
    d = r.json()
    assert d["aktivna"] == "brza" and d["chords_source"] == "analiza" and [x["c"] for x in d["chords"]] == ["E"]


def test_player_preuzeto_i_lead_iz_druge(lib):
    c, s, root = lib
    _dvije(s, root)
    d = c.post(url(f"training:{SMAK}", "aktivna"), json={"nivo": "brza"}).json()
    assert d["preuzeto"] == [{"sta": "note gitara", "iz": "duboka"}, {"sta": "glavni vokal", "iz": "duboka"}]
    assert d["lead"] == [LEAD2] and d["gitare"] is not None


def test_player_prenese_staru_pjesmu(lib):
    c, s, root = lib
    ref = resolve(s, f"training:{SMAK}")
    _stems(ref.work_dir)  # info: becruily → Duboka
    _analysis(ref, chords=[{"c": "D", "s": 0.0, "e": 1.0}])
    d = c.get(url(f"training:{SMAK}", "player")).json()
    assert [a["nivo"] for a in d["analize"]] == ["duboka"] and d["aktivna"] == "duboka"
    assert (ref.work_dir / "analize" / "duboka" / "analiza.json").is_file()


def test_player_pjesma_bez_analize(lib):
    c, _, _ = lib
    d = c.get(url(f"training:{DJ}", "player")).json()
    assert d["analize"] == [] and d["aktivna"] is None and d["osnova"] is None and d["preuzeto"] == []


def test_aktivna_ruta_409_dok_radi_posao(lib, tmp_path):
    from desktop.jobs import JobQueue
    from tests.desktop.test_jobs import script, waits_for, wait_for

    _, s, root = lib
    ref = _dvije(s, root)
    q = JobQueue(root, commands=lambda kind, r, rt, **kw: [("rijeci", script(waits_for(root / "kraj")))])
    with make_client(s, dist=root / "nema", jobs=q) as c:
        j = q.submit("rijeci", ref)
        assert wait_for(lambda: j.state == "radi")
        before = (ref.work_dir / "analysis.json").read_bytes()
        r = c.post(url(f"training:{SMAK}", "aktivna"), json={"nivo": "brza"})
        (root / "kraj").write_text("")
        assert r.status_code == 409 and (ref.work_dir / "analysis.json").read_bytes() == before
    q.shutdown()


def test_aktivna_ruta_404_i_400(lib):
    c, s, root = lib
    _dvije(s, root)
    assert c.post(url(f"training:{SMAK}", "aktivna"), json={"nivo": "srednja"}).status_code == 404
    assert c.post(url(f"training:{SMAK}", "aktivna"), json={"nivo": "xyz"}).status_code == 400
    assert c.post(url(f"training:{SMAK}", "aktivna"), json={}).status_code == 400


# --- Dodaj tekst (spec 2026-12-11-dodaj-tekst): player čita prijedlog kad nema nacrta ---
KAND = {"song": DJ, "source": "model", "transpose": 0, "reviewed": False,
        "chords": [{"c": "Am", "s": 0.0, "e": 0.5, "flag": True}, {"c": "C", "s": 0.5, "e": 1.0, "flag": False}],
        "sections": [{"name": "Strofa", "s": 0.0, "e": 1.0, "instrumental": False}], "beat_grid": [0.0, 0.5]}


def _prijedlog(ref, kandidat=True, chart="[Strofa]\nAm      C\nprvi red\n"):
    ref.work_dir.mkdir(parents=True, exist_ok=True)
    (ref.dir / "akordi.txt").write_text(chart, encoding="utf-8")
    if kandidat:
        (ref.work_dir / "pregled_kandidat.json").write_text(json.dumps(KAND) if kandidat is True else kandidat,
                                                           encoding="utf-8")


def test_player_prijedlog_kad_nema_nacrta(lib):
    c, s, _ = lib
    ref = resolve(s, f"training:{DJ}")
    _analysis(ref, chords=[{"c": "E", "s": 0.0, "e": 1.0}])
    _prijedlog(ref)
    d = c.get(url(f"training:{DJ}", "player")).json()
    assert d["chords_source"] == "prijedlog" and d["lines"] and d["lines"][0]["name"] == "Strofa"
    assert [x["c"] for x in d["chords"]] == ["Am", "C"] and d["chords"][0]["flag"] is True
    assert d["chords"][1]["confirmed"] is False and d["beats"] == [0.0, 0.5]


def test_player_nacrt_ima_prednost_pred_prijedlogom(lib):
    c, s, root = lib
    ref = resolve(s, f"training:{SMAK}")
    _prijedlog(ref, chart=(ref.dir / "akordi.txt").read_text(encoding="utf-8"))
    (root / "ground_truth" / f"{SMAK}.json").write_text(json.dumps(GT), encoding="utf-8")
    assert c.get(url(f"training:{SMAK}", "player")).json()["chords_source"] == "ground_truth"


def test_player_prijedlog_samo_tekst_bez_pripreme(lib):
    c, s, _ = lib
    ref = resolve(s, f"training:{DJ}")
    _analysis(ref, chords=[{"c": "E", "s": 0.0, "e": 1.0}])
    _prijedlog(ref, kandidat=False, chart="[Strofa]\nprvi red\n")
    d = c.get(url(f"training:{DJ}", "player")).json()
    assert d["chords_source"] == "analiza" and d["lines"] is None


def test_player_prijedlog_pokvaren_kandidat(lib):
    c, s, _ = lib
    ref = resolve(s, f"training:{DJ}")
    _analysis(ref, chords=[{"c": "E", "s": 0.0, "e": 1.0}])
    _prijedlog(ref, kandidat="{")
    assert c.get(url(f"training:{DJ}", "player")).json()["chords_source"] == "analiza"


def test_player_prijedlog_samo_na_startnoj(lib):
    from desktop.analize import postavi

    c, s, _ = lib
    ref = resolve(s, f"training:{DJ}")
    _nivo(ref, "brza", "E")
    _nivo(ref, "duboka", "Am")
    postavi(ref.work_dir, aktivna="brza", osnova="duboka", preuzeto={})
    _prijedlog(ref)
    assert c.get(url(f"training:{DJ}", "player")).json()["chords_source"] == "analiza"


def test_dodaci_tekst(lib, tmp_path):
    from desktop.player import player_data

    _, s, root = lib
    ref = resolve(s, f"training:{DJ}")
    models = tmp_path / "modeli"
    models.mkdir()
    assert player_data(ref, admin=True, models=models)["dodaci"]["tekst"] is False  # trake nisu gotove
    _stems(ref.work_dir)
    assert player_data(ref, admin=True, models=models)["dodaci"]["tekst"] is True  # nema akordi.txt
    assert player_data(ref, admin=False)["dodaci"]["tekst"] is False
    (ref.dir / "akordi.txt").write_text("[Strofa]\nprvi red\n", encoding="utf-8")
    assert player_data(ref, admin=True, models=models)["dodaci"]["tekst"] is True  # samo tekst: zalijepi ponovo
    _prijedlog(ref)
    assert player_data(ref, admin=True, models=models)["dodaci"]["tekst"] is False  # tekst već teče
    (ref.work_dir / "pregled_kandidat.json").unlink()
    (root / "ground_truth" / f"{DJ}.json").write_text("{}", encoding="utf-8")
    assert player_data(ref, admin=True, models=models)["dodaci"]["tekst"] is False  # nacrt: tekst ide u editoru
