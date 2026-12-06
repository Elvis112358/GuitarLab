"""Preuzimanje jednog fajla: .part, nastavak (Range), provjera veličine i sha256, samo https (http samo lokalno)."""
import hashlib
import json
import subprocess
import sys

import pytest

from desktop.preuzimanje import DownloadError, check_url, download, sha256_file
from tests.desktop.httpfiles import serve

DATA = bytes(range(256)) * 4000  # ~1 MB
SHA = hashlib.sha256(DATA).hexdigest()


@pytest.fixture
def site(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "model.bin").write_bytes(DATA)
    return tmp_path / "site"


def test_downloads_and_verifies(site, tmp_path):
    seen = []
    with serve(site) as (url, _):
        out = download(f"{url}/model.bin", tmp_path / "m" / "model.bin", SHA, len(DATA), progress=seen.append)
    assert out.read_bytes() == DATA
    assert not (tmp_path / "m" / "model.bin.part").exists()
    assert seen[-1] == 1.0 and all(0 <= x <= 1 for x in seen)


def test_existing_good_file_is_not_downloaded_again(site, tmp_path):
    dest = tmp_path / "model.bin"
    dest.write_bytes(DATA)
    with serve(site) as (url, log):
        download(f"{url}/model.bin", dest, SHA, len(DATA))
    assert log == []


def test_resumes_partial_download_with_range(site, tmp_path):
    dest = tmp_path / "model.bin"
    (tmp_path / "model.bin.part").write_bytes(DATA[:300_000])
    with serve(site) as (url, log):
        download(f"{url}/model.bin", dest, SHA, len(DATA))
    assert dest.read_bytes() == DATA
    assert log == [("/model.bin", "bytes=300000-")]


def test_server_without_range_restarts_from_zero(site, tmp_path):
    dest = tmp_path / "model.bin"
    (tmp_path / "model.bin.part").write_bytes(b"x" * 1000)  # pokvaren početak: server šalje cijeli fajl (200)
    with serve(site, ranges=False) as (url, _):
        download(f"{url}/model.bin", dest, SHA, len(DATA))
    assert dest.read_bytes() == DATA


def test_complete_but_corrupt_part_is_discarded_and_downloaded_again(site, tmp_path):
    dest = tmp_path / "model.bin"
    (tmp_path / "model.bin.part").write_bytes(b"y" * len(DATA))
    with serve(site) as (url, _):
        download(f"{url}/model.bin", dest, SHA, len(DATA))
    assert dest.read_bytes() == DATA


def test_wrong_hash_fails_and_leaves_nothing(site, tmp_path):
    dest = tmp_path / "model.bin"
    with serve(site) as (url, _):
        with pytest.raises(DownloadError, match="sha256"):
            download(f"{url}/model.bin", dest, "0" * 64, len(DATA))
    assert not dest.exists() and not (tmp_path / "model.bin.part").exists()


def test_wrong_size_fails(site, tmp_path):
    with serve(site) as (url, _):
        with pytest.raises(DownloadError, match="veličin"):
            download(f"{url}/model.bin", tmp_path / "m.bin", SHA, len(DATA) + 5)


def test_missing_file_is_a_clear_error(site, tmp_path):
    with serve(site) as (url, _):
        with pytest.raises(DownloadError, match="404"):
            download(f"{url}/nema.bin", tmp_path / "x.bin", SHA, 10)


def test_only_https_or_local_http():
    check_url("https://example.com/a.bin")
    check_url("http://127.0.0.1:8000/a.bin")
    check_url("http://localhost/a.bin")
    for bad in ("http://example.com/a.bin", "file:///C:/x", "ftp://x/y", "https:///nema-hosta"):
        with pytest.raises(DownloadError):
            check_url(bad)


def test_sha256_file(tmp_path):
    (tmp_path / "a").write_bytes(DATA)
    assert sha256_file(tmp_path / "a") == SHA


def test_cli_prints_progress_json(site, tmp_path):
    with serve(site) as (url, _):
        p = subprocess.run([sys.executable, "-m", "desktop.preuzimanje", f"{url}/model.bin", str(tmp_path / "o.bin"),
                            "--sha256", SHA, "--size", str(len(DATA)), "--progress"],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert p.returncode == 0, p.stderr
    last = json.loads(p.stdout.strip().splitlines()[-1])
    assert last == {"korak": "preuzimanje", "gotovo": 1.0}
    assert (tmp_path / "o.bin").read_bytes() == DATA


def test_cut_off_transfer_keeps_part_and_next_try_resumes(site, tmp_path):
    # Server (proxy, CDN) zatvori vezu na pola: .part ostaje, a sljedeći pokušaj nastavlja od tog mjesta.
    from tests.desktop.httpfiles import serve_cut
    dest = tmp_path / "model.bin"
    with serve_cut(site, cut=400_000) as (url, _):
        with pytest.raises(DownloadError, match="prekinut"):
            download(f"{url}/model.bin", dest, SHA, len(DATA))
    assert (tmp_path / "model.bin.part").stat().st_size == 400_000 and not dest.exists()
    with serve(site) as (url, log):
        download(f"{url}/model.bin", dest, SHA, len(DATA))
    assert dest.read_bytes() == DATA and log == [("/model.bin", "bytes=400000-")]


def test_connection_error_during_transfer_is_download_error(site, tmp_path, monkeypatch):
    import desktop.preuzimanje as p

    class Broken:
        status, headers = 200, {"Content-Length": str(len(DATA))}

        def read(self, n):
            raise TimeoutError("The read operation timed out")

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(p, "_open", lambda url, start, timeout: Broken())
    with pytest.raises(DownloadError, match="prekinut"):
        download("https://m.example/model.bin", tmp_path / "m.bin", SHA, len(DATA))
