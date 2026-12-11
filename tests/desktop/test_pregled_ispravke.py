"""Ispravke iz završnog pregleda faze 10: greške pri pokretanju, rotacija loga, jedna instanca, prozor, objava."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

from desktop import logovi


def _fatal_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(logovi, "fatal", lambda msg: calls.append(msg))
    return calls


def test_import_error_at_start_reaches_fatal(monkeypatch, tmp_path):
    from desktop.__main__ import main
    monkeypatch.setenv("GUITARLAB_DATA", str(tmp_path))
    calls = _fatal_calls(monkeypatch)
    monkeypatch.setitem(sys.modules, "desktop.server", None)  # npr. povučen kod s novim paketom koji fali
    assert main(["--no-browser", "--port", "1"]) == 1
    assert calls and "desktop.server" in calls[0]


def test_unexpected_error_after_start_reaches_fatal(monkeypatch, tmp_path):
    import desktop.runtime
    from desktop.__main__ import main
    monkeypatch.setenv("GUITARLAB_DATA", str(tmp_path))
    calls = _fatal_calls(monkeypatch)

    def boom(*a, **k):
        raise PermissionError("nema pristupa")
    monkeypatch.setattr(desktop.runtime, "detect", boom)
    assert main(["--no-browser"]) == 1
    assert "nema pristupa" in calls[0]


def test_locked_log_is_not_rotated_and_start_continues(tmp_path, monkeypatch):
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "guitarlab.log").write_bytes(b"x" * (6 * 1024 * 1024))
    monkeypatch.setattr(logovi, "_headless", False)
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)

    def locked(self, target):
        raise PermissionError(32, "drugi proces koristi fajl")
    monkeypatch.setattr(Path, "replace", locked)
    log = logovi.setup_headless(tmp_path)
    assert log is not None and sys.stdout is not None


@pytest.mark.skipif(sys.platform != "win32", reason="named mutex je Windows")
def test_only_one_process_starts_per_port():
    from desktop.__main__ import instance_lock, release_lock
    first = instance_lock(65001)
    assert first is not None
    assert instance_lock(65001) is None  # drugi proces se pokreće dok prvi gradi frontend
    release_lock(first)
    again = instance_lock(65001)
    assert again is not None
    release_lock(again)


class _Event:
    def __init__(self):
        self.fns = []

    def __iadd__(self, fn):
        self.fns.append(fn)
        return self

    def fire(self):
        for fn in self.fns:
            fn()


class _Window:
    def __init__(self):
        self.calls = []
        self.events = type("E", (), {})()
        for name in ("minimized", "restored", "maximized"):
            setattr(self.events, name, _Event())

    def restore(self):
        self.calls.append("restore")

    def show(self):
        self.calls.append("show")

    def __setattr__(self, name, value):
        if name == "on_top":
            self.calls.append(f"on_top={value}")
        object.__setattr__(self, name, value)


def test_second_start_restores_only_minimized_window():
    from desktop.prozor import bring_front, watch_window
    w = _Window()
    watch_window(w)
    w.events.maximized.fire()
    bring_front(w)
    assert "restore" not in w.calls  # uvećan prozor ostaje uvećan
    w.events.minimized.fire()
    bring_front(w)
    assert w.calls.count("restore") == 1


def _release_files(tmp_path, sha=None, url=None):
    setup = tmp_path / "GuitarLab-0.2.0-setup.exe"
    setup.write_bytes(b"MZ" * 10)
    real = hashlib.sha256(setup.read_bytes()).hexdigest()
    prog = tmp_path / "program.json"
    prog.write_text(json.dumps({"verzija": "0.2.0", "napomene": "", "windows": {
        "url": url or "https://github.com/E/G/releases/download/v0.2.0/GuitarLab-0.2.0-setup.exe",
        "sha256": sha or real, "size": 20}}), encoding="utf-8")
    return setup, prog


def test_publish_checks_program_json_matches_setup(tmp_path):
    from tools.objavi_program import commands
    setup, prog = _release_files(tmp_path)
    assert commands("0.2.0", setup, prog, "E/G", None, None)
    setup, prog = _release_files(tmp_path, sha="0" * 64)
    with pytest.raises(ValueError, match="sha256"):
        commands("0.2.0", setup, prog, "E/G", None, None)
    setup, prog = _release_files(tmp_path, url="https://drugdje.example/GuitarLab-0.2.0-setup.exe")
    with pytest.raises(ValueError, match="URL"):
        commands("0.2.0", setup, prog, "E/G", None, None)
