"""Faza 11: poravnanje riječi (bez pravog Whisper modela: lažni poravnjivač)."""
import json
from types import SimpleNamespace as W

import numpy as np

from tools import poravnaj_tekst as pt
from tools.tekst_pjesme import lyrics_sha, read_lyrics


def _w(word, s, e, p=0.9):
    return W(word=word, start=s, end=e, probability=p)


def test_map_words_by_letters_with_split_and_punctuation():
    lines = ["Ljudi, nije fer", "Čovek živi"]
    ws = [_w(" Lju", 1.0, 1.2), _w("di", 1.2, 1.5, 0.4), _w(" nije", 1.6, 2.0), _w(" fer!", 2.0, 2.5),
          _w(" Čovekživi", 3.0, 4.0)]
    out = pt.map_words(ws, lines, offset=10.0)
    assert [(w["line"], w["i"]) for w in out] == [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1)]
    assert out[0] == {"line": 0, "i": 0, "s": 11.0, "e": 11.5, "p": 0.4}  # spojeno iz dva dijela, min sigurnost
    assert out[3]["s"] == 13.0 and out[4]["e"] == 14.0


def _loud(seconds, quiet=()):
    y = np.full(int(seconds * pt.SR), 0.3, dtype=np.float32)
    for a, b in quiet:
        y[int(a * pt.SR):int(b * pt.SR)] = 0.0
    return y


def test_suspicious_rules():
    y = _loud(20, quiet=[(10, 20)])
    db = pt.vocal_db(y)
    ref = float(np.percentile(db, 90))
    good = [{"s": 1.0, "e": 1.5, "p": 0.8}, {"s": 1.6, "e": 2.0, "p": 0.8}]
    assert not pt.suspicious(good, db, ref)
    assert pt.suspicious([], db, ref)
    assert pt.suspicious([dict(w, e=w["s"]) for w in good], db, ref)          # bez trajanja
    assert pt.suspicious([dict(w, p=0.01) for w in good], db, ref)            # bez sigurnosti
    assert pt.suspicious([dict(w, s=w["s"] + 11, e=w["e"] + 11) for w in good], db, ref)  # tih vokal
    assert pt.suspicious([good[0], {"s": 6.0, "e": 6.5, "p": 0.8}], db, ref)  # rupa > 3 s


def test_realign_suspicious_uses_window_between_good_lines():
    lines = ["prvi stih", "drugi stih", "treći stih"]
    y = _loud(30)
    words = [{"line": 0, "i": 0, "s": 1.0, "e": 1.5, "p": 0.9}, {"line": 0, "i": 1, "s": 1.6, "e": 2.0, "p": 0.9},
             {"line": 1, "i": 0, "s": 25.0, "e": 25.0, "p": 0.0}, {"line": 1, "i": 1, "s": 25.0, "e": 25.0, "p": 0.0},
             {"line": 2, "i": 0, "s": 20.0, "e": 20.5, "p": 0.9}, {"line": 2, "i": 1, "s": 20.6, "e": 21.0, "p": 0.9}]
    calls = []

    def fake(seg, lns):
        calls.append((len(seg) / pt.SR, lns))
        return [_w("drugi", 5.0, 5.5), _w("stih", 5.6, 6.0)]

    out, again = pt.realign_suspicious(words, lines, y, fake)
    assert calls == [(18.0, ["drugi stih"])] and again == [[1, 1, 2.0, 20.0]]
    assert [w for w in out if w["line"] == 1] == [{"line": 1, "i": 0, "s": 7.0, "e": 7.5, "p": 0.9},
                                                   {"line": 1, "i": 1, "s": 7.6, "e": 8.0, "p": 0.9}]


def test_main_skips_when_word_times_are_current(tmp_path, capsys):
    song = "Pjesma"
    (tmp_path / "training" / song).mkdir(parents=True)
    (tmp_path / "work" / song).mkdir(parents=True)
    text = "prvi stih\ndrugi stih\n"
    (tmp_path / "training" / song / "akordi.txt").write_text(text, encoding="utf-8")
    out = tmp_path / "work" / song / "rijeci.json"
    out.write_text(json.dumps({"tekst_sha": lyrics_sha(read_lyrics(text)), "model": "medium", "words": []}))
    args = [song, "--training", str(tmp_path / "training"), "--work", str(tmp_path / "work"), "--progress"]
    assert pt.main(args) == 0  # ne učitava Whisper: vremena su za isti tekst i model
    assert '"rijeci"' in capsys.readouterr().out
    (tmp_path / "training" / song / "akordi.txt").write_text(text + "treći\n", encoding="utf-8")
    assert pt.main(args) == 1  # tekst se promijenio, a vokalne trake nema
    assert "vokalne trake" in capsys.readouterr().err


def test_vocal_path_prefers_model_stems(tmp_path):
    (tmp_path / "stems").mkdir()
    (tmp_path / "stems" / "vocals.wav").write_text("")
    assert pt.vocal_path(tmp_path).parent.name == "stems"
    (tmp_path / "stems_model").mkdir()
    (tmp_path / "stems_model" / "vocals.wav").write_text("")
    assert pt.vocal_path(tmp_path).parent.name == "stems_model"


def _song(tmp_path, text="prvi stih\ndrugi stih\n"):
    song = "Pjesma"
    (tmp_path / "training" / song).mkdir(parents=True)
    (tmp_path / "work" / song).mkdir(parents=True)
    (tmp_path / "training" / song / "akordi.txt").write_text(text, encoding="utf-8")
    args = [song, "--training", str(tmp_path / "training"), "--work", str(tmp_path / "work")]
    return read_lyrics(text), tmp_path / "work" / song, args


def _data(lyr, s=1.0):
    return {"tekst_sha": lyrics_sha(lyr), "model": "medium", "words": [{"line": 0, "i": 0, "s": s, "e": 1.5, "p": 0.9}]}


def test_is_current_ne_prihvata_lose_rijeci(tmp_path):
    lyr, work, _ = _song(tmp_path)
    (work / "rijeci.json").write_text(json.dumps(_data(lyr, s=2.0)), encoding="utf-8")  # s > e
    assert not pt.is_current(work / "rijeci.json", lyr, "medium")
    (work / "rijeci.json").write_text(json.dumps(_data(lyr)), encoding="utf-8")
    assert pt.is_current(work / "rijeci.json", lyr, "medium")


def test_main_cuva_osteceni_fajl(tmp_path, monkeypatch):
    from tools.rijeci import ARHIVA
    lyr, work, args = _song(tmp_path)
    (work / "rijeci.json").write_text("{pola", encoding="utf-8")
    monkeypatch.setattr(pt, "vocal_path", lambda w: w / "vocals.wav")
    monkeypatch.setattr(pt, "align_song", lambda *a, **k: _data(lyr))
    assert pt.main(args) == 0
    kept = [x for x in (work / ARHIVA).iterdir() if x.name.startswith("ostecen-")]
    assert len(kept) == 1 and kept[0].read_text(encoding="utf-8") == "{pola"
    assert json.loads((work / "rijeci.json").read_text(encoding="utf-8")) == {**_data(lyr), "vokal_traka": "cijeli"}


def test_main_odbije_neispravan_izlaz(tmp_path, monkeypatch, capsys):
    lyr, work, args = _song(tmp_path)
    old = json.dumps({**_data(lyr), "model": "small"})
    (work / "rijeci.json").write_text(old, encoding="utf-8")
    monkeypatch.setattr(pt, "vocal_path", lambda w: w / "vocals.wav")
    monkeypatch.setattr(pt, "align_song", lambda *a, **k: _data(lyr, s=float("nan")))
    assert pt.main(args) == 1
    assert "Greška" in capsys.readouterr().err
    assert (work / "rijeci.json").read_text(encoding="utf-8") == old


def test_main_cuva_rucno(tmp_path, monkeypatch):
    lyr, work, args = _song(tmp_path)
    rucno = {"line": 1, "i": 0, "s": 4.0, "e": 4.4, "p": 0.9, "rucno": True}
    old = {**_data(lyr), "model": "small", "words": [{"line": 0, "i": 0, "s": 0.5, "e": 0.9, "p": 0.8}, rucno]}
    (work / "rijeci.json").write_text(json.dumps(old), encoding="utf-8")
    new_words = [{"line": 0, "i": 0, "s": 1.0, "e": 1.5, "p": 0.9}, {"line": 1, "i": 0, "s": 3.0, "e": 3.5, "p": 0.9},
                 {"line": 1, "i": 1, "s": 5.0, "e": 5.5, "p": 0.9}]
    monkeypatch.setattr(pt, "vocal_path", lambda w: w / "vocals.wav")
    monkeypatch.setattr(pt, "align_song", lambda *a, **k: {**_data(lyr), "words": [dict(x) for x in new_words]})
    assert pt.main(args) == 0
    words = json.loads((work / "rijeci.json").read_text(encoding="utf-8"))["words"]
    assert words == [new_words[0], rucno, new_words[2]]


def test_main_ne_uzima_rucno_za_drugi_tekst(tmp_path, monkeypatch):
    lyr, work, args = _song(tmp_path)
    old = {**_data(lyr), "tekst_sha": "drugi", "words": [{"line": 0, "i": 0, "s": 9.0, "e": 9.5, "p": 1.0, "rucno": True}]}
    (work / "rijeci.json").write_text(json.dumps(old), encoding="utf-8")
    monkeypatch.setattr(pt, "vocal_path", lambda w: w / "vocals.wav")
    monkeypatch.setattr(pt, "align_song", lambda *a, **k: _data(lyr))
    assert pt.main(args) == 0
    assert json.loads((work / "rijeci.json").read_text(encoding="utf-8")) == {**_data(lyr), "vokal_traka": "cijeli"}


def test_vocal_path_glavni_vokal(tmp_path):
    """Faza 11 C: glavni vokal (bez pratećih) je bolji za poravnanje teksta; cijeli vokal je rezerva."""
    (tmp_path / "stems_model").mkdir()
    (tmp_path / "stems_model" / "vocals.wav").write_text("")
    assert pt.vocal_path(tmp_path).name == "vocals.wav"
    (tmp_path / "stems_model" / "vocals_lead.wav").write_text("")
    assert pt.vocal_path(tmp_path).name == "vocals_lead.wav"
    assert pt.vocal_path(tmp_path, glavni=False).name == "vocals.wav"


def test_main_pise_koja_je_vokalna_traka(tmp_path, monkeypatch):
    lyr, work, args = _song(tmp_path)
    monkeypatch.setattr(pt, "vocal_path", lambda w: w / "stems_model" / "vocals_lead.wav")
    monkeypatch.setattr(pt, "align_song", lambda *a, **k: _data(lyr))
    assert pt.main(args) == 0
    assert json.loads((work / "rijeci.json").read_text(encoding="utf-8"))["vokal_traka"] == "glavni"
    monkeypatch.setattr(pt, "vocal_path", lambda w: w / "stems" / "vocals.wav")
    assert pt.main(args + ["--ponovo"]) == 0
    assert json.loads((work / "rijeci.json").read_text(encoding="utf-8"))["vokal_traka"] == "cijeli"


def test_main_ponovo_racuna_iako_je_aktuelno(tmp_path, monkeypatch):
    lyr, work, args = _song(tmp_path)
    (work / "rijeci.json").write_text(json.dumps(_data(lyr)), encoding="utf-8")
    calls = []
    monkeypatch.setattr(pt, "vocal_path", lambda w: w / "vocals.wav")
    monkeypatch.setattr(pt, "align_song", lambda *a, **k: calls.append(1) or _data(lyr, s=0.5))
    assert pt.main(args) == 0 and calls == []
    assert pt.main(args + ["--ponovo"]) == 0 and calls == [1]


def test_main_cita_tekst_txt_kad_akordi_imaju_akorde(tmp_path, monkeypatch):
    lyr, work, args = _song(tmp_path, text="[Strofa]\nAm      C\nprvi stih\n")
    args = args + ["--tekst"]
    seen = []
    monkeypatch.setattr(pt, "vocal_path", lambda w: w / "vocals.wav")
    monkeypatch.setattr(pt, "align_song", lambda l, *a, **k: seen.append(l.lines) or _data(l))
    assert pt.main(args) == 1  # nema tekst.txt
    (tmp_path / "training" / "Pjesma" / "tekst.txt").write_text("[Strofa]\nprvi stih\n", encoding="utf-8")
    assert pt.main(args) == 0 and seen == [["prvi stih"]]


def test_main_radi_bez_engine_paketa(tmp_path):
    """.venv-tekst nema mir_eval (engine.evaluate): poravnanje teksta ga ne smije uvoziti."""
    import subprocess
    import sys
    lyr, work, args = _song(tmp_path, text="[Strofa]\nAm      C\nprvi stih\n")
    (tmp_path / "training" / "Pjesma" / "tekst.txt").write_text("prvi stih\n", encoding="utf-8")
    code = (
        "import sys, json; sys.modules['mir_eval'] = None\n"
        "from tools import poravnaj_tekst as pt\n"
        "from tools.tekst_pjesme import lyrics_sha\n"
        "pt.vocal_path = lambda w: w / 'vocals.wav'\n"
        "pt.align_song = lambda l, *a, **k: {'tekst_sha': lyrics_sha(l), 'model': 'medium', 'words': []}\n"
        f"sys.exit(pt.main({json.dumps(args + ['--tekst'])}))\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr


def test_main_cuva_rucno_postavljeno_tokom_poravnanja(tmp_path, monkeypatch):
    """Whisper traje minutama, a pogled Uz pjesmu za to vrijeme smije pomjeriti riječ (rucno): ne smije nestati."""
    from tools.rijeci import spremi
    lyr, work, args = _song(tmp_path)
    monkeypatch.setattr(pt, "vocal_path", lambda w: w / "vocals.wav")

    def align(*a, **k):
        spremi(work, {"tekst_sha": lyrics_sha(lyr), "model": "medium",
                      "words": [{"line": 1, "i": 0, "s": 5.0, "e": 5.5, "p": 1.0, "rucno": True}]})
        return _data(lyr)
    monkeypatch.setattr(pt, "align_song", align)
    assert pt.main(args) == 0
    words = json.loads((work / "rijeci.json").read_text(encoding="utf-8"))["words"]
    assert {"line": 1, "i": 0, "s": 5.0, "e": 5.5, "p": 1.0, "rucno": True} in words


def test_main_odustane_kad_se_tekst_promijeni_tokom_poravnanja(tmp_path, monkeypatch, capsys):
    lyr, work, args = _song(tmp_path)
    song_dir = tmp_path / "training" / "Pjesma"
    monkeypatch.setattr(pt, "vocal_path", lambda w: w / "vocals.wav")

    def align(*a, **k):
        (song_dir / "akordi.txt").write_text("prvi stih\nizmijenjen stih\n", encoding="utf-8")
        return _data(lyr)
    monkeypatch.setattr(pt, "align_song", align)
    assert pt.main(args) == 1
    assert "mijenjan tokom poravnanja" in capsys.readouterr().err
    assert not (work / "rijeci.json").exists()
