"""Razlike serverske verzije i lokalne pjesme kao prijedlozi po taktu; automatski samo kad se zna koji je akord trake."""
import copy
import json

import pytest

from desktop.izvor import read_izvor, write_izvor
from desktop.library import SongRef
from desktop.objava import bar_chord_refs, bar_starts, publish, song_payload
from desktop.prijedlozi import proposals, set_base
from tests.desktop.test_objava import BEATS, CHORDS, SECTIONS, SRV, FlakyCloud, make_song, srv  # noqa: F401

CHART = """[Uvod]
| Am |

[Strofa 1]
C     G
Jedan dva tri

[Refren]
F        D
La la la la la
"""


def song_with_draft(tmp_path, chords=CHORDS) -> SongRef:
    src, folder = make_song(tmp_path)
    (src.training / folder / "akordi.txt").write_text(CHART, encoding="utf-8")
    src.gt.mkdir(parents=True)
    (src.gt / f"{folder}.json").write_text(json.dumps(
        {"song": folder, "chords": chords, "sections": SECTIONS, "beat_grid": BEATS, "reviewed": False}),
        encoding="utf-8")
    return SongRef("moje:" + folder, src, folder)


def server_version(ref, change=None, vid=5, revizija=3):
    doc = copy.deepcopy(song_payload(ref)["doc"])
    if change:
        change(doc)
    return {"id": vid, "revizija": revizija, "server": SRV, "doc": doc}


def test_bar_chord_refs():
    assert bar_chord_refs(CHORDS, bar_starts(BEATS)) == [[0], [None], [1, 2], [None], [], [3], [None, 4], [None]]


def test_same_doc_no_proposals(tmp_path):
    ref = song_with_draft(tmp_path)
    r = proposals(ref, server_version(ref))
    assert r == {"struktura_ista": True, "prijedlozi": [], "tekst_servera": None}


def strofa(*bars):
    def change(d):
        for t, akordi in enumerate(bars):
            d["dijelovi"][1]["taktovi"][t]["akordi"] = list(akordi)
    return change


def test_label_change_maps_to_k(tmp_path):
    ref = song_with_draft(tmp_path)  # G počinje u taktu 1 Strofe i zvuči i u taktu 2
    r = proposals(ref, server_version(ref, strofa(["C", "Em"], ["Em"])))
    assert r["prijedlozi"] == [{"dio": 1, "takt": 0, "naziv_dijela": "Strofa 1", "od_s": 4.0, "stari": ["C", "G"],
                                "novi": ["C", "Em"], "izmjene": [{"k": 2, "label": "Em"}], "rucno": False,
                                "taktova": 2}]  # takt 2 je dio istog prijedloga


def test_chord_lasting_past_bar_is_manual_when_server_keeps_it_later(tmp_path):
    """C2: promjena akorda koji zvuči i u sljedećem taktu promijenila bi i taj takt, a server ga nije mijenjao."""
    ref = song_with_draft(tmp_path)
    p = proposals(ref, server_version(ref, strofa(["C", "Em"], ["G"])))["prijedlozi"]
    assert len(p) == 1 and p[0]["rucno"] is True and p[0]["izmjene"] is None


def test_no_chord_label_is_manual(tmp_path):
    ref = song_with_draft(tmp_path)
    p = proposals(ref, server_version(ref, lambda d: d["dijelovi"][2]["taktovi"][0].update(akordi=["N"])))
    assert p["prijedlozi"][0]["rucno"] is True


def test_several_changes_in_bar_apply_in_order(tmp_path):
    """C1: više izmjena u taktu ide od zadnjeg akorda prema prvom, pa spajanje istih susjeda ne pomjeri sljedeći k."""
    from engine.config import AnalysisConfig
    from desktop.objava import _chords_per_bar
    from desktop.player import song_draft
    from tools.groundtruth import change_chord
    chords = [c for c in CHORDS if c["c"] != "X"]
    chords[2] = {**chords[2], "e": 10}  # G do Refrena (bez X u sredini, kao u pravom nacrtu)
    ref = song_with_draft(tmp_path, chords)
    remote = server_version(ref, strofa(["Am", "Em"], ["Em"], ["Em"]))
    p = proposals(ref, remote)["prijedlozi"]
    assert len(p) == 1 and p[0]["izmjene"] == [{"k": 2, "label": "Em"}, {"k": 1, "label": "Am"}]
    assert p[0]["taktova"] == 3
    data = song_draft(ref)
    for ch in p[0]["izmjene"]:
        data, _ = change_chord(data, ref.folder, ref.paths, AnalysisConfig(), ch["k"], ch["label"], confirm=False)
    got = _chords_per_bar(data["chords"], bar_starts(BEATS))
    assert got == [["Am"], ["Am"], ["Am", "Em"], ["Em"], ["Em"], ["F"], ["F", "D"], ["D"]]


def test_count_change_is_manual(tmp_path):
    ref = song_with_draft(tmp_path)
    p = proposals(ref, server_version(ref, lambda d: d["dijelovi"][1]["taktovi"][0].update(akordi=["C"])))["prijedlozi"]
    assert len(p) == 1 and p[0]["rucno"] is True and p[0]["izmjene"] is None


def test_sounding_chord_is_manual(tmp_path):
    ref = song_with_draft(tmp_path)
    p = proposals(ref, server_version(ref, lambda d: d["dijelovi"][1]["taktovi"][1].update(akordi=["Em"])))["prijedlozi"]
    assert p[0]["stari"] == ["G"] and p[0]["rucno"] is True


def test_without_draft_everything_is_manual(tmp_path):
    src, folder = make_song(tmp_path)
    ref = SongRef("moje:" + folder, src, folder)
    p = proposals(ref, server_version(ref, lambda d: d["dijelovi"][0]["taktovi"][0].update(akordi=["Em"])))["prijedlozi"]
    assert p[0]["rucno"] is True


def test_structure_mismatch_gives_text(tmp_path):
    ref = song_with_draft(tmp_path)
    r = proposals(ref, server_version(ref, lambda d: d["dijelovi"][2]["taktovi"].pop()))
    assert r["struktura_ista"] is False and r["prijedlozi"] == []
    assert "[Refren]" in r["tekst_servera"]


def test_set_base_unblocks_publish(tmp_path):
    ref = song_with_draft(tmp_path)
    write_izvor(ref, youtube="https://youtu.be/dQw4w9WgXcQ")
    (ref.work_dir / "objava.json").write_text(json.dumps(
        {"server": SRV, "email": "ana@example.com", "version_id": 5, "revizija": 1}), encoding="utf-8")
    set_base(ref, server_version(ref, revizija=3))
    sent = []

    class Cloud(FlakyCloud):
        def request(self, method, path, body=None):
            sent.append((method, body))
            if method == "PUT":
                return {"revizija": body["osnova"] + 1}
            return {}

    assert publish(Cloud(), ref, True, True, None)["revizija"] == 4
    assert sent[0][0] == "PUT" and sent[0][1]["osnova"] == 3


def test_set_base_for_imported_song(tmp_path):
    ref = song_with_draft(tmp_path)
    write_izvor(ref, server=SRV, version_id=8, revizija=1)
    set_base(ref, server_version(ref, vid=8, revizija=4))
    assert read_izvor(ref)["revizija"] == 4
    with pytest.raises(ValueError):
        set_base(ref, server_version(ref, vid=99))


def test_routes(tmp_path, srv):
    from tests.desktop.test_zajednica import program
    c, tr = program(tmp_path, srv)
    src_ref = song_with_draft(tmp_path / "x")  # pjesma s nacrtom, prebačena u izvor training
    import shutil
    shutil.copytree(src_ref.dir, tr.training / src_ref.folder)
    shutil.copytree(src_ref.work_dir, tr.work / src_ref.folder)
    tr.gt.mkdir(parents=True, exist_ok=True)
    shutil.copy(src_ref.source.gt / f"{src_ref.folder}.json", tr.gt / f"{src_ref.folder}.json")
    ref = SongRef("training:" + src_ref.folder, tr, src_ref.folder)
    write_izvor(ref, server=SRV, version_id=8, revizija=1)
    v = server_version(ref, strofa(["C", "Em"], ["Em"]), vid=8, revizija=2)
    from desktop.zajednica import cache_dir
    cache = cache_dir(tmp_path / "data" / "work" / "zajednica", SRV) / "verzije"
    cache.mkdir(parents=True)
    (cache / "8.json").write_text(json.dumps({**v, "vlasnik": {"id": 1, "ime": "Ana", "trusted": False}}),
                                  encoding="utf-8")
    from urllib.parse import quote
    url = "/api/songs/" + quote(ref.id, safe="") + "/zajednica"
    with c:
        r = c.get(url + "/prijedlozi").json()
        assert r["version_id"] == 8 and r["revizija"] == 2 and r["autor"] == "Ana"
        assert r["prijedlozi"][0]["izmjene"] == [{"k": 2, "label": "Em"}]
        assert c.post(url + "/osnova", json={}).status_code == 200
        assert read_izvor(ref)["revizija"] == 2
        (cache / "8.json").unlink()
        assert c.get(url + "/prijedlozi").status_code == 404
