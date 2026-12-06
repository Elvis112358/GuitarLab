"""izvor.json pjesme (YouTube link snimka, veza s verzijom na serveru) i YouTube pri objavi."""
import json
from urllib.parse import quote

import pytest

from desktop.izvor import IZVOR, read_izvor, video_id, write_izvor
from desktop.library import SongRef
from desktop.objava import ObjavaError, publish
from desktop.settings import Settings
from server.youtube import video_id as server_video_id
from tests.desktop.conftest import make_client
from tests.desktop.test_objava import FlakyCloud, make_song

YT = "https://youtu.be/dQw4w9WgXcQ"


def test_izvor_roundtrip_and_unknown_key(tmp_path):
    src, folder = make_song(tmp_path)
    ref = SongRef("moje:" + folder, src, folder)
    assert read_izvor(ref) == {}
    write_izvor(ref, youtube=YT)
    write_izvor(ref, version_id=7, revizija=2)
    assert read_izvor(ref) == {"youtube": YT, "version_id": 7, "revizija": 2}
    assert json.loads((ref.dir / IZVOR).read_text(encoding="utf-8"))["youtube"] == YT
    with pytest.raises(ValueError):
        write_izvor(ref, email="ana@example.com")


def test_video_id_matches_server():
    for url in (YT + "?si=x", "https://www.youtube.com/shorts/dQw4w9WgXcQ", "https://m.youtube.com/watch?v=dQw4w9WgXcQ&t=3",
                "https://music.youtube.com/watch?v=dQw4w9WgXcQ", "https://www.youtube.com/embed/dQw4w9WgXcQ",
                "https://www.youtube.com/playlist?list=PL1", "https://example.com/x", "http://youtu.be/dQw4w9WgXcQ",
                "nije link"):
        assert video_id(url) == server_video_id(url), url


def test_publish_without_youtube_explains(tmp_path):
    src, folder = make_song(tmp_path)
    with pytest.raises(ObjavaError, match="YouTube"):
        publish(FlakyCloud(), SongRef("moje:" + folder, src, folder), True, True, None)


def test_publish_sends_youtube(tmp_path):
    src, folder = make_song(tmp_path)
    ref = SongRef("moje:" + folder, src, folder)
    write_izvor(ref, youtube=YT)
    sent = []

    class Cloud(FlakyCloud):
        def request(self, method, path, body=None):
            sent.append((method, body))
            return super().request(method, path, body)

    publish(Cloud(), ref, True, True, None)
    assert sent[0][0] == "POST" and sent[0][1]["youtube"] == YT


def test_youtube_route(tmp_path):
    src, folder = make_song(tmp_path)
    with make_client(Settings([src], "moje"), dist=tmp_path / "nema") as c:
        song = "/api/songs/" + quote("moje:" + folder, safe="")
        assert c.get(song + "/youtube").json() == {"youtube": None}
        assert c.post(song + "/youtube", json={"youtube": "https://example.com/v"}).status_code == 400
        assert c.post(song + "/youtube", json={"youtube": YT, "x": 1}).status_code == 400
        r = c.post(song + "/youtube", json={"youtube": YT})
        assert r.status_code == 200 and r.json() == {"youtube": YT}
        assert c.get(song + "/youtube").json() == {"youtube": YT}
