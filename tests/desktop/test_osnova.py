"""Startna analiza u editoru (spec 2026-12-11-aktivna-analiza, „Zamijeni uz upozorenje“)."""
import json
from urllib.parse import quote

import pytest

from desktop.analize import postavi, sacuvaj, stanje, vrati
from desktop.jobs import JobQueue
from desktop.library import resolve
from desktop.settings import Settings, Source
from tests.desktop.conftest import make_client
from tests.desktop.test_jobs import script, wait_for, waits_for

SONG = "Izvodjac - Pjesma"
SID = f"training:{SONG}"
URL = f"/api/songs/{quote(SID, safe='')}"
CHART = "[Strofa]\nAm      C\nprvi red\n"


def _nivo(w, nivo, tag):
    sm = w / "stems_model"
    sm.mkdir(parents=True, exist_ok=True)
    for n in ("guitar", "vocals", "bass", "drums", "other"):
        (sm / f"{n}.wav").write_bytes(f"{tag}-{n}".encode())
    (sm / "info.json").write_text("{}", encoding="utf-8")
    (w / "analysis.json").write_text(json.dumps({"tag": tag}), encoding="utf-8")
    sacuvaj(w, nivo, "v4")


@pytest.fixture
def song(tmp_path):
    src = Source("training", "Trening", tmp_path / "training", tmp_path / "work", tmp_path / "gt")
    s = Settings([src], None)
    (tmp_path / "training" / SONG).mkdir(parents=True)
    (tmp_path / "training" / SONG / "audio.mp3").write_bytes(b"ID3" + bytes(10))
    (tmp_path / "gt").mkdir()
    ref = resolve(s, SID)
    _nivo(ref.work_dir, "brza", "brza")
    _nivo(ref.work_dir, "duboka", "duboka")
    postavi(ref.work_dir, aktivna="duboka", osnova="duboka", preuzeto={})
    seen = []

    def cmds(kind, r, root, **kw):
        seen.append(kind)
        return [(kind, script(waits_for(tmp_path / "kraj")))]

    q = JobQueue(tmp_path, commands=cmds)
    with make_client(s, dist=tmp_path / "nema", jobs=q) as c:
        yield c, ref, tmp_path, seen, q
    (tmp_path / "kraj").write_text("")
    q.shutdown()


def _gt(ref, root, source):
    (ref.dir / "akordi.txt").write_text(CHART, encoding="utf-8")
    (root / "gt" / f"{SONG}.json").write_text(json.dumps({"song": SONG, "source": source, "chords": []}),
                                              encoding="utf-8")
    (ref.work_dir / "pregled_kandidat.json").write_text("{}", encoding="utf-8")


def test_osnova_bez_nacrta_samo_postavi(song):
    c, ref, root, seen, _ = song
    r = c.post(f"{URL}/osnova", json={"nivo": "brza"})
    assert r.status_code == 200 and r.json() == {"posao": None, "aktivna": "brza", "osnova": "brza"}
    assert json.loads((ref.work_dir / "analysis.json").read_text(encoding="utf-8"))["tag"] == "brza"
    assert seen == [] and stanje(ref.work_dir)["osnova"] == "brza"


def test_osnova_zamjena_tekst_nacrt(song):
    c, ref, root, seen, _ = song
    _gt(ref, root, "tekst")
    r = c.post(f"{URL}/osnova", json={"nivo": "brza"})
    assert r.status_code == 200 and r.json()["posao"]["kind"] == "priprema" and seen == ["priprema"]
    assert not (root / "gt" / f"{SONG}.json").exists() and not (ref.work_dir / "pregled_kandidat.json").exists()
    assert list((root / "gt" / ".arhiva").glob("*.json"))
    assert (ref.dir / "akordi.txt").read_text(encoding="utf-8") == CHART  # oznake ostaju, mijenjaju se vremena
    assert stanje(ref.work_dir)["osnova"] == "brza"


def test_osnova_zamjena_model_nacrt(song):
    c, ref, root, seen, _ = song
    _gt(ref, root, "model")
    (ref.dir / "tekst.txt").write_text("[Strofa]\nprvi red\n", encoding="utf-8")
    r = c.post(f"{URL}/osnova", json={"nivo": "brza"})
    assert r.status_code == 200 and seen == ["priprema"]
    assert (ref.dir / "akordi.txt").read_text(encoding="utf-8") == "[Strofa]\nprvi red\n"
    assert any(p.read_text(encoding="utf-8") == CHART for p in (ref.dir / ".arhiva").glob("*.txt"))


def test_osnova_409_dok_radi_posao(song):
    c, ref, root, seen, q = song
    j = q.submit("rijeci", ref)
    assert wait_for(lambda: j.state == "radi")
    assert c.post(f"{URL}/osnova", json={"nivo": "brza"}).status_code == 409
    assert stanje(ref.work_dir)["osnova"] == "duboka"


def test_osnova_404_i_400(song):
    c, *_ = song
    assert c.post(f"{URL}/osnova", json={"nivo": "srednja"}).status_code == 404
    assert c.post(f"{URL}/osnova", json={"nivo": "nesto"}).status_code == 400


def test_review_ima_analize(song):
    c, ref, root, *_ = song
    (ref.dir / "akordi.txt").write_text(CHART, encoding="utf-8")
    r = c.get(f"{URL}/review")  # pregled još nije pripremljen: 409, ali s izborom analize
    d = r.json()
    assert r.status_code == 409 and d["aktivna"] == "duboka" and d["osnova"] == "duboka"
    assert [a["nivo"] for a in d["analize"]] == ["duboka", "brza"]


def test_osnova_prijedlog_bez_nacrta_pripremi_iznova(song):
    """Prijedlog pripreme (bez spremljenog nacrta) pripada staroj startnoj analizi: briše se i pravi iznova."""
    c, ref, root, seen, _ = song
    (ref.dir / "akordi.txt").write_text(CHART, encoding="utf-8")
    (ref.work_dir / "pregled_kandidat.json").write_text("{}", encoding="utf-8")
    r = c.post(f"{URL}/osnova", json={"nivo": "brza"})
    assert r.status_code == 200 and r.json()["posao"]["kind"] == "priprema"
    assert not (ref.work_dir / "pregled_kandidat.json").exists()
    assert (ref.dir / "akordi.txt").read_text(encoding="utf-8") == CHART
    wait_for(lambda: seen == ["priprema"])


def test_osnova_vrati_pukne_nacrt_ostaje(song, monkeypatch):
    import desktop.analize as an

    c, ref, root, seen, _ = song
    _gt(ref, root, "model")
    (ref.dir / "tekst.txt").write_text("prvi red\n", encoding="utf-8")

    def pukne(*a, **kw):
        raise OSError("fajl je zauzet")

    monkeypatch.setattr(an, "vrati", pukne)
    r = c.post(f"{URL}/osnova", json={"nivo": "brza"})
    assert r.status_code == 500 and "zauzet" in r.json()["error"]
    assert (root / "gt" / f"{SONG}.json").is_file() and (ref.dir / "akordi.txt").read_text(encoding="utf-8") == CHART
    assert seen == []


@pytest.mark.parametrize("greska", [ValueError("Na pjesmi već radi drugi posao"), FileNotFoundError("nema .venv")])
def test_osnova_posao_odbijen_nacrt_i_startna_ostaju(song, monkeypatch, greska):
    c, ref, root, seen, q = song
    _gt(ref, root, "model")
    (ref.dir / "tekst.txt").write_text("prvi red\n", encoding="utf-8")
    gt_prije = (root / "gt" / f"{SONG}.json").read_bytes()

    def odbij(*a, **kw):
        raise greska

    monkeypatch.setattr(q, "submit", odbij)
    r = c.post(f"{URL}/osnova", json={"nivo": "brza"})
    assert r.status_code == 409 and "nije mogao pripremiti" in r.json()["error"]
    assert (root / "gt" / f"{SONG}.json").read_bytes() == gt_prije
    assert (ref.dir / "akordi.txt").read_text(encoding="utf-8") == CHART
    assert (ref.work_dir / "pregled_kandidat.json").read_text(encoding="utf-8") == "{}"
    st = stanje(ref.work_dir)
    assert st["aktivna"] == "duboka" and st["osnova"] == "duboka"
    assert json.loads((ref.work_dir / "analysis.json").read_text(encoding="utf-8"))["tag"] == "duboka"
    assert seen == []


def test_aktivna_vrati_pukne_500(song, monkeypatch):
    import desktop.analize as an

    c, ref, root, seen, _ = song
    monkeypatch.setattr(an, "vrati", lambda *a, **kw: (_ for _ in ()).throw(OSError("disk je pun")))
    r = c.post(f"{URL}/aktivna", json={"nivo": "brza"})
    assert r.status_code == 500 and "disk je pun" in r.json()["error"]


def test_player_popravi_prekinut_vrati(song):
    from desktop.library import MARKER

    c, ref, root, seen, _ = song
    (ref.work_dir / "stems_model" / MARKER).write_text("")
    assert c.get(f"{URL}/player").status_code == 200
    assert not (ref.work_dir / "stems_model" / MARKER).exists()


def test_review_get_drzi_bravu(song, monkeypatch):
    import threading

    import desktop.analize as an
    import desktop.review as rv

    c, ref, root, seen, _ = song
    _gt(ref, root, "tekst")
    vidjeno = []
    pravi = rv.review_data

    def citaj(r):
        t = threading.Thread(target=lambda: vidjeno.append(an.zakljucaj(ref.work_dir).acquire(blocking=False)))
        t.start()
        t.join()
        return pravi(r)

    monkeypatch.setattr(rv, "review_data", citaj)
    c.get(f"{URL}/review")
    assert vidjeno == [False]
