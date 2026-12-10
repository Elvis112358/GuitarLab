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
          word(11, rucno=True)]
    assert los_unosi(ws) == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]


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
    assert arch(tmp_path) == ["rijeci-20261210-184100.json"]
    assert read(tmp_path / ARHIVA / "rijeci-20261210-184100.json") == good(1)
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
    assert names[0] == "rijeci-20261210-184200.json"  # najstarije (184100) obrisano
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
