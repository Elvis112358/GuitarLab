"""Sačuvane analize po nivou (desktop/analize.py): kopije u work/<pjesma>/analize/<nivo>/."""
import json
import os
import shutil
from pathlib import Path

import pytest

from desktop import analize
from desktop.analize import nivo_po_sadrzaju, postavi, prenesi, sacuvaj, skloni, stanje, vrati, zadana
from desktop.library import MARKER, stems_ready


def _work(tmp_path: Path, note: bool = False, lead: bool = False, info: dict | None = None, tag: str = "a") -> Path:
    """Aktivna analiza u work/p: trake (bajtovi, ne audio), info.json, analysis.json, po potrebi note gitara."""
    w = tmp_path / "work" / "p"
    sm = w / "stems_model"
    sm.mkdir(parents=True, exist_ok=True)
    for n in ("guitar", "vocals", "bass", "drums", "other"):
        (sm / f"{n}.wav").write_bytes(f"{n}-traka".encode())
    if lead:
        (sm / "vocals_lead.wav").write_bytes(b"lead")
        (sm / "vocals_back.wav").write_bytes(b"back")
    (sm / "info.json").write_text(json.dumps(info or {"guitar_model": "htdemucs_6s"}), encoding="utf-8")
    (w / "analysis.json").write_text(json.dumps({"key": "Am", "tag": tag}), encoding="utf-8")
    if note:
        (w / "note_gitare.json").write_text("{}", encoding="utf-8")
    return w


def test_sacuvaj_kopira_izlaze_i_meta(tmp_path):
    w = _work(tmp_path, note=True)
    meta = sacuvaj(w, "srednja", "v4")
    d = w / "analize" / "srednja"
    assert (d / "analysis.json").read_bytes() == (w / "analysis.json").read_bytes()
    assert (d / "stems_model" / "guitar.wav").is_file() and (d / "note_gitare.json").is_file()
    assert meta["nivo"] == "srednja" and meta["model"] == "v4" and meta["prenesena"] is False
    assert meta["dodaci"] == []
    assert "note_gitare.json" in meta["fajlovi"] and "stems_model/guitar.wav" in meta["fajlovi"]
    assert json.loads((d / "analiza.json").read_text(encoding="utf-8")) == meta


def test_sacuvaj_isti_fajl_dijeli_hardlinkom(tmp_path):
    w = _work(tmp_path)
    sacuvaj(w, "brza", "v4")
    sacuvaj(w, "korisnicka", "v4")
    a = w / "analize" / "brza" / "stems_model" / "guitar.wav"
    b = w / "analize" / "korisnicka" / "stems_model" / "guitar.wav"
    assert os.path.samefile(a, b)
    assert not os.path.samefile(a, w / "stems_model" / "guitar.wav")  # aktivna nikad nije link


def test_sacuvaj_isti_nivo_zamijeni_staru_kopiju(tmp_path):
    w = _work(tmp_path, note=True)
    sacuvaj(w, "srednja", "v4")
    (w / "note_gitare.json").unlink()
    (w / "analysis.json").write_text('{"key": "D"}', encoding="utf-8")
    meta = sacuvaj(w, "srednja", "v4")
    assert not (w / "analize" / "srednja" / "note_gitare.json").exists()
    assert "note_gitare.json" not in meta["fajlovi"]
    assert not any(p.name.startswith(".") for p in (w / "analize").iterdir())


def test_sacuvaj_bez_nedovrsenih_traka(tmp_path):
    w = _work(tmp_path)
    (w / "stems_model" / MARKER).write_text("", encoding="utf-8")
    meta = sacuvaj(w, "brza", "v4")
    assert not any(f.startswith("stems_model/") for f in meta["fajlovi"])


def test_vrati_pravi_kopiju_ne_hardlink(tmp_path):
    w = _work(tmp_path)
    sacuvaj(w, "brza", "v4")
    skloni(w)
    vrati(w, "brza")
    (w / "stems_model" / "guitar.wav").write_bytes(b"novo")
    assert (w / "analize" / "brza" / "stems_model" / "guitar.wav").read_bytes() != b"novo"
    assert stems_ready(w)


def test_vrati_ostavlja_sto_analiza_nema_i_javlja_odakle(tmp_path):
    w = _work(tmp_path, note=True, lead=True, tag="duboka")
    sacuvaj(w, "duboka", "v4")
    postavi(w, aktivna="duboka")
    skloni(w)
    _work(tmp_path, tag="brza")
    sacuvaj(w, "brza", "v4")
    vrati(w, "duboka")
    preuzeto = vrati(w, "brza")
    assert json.loads((w / "analysis.json").read_text(encoding="utf-8"))["tag"] == "brza"
    assert (w / "note_gitare.json").is_file() and (w / "stems_model" / "vocals_lead.wav").is_file()
    assert preuzeto == {"note_gitare.json": "duboka", "stems_model/vocals_back.wav": "duboka",
                        "stems_model/vocals_lead.wav": "duboka"}
    st = stanje(w)
    assert st["aktivna"] == "brza" and st["preuzeto"] == preuzeto


def test_vrati_drzi_oznaku_dok_kopira(tmp_path, monkeypatch):
    w = _work(tmp_path)
    sacuvaj(w, "brza", "v4")
    skloni(w)
    seen = []
    real = shutil.copy2

    def spy(s, d, **k):
        if Path(d).parent.name == "stems_model":
            seen.append((Path(d).parent / MARKER).exists())
        return real(s, d, **k)

    monkeypatch.setattr(analize.shutil, "copy2", spy)
    vrati(w, "brza")
    assert seen and all(seen)
    assert not (w / "stems_model" / MARKER).exists() and stems_ready(w)


def test_vrati_nepoznat_nivo(tmp_path):
    w = _work(tmp_path)
    with pytest.raises(FileNotFoundError):
        vrati(w, "duboka")


def test_skloni_brise_samo_izlaze(tmp_path):
    w = _work(tmp_path, note=True)
    (w / "rijeci.json").write_text("{}", encoding="utf-8")
    (w / "sep").mkdir()
    sacuvaj(w, "brza", "v4")
    skloni(w)
    assert not (w / "stems_model").exists() and not (w / "analysis.json").exists()
    assert not (w / "note_gitare.json").exists()
    assert (w / "rijeci.json").is_file() and (w / "sep").is_dir() and (w / "analize" / "brza").is_dir()


def test_postavi_cuva_ostale_kljuceve(tmp_path):
    w = _work(tmp_path)
    postavi(w, aktivna="brza", osnova="duboka")
    postavi(w, aktivna="srednja")
    st = stanje(w)
    assert st["aktivna"] == "srednja" and st["osnova"] == "duboka"


def test_zadana_osnova_pa_najdublja():
    an = [{"nivo": "brza"}, {"nivo": "srednja"}]
    assert zadana({"osnova": None, "analize": an}) == "srednja"
    assert zadana({"osnova": "brza", "analize": an}) == "brza"
    assert zadana({"osnova": "duboka", "analize": an}) == "srednja"  # osnova bez kopije se ne uzima
    assert zadana({"osnova": None, "analize": []}) is None
    assert zadana({"osnova": None, "analize": [{"nivo": "korisnicka"}, {"nivo": "brza"}]}) == "brza"


@pytest.mark.parametrize("info, note, want", [
    ({"guitar_model": "becruily"}, False, "duboka"), ({"vokali": "anvuew"}, False, "duboka"),
    ({"klavir": "sw"}, False, "duboka"), ({"guitar_model": "htdemucs_6s"}, True, "srednja"),
    ({"guitar_model": "htdemucs_6s"}, False, "brza")])
def test_nivo_po_sadrzaju(tmp_path, info, note, want):
    w = _work(tmp_path, note=note, info=info)
    assert nivo_po_sadrzaju(w) == want


def test_prenesi_jednom(tmp_path):
    w = _work(tmp_path, note=True)
    assert prenesi(w, ima_nacrt=True, model="v4") is True
    st = stanje(w)
    assert st["aktivna"] == st["osnova"] == "srednja"
    assert st["analize"][0]["prenesena"] is True and st["analize"][0]["nivo"] == "srednja"
    assert prenesi(w, ima_nacrt=True, model="v4") is False


def test_prenesi_bez_nacrta_nema_osnove(tmp_path):
    w = _work(tmp_path)
    assert prenesi(w, ima_nacrt=False, model="v4") is True
    st = stanje(w)
    assert st["aktivna"] == "brza" and st["osnova"] is None


def test_prenesi_bez_analize_ne_radi_nista(tmp_path):
    w = tmp_path / "work" / "p"
    w.mkdir(parents=True)
    assert prenesi(w, ima_nacrt=False, model="v4") is False
    assert not (w / "analize").exists()


def test_stanje_ignorise_pokvaren_meta(tmp_path):
    w = _work(tmp_path)
    sacuvaj(w, "brza", "v4")
    (w / "analize" / "srednja").mkdir()
    (w / "analize" / "srednja" / "analiza.json").write_text("{", encoding="utf-8")
    (w / "aktivna.json").write_text("[", encoding="utf-8")
    st = stanje(w)
    assert [a["nivo"] for a in st["analize"]] == ["brza"]
    assert st["aktivna"] is None and st["osnova"] is None and st["preuzeto"] == {}


# --- Kuke (admin): posao analize sklanja aktivnu, a na kraju je sačuva i vrati zadanu ---
import time
from types import SimpleNamespace

from desktop.analize import Kuke


def _job(w, kind="analiza", nivo="brza", state="radi"):
    return SimpleNamespace(kind=kind, nivo=nivo, state=state, work_dir=w, song_id="s:p", pocetak=time.time() - 1)


def _duboka(tmp_path):
    w = _work(tmp_path, note=True, lead=True, tag="duboka", info={"guitar_model": "becruily"})
    sacuvaj(w, "duboka", "v4")
    postavi(w, aktivna="duboka", osnova="duboka", preuzeto={})
    return w


def test_kuke_analiza_cuva_nivo_i_vraca_zadanu(tmp_path):
    w = _duboka(tmp_path)
    k = Kuke("v4", ima_nacrt=lambda job: True)
    job = _job(w)
    k.pocetak(job)
    assert not (w / "analysis.json").exists() and not (w / "stems_model").exists()
    _work(tmp_path, tag="brza")  # posao je napravio Brzu
    job.state = "gotovo"
    k.kraj(job)
    st = stanje(w)
    assert [a["nivo"] for a in st["analize"]] == ["duboka", "brza"] and st["aktivna"] == "duboka"
    assert json.loads((w / "analysis.json").read_text(encoding="utf-8"))["tag"] == "duboka"
    assert (w / "note_gitare.json").is_file()


def test_kuke_analiza_bez_osnove_postaje_aktivna_ako_je_najdublja(tmp_path):
    w = _work(tmp_path, tag="brza")
    k = Kuke("v4", ima_nacrt=lambda job: False)
    job = _job(w, nivo="srednja")
    k.pocetak(job)  # stara pjesma: prvo se prenese (Brza), pa skloni
    assert [a["nivo"] for a in stanje(w)["analize"]] == ["brza"]
    _work(tmp_path, note=True, tag="srednja")
    job.state = "gotovo"
    k.kraj(job)
    st = stanje(w)
    assert st["aktivna"] == "srednja" and st["preuzeto"] == {}
    assert json.loads((w / "analysis.json").read_text(encoding="utf-8"))["tag"] == "srednja"


def test_kuke_analiza_greska_vraca_aktivnu(tmp_path):
    w = _duboka(tmp_path)
    k = Kuke("v4", ima_nacrt=lambda job: True)
    job = _job(w)
    k.pocetak(job)
    (w / "stems_model").mkdir()
    (w / "stems_model" / "guitar.wav").write_bytes(b"pola")  # posao pao na pola
    job.state = "greska"
    k.kraj(job)
    assert json.loads((w / "analysis.json").read_text(encoding="utf-8"))["tag"] == "duboka"
    assert stems_ready(w) and [a["nivo"] for a in stanje(w)["analize"]] == ["duboka"]


def test_kuke_dodatak_dopuni_aktivnu(tmp_path):
    w = _work(tmp_path, tag="brza")
    sacuvaj(w, "brza", "v4")
    postavi(w, aktivna="brza", preuzeto={})
    k = Kuke("v4", ima_nacrt=lambda job: False)
    job = _job(w, kind="vokali", nivo=None)
    k.pocetak(job)
    (w / "stems_model" / "vocals_lead.wav").write_bytes(b"lead")
    job.state = "gotovo"
    k.kraj(job)
    meta = stanje(w)["analize"][0]
    assert meta["dodaci"] == ["vokali"] and "stems_model/vocals_lead.wav" in meta["fajlovi"]


def test_kuke_dodatak_ne_cuva_preuzeto(tmp_path):
    w = _duboka(tmp_path)
    skloni(w)
    _work(tmp_path, tag="brza")
    sacuvaj(w, "brza", "v4")
    vrati(w, "duboka")
    vrati(w, "brza")  # note gitara i glavni vokal su preuzeti iz Duboke
    k = Kuke("v4", ima_nacrt=lambda job: True)
    job = _job(w, kind="gitare", nivo=None)
    k.pocetak(job)
    old = time.time() - 60  # vraćeni fajlovi zadrže staro vrijeme (copy2); posao piše nove
    for rel in stanje(w)["preuzeto"]:
        os.utime(w / rel, (old, old))
    job.pocetak = time.time() - 1
    (w / "note_gitare.json").write_text('{"nove": 1}', encoding="utf-8")  # posao izračunao note za Brzu
    job.state = "gotovo"
    k.kraj(job)
    st = stanje(w)
    brza = next(a for a in st["analize"] if a["nivo"] == "brza")
    assert "note_gitare.json" in brza["fajlovi"] and "stems_model/vocals_lead.wav" not in brza["fajlovi"]
    assert set(st["preuzeto"]) == {"stems_model/vocals_lead.wav", "stems_model/vocals_back.wav"}


def test_kuke_priprema_postavi_osnovu(tmp_path):
    w = _work(tmp_path)
    sacuvaj(w, "brza", "v4")
    postavi(w, aktivna="brza")
    k = Kuke("v4", ima_nacrt=lambda job: False)
    job = _job(w, kind="priprema", nivo=None, state="gotovo")
    k.kraj(job)
    assert stanje(w)["osnova"] == "brza"
    postavi(w, aktivna="srednja")
    k.kraj(job)
    assert stanje(w)["osnova"] == "brza"  # postojeća osnova se ne mijenja


def test_model_verzija(tmp_path):
    from desktop.analize import model_verzija

    (tmp_path / "engine" / "verzije").mkdir(parents=True)
    for v in ("v1", "v4", "v10"):
        (tmp_path / "engine" / "verzije" / f"{v}.json").write_text("{}", encoding="utf-8")
    assert model_verzija(tmp_path) == "v10"


def test_kuke_tekst_postavi_osnovu(tmp_path):
    w = _work(tmp_path)
    sacuvaj(w, "brza", "v4")
    postavi(w, aktivna="brza")
    Kuke("v4", ima_nacrt=lambda job: False).kraj(_job(w, kind="tekst", nivo=None, state="gotovo"))
    assert stanje(w)["osnova"] == "brza"


# --- završni pregled: brava po pjesmi, prenos, oporavak aktivne ---
def test_kuke_kraj_drzi_bravu_pjesme(tmp_path, monkeypatch):
    import threading

    w = _work(tmp_path)
    vidjeno = []
    pravi = analize.sacuvaj

    def sacuvaj(*a, **kw):
        t = threading.Thread(target=lambda: vidjeno.append(analize.zakljucaj(w).acquire(blocking=False)))
        t.start()
        t.join()
        return pravi(*a, **kw)

    monkeypatch.setattr(analize, "sacuvaj", sacuvaj)
    Kuke("v4", ima_nacrt=lambda job: False).kraj(_job(w, state="gotovo"))
    assert vidjeno == [False]


def test_prenesi_samo_trake_ne_cuva(tmp_path):
    w = _work(tmp_path)
    (w / "analysis.json").unlink()
    assert prenesi(w, ima_nacrt=False, model="v4") is False
    assert not (w / "analize").exists()


def test_pocetak_zatvara_prenos(tmp_path):
    w = tmp_path / "work" / "p"
    w.mkdir(parents=True)
    Kuke("v4", ima_nacrt=lambda job: False).pocetak(_job(w, kind="razdvajanje", nivo=None))
    _work(tmp_path)  # posao je napravio izlaze: GET ih ne smije prenijeti kao sačuvanu analizu
    assert prenesi(w, ima_nacrt=False, model="v4") is False and stanje(w)["analize"] == []


def test_kuke_dodatak_neuspjeh_vrati_aktivnu(tmp_path):
    w = _work(tmp_path)
    sacuvaj(w, "brza", "v4")
    postavi(w, aktivna="brza", osnova="brza", preuzeto={})
    shutil.rmtree(w / "stems_model")  # cleanup_unfinished poslije pale trake
    Kuke("v4", ima_nacrt=lambda job: False).kraj(_job(w, kind="vokali", nivo=None, state="greska"))
    assert stems_ready(w) and (w / "stems_model" / "guitar.wav").read_bytes() == b"guitar-traka"


def test_popravi_prekinut_vrati(tmp_path):
    w = _work(tmp_path)
    sacuvaj(w, "brza", "v4")
    postavi(w, aktivna="brza", osnova="brza", preuzeto={})
    assert analize.popravi(w) is False
    (w / "stems_model" / MARKER).write_text("")
    (w / "stems_model" / "bass.wav").write_bytes(b"pola")
    assert analize.popravi(w) is True
    assert stems_ready(w) and (w / "stems_model" / "bass.wav").read_bytes() == b"bass-traka"
