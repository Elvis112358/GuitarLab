"""„Objavi potvrđene“: sve pjesme s pregledanim ground truth (bez mjerne pjesme) idu na server preko Elvisovog naloga."""
import json

from desktop.izvor import write_izvor
from desktop.library import SongRef
from desktop.potvrdjene import MJERNE, confirmed_songs, normalize_title, pending, publish_confirmed
from desktop.settings import Settings, Source
from tests.desktop.test_objava import BEATS, CHORDS, SRV, srv  # noqa: F401 (fixture)

YT = "https://youtu.be/dQw4w9WgXcQ"


def add_song(src: Source, folder: str, reviewed=True, youtube=True) -> SongRef:
    (src.training / folder).mkdir(parents=True)
    (src.training / folder / "audio.mp3").write_bytes(b"ID3")
    (src.training / folder / "akordi.txt").write_text("Am\n", encoding="utf-8")
    (src.work / folder).mkdir(parents=True)
    (src.work / folder / "analysis.json").write_text(json.dumps(
        {"tempo": 120.0, "key": "Am", "duration": 16.0, "beats": BEATS, "chords": CHORDS}), encoding="utf-8")
    src.gt.mkdir(parents=True, exist_ok=True)
    (src.gt / f"{folder}.json").write_text(json.dumps({"reviewed": reviewed}), encoding="utf-8")
    ref = SongRef(f"{src.key}:{folder}", src, folder)
    if youtube:
        write_izvor(ref, youtube=YT)
    return ref


def library(tmp_path):
    src = Source("moje", "Moje pjesme", tmp_path / "pjesme", tmp_path / "work", tmp_path / "gt")
    refs = {
        "ok": add_song(src, "Smak - Ljudi nije fer"),
        "bez": add_song(src, "Indexi - Balada", youtube=False),
        "novija": add_song(src, "Bajaga i Instruktori - Godine prolaze"),
        "nacrt": add_song(src, "Al Dino - Odlazis", reviewed=False),
        "sinan": add_song(src, "Još uvek seća me sve na tebe"),
    }
    return Settings([src], "moje"), refs


class Cloud:
    """Lažni server: nove verzije dobijaju id 10, 11…; verzija 9 ima noviju reviziju na serveru (409)."""
    server = SRV

    def __init__(self):
        self.next_id, self.calls = 10, []

    def status(self):
        return {"server": SRV, "prijavljen": True, "ime": "Elvis", "email": "elvis@example.com"}

    def request(self, method, path, body=None):
        from desktop.oblak import OblakError
        self.calls.append((method, path))
        if method == "POST":
            self.next_id += 1
            return {"id": self.next_id - 1, "revizija": 1}
        if method == "PUT":
            if path.startswith("/api/versions/9/"):
                raise OblakError(409, "zastario")
            return {"revizija": body["osnova"] + 1}
        return {}


def mark_published(ref: SongRef, vid: int, rev: int = 1):
    (ref.work_dir / "objava.json").write_text(json.dumps(
        {"server": SRV, "email": "elvis@example.com", "version_id": vid, "revizija": rev}), encoding="utf-8")


def test_normalize_title():
    assert normalize_title("Još uvek seća me sve na tebe") in MJERNE
    assert normalize_title("  JOŠ  uvek, seća me sve na tebe! ") in MJERNE
    assert normalize_title("Đurđevdan") == "djurdjevdan"


def test_confirmed_skips_unreviewed_and_sinan(tmp_path):
    settings, refs = library(tmp_path)
    got = {r.folder for r in confirmed_songs(settings)}
    assert got == {refs["ok"].folder, refs["bez"].folder, refs["novija"].folder}


def test_publish_confirmed_report(tmp_path):
    settings, refs = library(tmp_path)
    mark_published(refs["novija"], 9)
    cloud = Cloud()
    r = publish_confirmed(settings, cloud, "https://w.example")
    assert r["objavljeno"] == [refs["ok"].folder]
    assert r["bez_linka"] == [refs["bez"].folder]
    assert r["novija_na_serveru"] == [refs["novija"].folder]
    assert r["azurirano"] == [] and r["greske"] == []
    assert not any(refs["sinan"].folder in json.dumps(c) for c in cloud.calls)
    st = json.loads((refs["ok"].work_dir / "objava.json").read_text(encoding="utf-8"))
    assert st["javno"] is True and st["tekst_javno"] is True and st["doc_hash"]
    again = publish_confirmed(settings, cloud, None)  # ništa se nije promijenilo: bez nove revizije
    assert again["objavljeno"] == [] and again["azurirano"] == [] and again["bez_izmjena"] == [refs["ok"].folder]


def test_pending_counts_changed_doc(tmp_path):
    settings, refs = library(tmp_path)
    mark_published(refs["novija"], 9)
    cloud = Cloud()
    assert pending(settings, cloud) == {"nove": 1, "za_azuriranje": 1, "bez_linka": 1}
    publish_confirmed(settings, cloud, None)
    assert pending(settings, cloud) == {"nove": 0, "za_azuriranje": 1, "bez_linka": 1}  # „novija“ i dalje čeka
    an = refs["ok"].work_dir / "analysis.json"
    data = json.loads(an.read_text(encoding="utf-8"))
    data["chords"][0]["c"] = "Dm"
    an.write_text(json.dumps(data), encoding="utf-8")
    assert pending(settings, cloud)["za_azuriranje"] == 2
    r = publish_confirmed(settings, cloud, None)
    assert r["azurirano"] == [refs["ok"].folder]


def program(tmp_path, srv, mode):
    from desktop.oblak import Oblak
    from desktop.runtime import Runtime
    from tests.desktop.conftest import make_client
    from tests.desktop.test_oblak import bridge
    settings, refs = library(tmp_path)
    rt = Runtime(mode, tmp_path, tmp_path / "data", tmp_path / "models", tmp_path / "g.json", server_url=SRV,
                 web_url="https://w.example")
    oblak = Oblak(SRV, tmp_path / "data" / "nalog.json", bridge(srv))
    return make_client(settings, dist=tmp_path / "nema", runtime=rt, oblak=oblak), refs


def test_routes_publish_on_real_server(tmp_path, srv):
    from tests.desktop.test_oblak import program_token
    c, refs = program(tmp_path, srv, "admin")
    with c:
        assert c.post("/api/potvrdjene/objavi", json={}).status_code == 401
        assert c.get("/api/potvrdjene").json() == {"nove": 2, "za_azuriranje": 0, "bez_linka": 1, "prijavljen": False}
        c.post("/api/nalog", json={"refresh": program_token(srv)})
        r = c.post("/api/potvrdjene/objavi", json={})
        assert r.status_code == 200, r.text
        assert sorted(r.json()["objavljeno"]) == sorted([refs["ok"].folder, refs["novija"].folder])
        assert c.get("/api/potvrdjene").json()["nove"] == 0
    assert [p["naziv"] for p in srv.get("/api/songs").json()["pjesme"]] == ["Godine prolaze", "Ljudi nije fer"]


def test_routes_only_for_admin(tmp_path, srv):
    c, _ = program(tmp_path, srv, "korisnik")
    with c:
        assert c.get("/api/potvrdjene").status_code == 404
