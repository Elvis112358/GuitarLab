"""Vremena riječi: provjera, sigurno pisanje, arhiva i popravka (tools/rijeci.py, spec 2026-12-10-rijeci-arhiva)."""
import json
import os
from datetime import datetime, timedelta

import pytest

from tools import rijeci as r
from tools.rijeci import ARHIVA, RIJECI, NeispravnaVremena, los_unosi, spremi, struktura_ok

NOW = datetime(2026, 12, 10, 18, 40, 0)


def word(i, line=0, **kw):
    return {"line": line, "i": i, "s": float(i), "e": i + 0.5, "p": 0.9, **kw}


def good(n=2, sha="abc"):
    return {"tekst_sha": sha, "model": "medium", "words": [word(k) for k in range(n)]}


def arch(work):
    d = work / ARHIVA
    return sorted(p.name for p in d.iterdir()) if d.exists() else []


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_los_unosi():
    ws = [word(0),
          word(1, line=-1),
          word(2, line=True),
          {**word(3), "s": float("nan")},
          {**word(4), "s": 2.0, "e": 1.0},
          {**word(5), "p": 1.5},
          word(6, rucno="da"),
          word(0),
          {"i": 0},
          "riječ",
          {**word(10), "e": float("inf")},
          word(11, rucno=True),
          word(12, izvor="kucanje"),
          word(13, izvor="radio")]
    assert los_unosi(ws) == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 13]


def test_struktura_ok():
    assert struktura_ok(good())
    for bad in ("x", [], {"words": []}, {"tekst_sha": 1, "words": []}, {"tekst_sha": "a", "words": {}}, None):
        assert not struktura_ok(bad)


def test_spremi_pise_i_ne_arhivira_prvi_put(tmp_path):
    path = spremi(tmp_path, good(), NOW)
    assert path == tmp_path / RIJECI
    assert read(path) == good()
    assert arch(tmp_path) == []


def test_spremi_arhivira_prethodnu(tmp_path):
    spremi(tmp_path, good(1), NOW)
    spremi(tmp_path, good(2), NOW + timedelta(minutes=1))
    assert arch(tmp_path) == ["rijeci-20261210-184000.json"]  # vrijeme kad je good(1) spremljen
    assert read(tmp_path / ARHIVA / "rijeci-20261210-184000.json") == good(1)
    assert read(tmp_path / RIJECI) == good(2)


def test_spremi_bez_duplikata_arhive(tmp_path):
    for k in range(3):
        spremi(tmp_path, good(), NOW + timedelta(minutes=k))
    assert len(arch(tmp_path)) == 1


def test_spremi_zadrzi_pet(tmp_path):
    for k in range(7):
        spremi(tmp_path, good(k + 1), NOW + timedelta(minutes=k))
    names = arch(tmp_path)
    assert len(names) == 5
    assert names[0] == "rijeci-20261210-184100.json"  # najstarije (184000) obrisano
    assert read(tmp_path / ARHIVA / names[-1]) == good(6)


def test_spremi_ista_sekunda(tmp_path):
    for k in range(4):
        spremi(tmp_path, good(k + 1), NOW)
    assert arch(tmp_path) == ["rijeci-20261210-184000-2.json", "rijeci-20261210-184000-3.json",
                              "rijeci-20261210-184000.json"]
    kept = sorted(len(read(tmp_path / ARHIVA / n)["words"]) for n in arch(tmp_path))
    assert kept == [1, 2, 3]


def test_spremi_odbije_neispravno(tmp_path):
    spremi(tmp_path, good(), NOW)
    before = (tmp_path / RIJECI).read_bytes()
    bad = good()
    bad["words"][1]["s"] = float("nan")
    with pytest.raises(NeispravnaVremena):
        spremi(tmp_path, bad, NOW)
    with pytest.raises(NeispravnaVremena):
        spremi(tmp_path, {"words": []}, NOW)
    assert (tmp_path / RIJECI).read_bytes() == before
    assert arch(tmp_path) == []


def test_spremi_preko_ostecenog(tmp_path):
    (tmp_path / RIJECI).write_text("{pola", encoding="utf-8")
    spremi(tmp_path, good(), NOW)
    assert arch(tmp_path) == ["ostecen-20261210-184000.json"]
    assert (tmp_path / ARHIVA / "ostecen-20261210-184000.json").read_text(encoding="utf-8") == "{pola"
    assert read(tmp_path / RIJECI) == good()


def test_spremi_preko_lose_rijeci_cuva_osteceni(tmp_path):
    bad = good()
    bad["words"][0]["e"] = -1
    (tmp_path / RIJECI).write_text(json.dumps(bad), encoding="utf-8")
    spremi(tmp_path, good(3), NOW)
    assert arch(tmp_path) == ["ostecen-20261210-184000.json"]


def test_spremi_prekinut(tmp_path, monkeypatch):
    spremi(tmp_path, good(1), NOW)

    def boom(src, dst):
        raise OSError("disk pun")

    monkeypatch.setattr(r.os, "replace", boom)
    with pytest.raises(OSError):
        spremi(tmp_path, good(2), NOW + timedelta(minutes=1))
    monkeypatch.setattr(r.os, "replace", os.replace)
    assert read(tmp_path / RIJECI) == good(1)


# --- čitanje s popravkom i poruka (Task 2) ---

from tools.rijeci import poruka, ucitaj, zatvori_poruku  # noqa: E402

LATER = NOW + timedelta(hours=2)


def setup_archive(work, first, second):
    spremi(work, first, NOW)  # first ide u arhivu kad se spremi second
    spremi(work, second, NOW + timedelta(hours=1))


def test_ucitaj_ispravan_bez_poruke(tmp_path):
    spremi(tmp_path, good(), NOW)
    assert ucitaj(tmp_path, "abc", LATER) == good()
    assert poruka(tmp_path) is None


def test_ucitaj_nema_fajla(tmp_path):
    assert ucitaj(tmp_path, "abc", LATER) is None
    assert not (tmp_path / ARHIVA).exists()


def test_ucitaj_drugi_tekst_bez_popravke(tmp_path):
    bad = good(sha="drugi")
    bad["words"][0]["s"] = "x"
    (tmp_path / RIJECI).write_text(json.dumps(bad), encoding="utf-8")
    assert ucitaj(tmp_path, "abc", LATER) == bad
    assert arch(tmp_path) == []
    assert poruka(tmp_path) is None


def test_ucitaj_ostecen_fajl_vraca_arhivu(tmp_path):
    setup_archive(tmp_path, good(1), good(2))
    (tmp_path / RIJECI).write_text("{pola", encoding="utf-8")
    assert ucitaj(tmp_path, "abc", LATER) == good(1)
    assert read(tmp_path / RIJECI) == good(1)
    assert (tmp_path / ARHIVA / "ostecen-20261210-204000.json").read_text(encoding="utf-8") == "{pola"
    assert poruka(tmp_path) == {"vrsta": "fajl", "verzija": "2026-12-10T18:40:00", "vraceno": 0, "procjena": 0}


def test_ucitaj_preskace_arhivu_drugog_teksta(tmp_path):
    spremi(tmp_path, good(1), NOW)
    spremi(tmp_path, good(2, sha="drugi"), NOW + timedelta(hours=1))  # good(1) u arhivi
    spremi(tmp_path, good(3), NOW + timedelta(hours=1, minutes=1))  # good(2, drugi) u arhivi, najnovija
    (tmp_path / RIJECI).write_text("[]", encoding="utf-8")
    assert ucitaj(tmp_path, "abc", LATER) == good(1)
    assert poruka(tmp_path)["verzija"] == "2026-12-10T18:40:00"


def test_ucitaj_lose_rijeci(tmp_path):
    setup_archive(tmp_path, good(3), good(1))
    cur = good(4)
    cur["words"][1]["s"] = float("nan")
    cur["words"][3]["p"] = 2
    (tmp_path / RIJECI).write_text(json.dumps(cur), encoding="utf-8")
    out = ucitaj(tmp_path, "abc", LATER)
    assert out["words"] == [word(0), word(1), word(2)]
    assert out["model"] == "medium" and out["tekst_sha"] == "abc"
    assert read(tmp_path / RIJECI) == out
    assert poruka(tmp_path) == {"vrsta": "rijeci", "verzija": "2026-12-10T18:40:00", "vraceno": 1, "procjena": 1}
    assert "ostecen-20261210-204000.json" in arch(tmp_path)


def test_ucitaj_lose_rijeci_bez_arhive(tmp_path):
    cur = good(3)
    cur["words"][0]["e"] = -1
    cur["words"].append({"i": 7})
    (tmp_path / RIJECI).write_text(json.dumps(cur), encoding="utf-8")
    out = ucitaj(tmp_path, "abc", LATER)
    assert out["words"] == [word(1), word(2)]
    assert poruka(tmp_path) == {"vrsta": "rijeci", "verzija": None, "vraceno": 0, "procjena": 2}


def test_ucitaj_nema_dobre_verzije(tmp_path):
    (tmp_path / RIJECI).write_text("{pola", encoding="utf-8")
    assert ucitaj(tmp_path, "abc", LATER) is None
    assert not (tmp_path / RIJECI).exists()
    assert (tmp_path / ARHIVA / "ostecen-20261210-204000.json").read_text(encoding="utf-8") == "{pola"
    assert poruka(tmp_path) == {"vrsta": "nema", "verzija": None, "vraceno": 0, "procjena": 0}


def test_popravka_jednom(tmp_path):
    setup_archive(tmp_path, good(1), good(2))
    (tmp_path / RIJECI).write_text("{pola", encoding="utf-8")
    ucitaj(tmp_path, "abc", LATER)
    names, msg = arch(tmp_path), poruka(tmp_path)
    assert ucitaj(tmp_path, "abc", LATER + timedelta(minutes=5)) == good(1)
    assert arch(tmp_path) == names
    assert poruka(tmp_path) == msg


def test_nova_popravka_zamijeni_poruku(tmp_path):
    (tmp_path / RIJECI).write_text("{pola", encoding="utf-8")
    ucitaj(tmp_path, "abc", LATER)
    cur = good(2)
    cur["words"][0]["s"] = None
    (tmp_path / RIJECI).write_text(json.dumps(cur), encoding="utf-8")
    ucitaj(tmp_path, "abc", LATER + timedelta(minutes=1))
    assert poruka(tmp_path)["vrsta"] == "rijeci"


def test_zatvori_poruku(tmp_path):
    zatvori_poruku(tmp_path)  # bez poruke ne baca
    setup_archive(tmp_path, good(1), good(2))
    (tmp_path / RIJECI).write_text("{pola", encoding="utf-8")
    ucitaj(tmp_path, "abc", LATER)
    zatvori_poruku(tmp_path)
    assert poruka(tmp_path) is None
    ucitaj(tmp_path, "abc", LATER + timedelta(minutes=1))
    assert poruka(tmp_path) is None


def test_ucitaj_arhiva_ne_moze_pisati(tmp_path, monkeypatch):
    (tmp_path / RIJECI).write_text("{pola", encoding="utf-8")

    def boom(*a, **k):
        raise OSError("zaključano")

    monkeypatch.setattr(r, "_replace", boom)
    with pytest.raises(OSError):
        ucitaj(tmp_path, "abc", LATER)


def test_ucitaj_duplikat_ne_vraca_drugi_put(tmp_path):
    setup_archive(tmp_path, good(2), good(1))
    cur = good(2)
    cur["words"].append(word(0))  # ponovljen (0, 0)
    cur["words"].append(word(1, line=True))  # True nije redni broj stiha, iako je True == 1
    (tmp_path / RIJECI).write_text(json.dumps(cur), encoding="utf-8")
    out = ucitaj(tmp_path, "abc", LATER)
    assert out["words"] == [word(0), word(1)]
    assert poruka(tmp_path) == {"vrsta": "rijeci", "verzija": None, "vraceno": 0, "procjena": 2}
    assert los_unosi(out["words"]) == []



# --- popravke iz pregleda grane ---

def test_arhiva_nosi_vrijeme_spremanja_starog_fajla(tmp_path):
    """Fajl koji nije spremio spremi (npr. stari poravnanjem) nosi svoje vrijeme izmjene."""
    (tmp_path / RIJECI).write_text(json.dumps(good(1)), encoding="utf-8")
    ts = datetime(2026, 12, 10, 15, 0, 0).timestamp()
    os.utime(tmp_path / RIJECI, (ts, ts))
    spremi(tmp_path, good(2), NOW)
    assert arch(tmp_path) == ["rijeci-20261210-150000.json"]
    (tmp_path / RIJECI).write_text("{pola", encoding="utf-8")
    ucitaj(tmp_path, "abc", LATER)
    assert poruka(tmp_path)["verzija"] == "2026-12-10T15:00:00"


def test_spremi_mnogo_u_istoj_sekundi_cuva_najnovije(tmp_path):
    for k in range(9):
        spremi(tmp_path, good(k + 1), NOW)
    kept = sorted(len(read(tmp_path / ARHIVA / n)["words"]) for n in arch(tmp_path))
    assert kept == [4, 5, 6, 7, 8]


def test_strani_fajl_u_arhivi_se_preskace(tmp_path):
    spremi(tmp_path, good(1), NOW)
    spremi(tmp_path, good(2), NOW + timedelta(minutes=1))
    for name in ("rijeci-20261210-184000 - Copy.json", "rijeci-kopija.json", "rijeci-2026-x.json"):
        (tmp_path / ARHIVA / name).write_text(json.dumps(good(9)), encoding="utf-8")
    spremi(tmp_path, good(3), NOW + timedelta(minutes=2))
    (tmp_path / RIJECI).write_text("{pola", encoding="utf-8")
    assert ucitaj(tmp_path, "abc", LATER) == good(2)
    assert poruka(tmp_path)["verzija"] == "2026-12-10T18:41:00"


def test_poruka_necitljiva_vrati_none(tmp_path):
    (tmp_path / ARHIVA / "poruka.json").mkdir(parents=True)  # nečitljiv: folder umjesto fajla
    assert poruka(tmp_path) is None
