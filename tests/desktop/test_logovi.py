"""Rad bez konzole (pythonw): izlaz ide u log u folderu podataka, a greška pri pokretanju u poruku na ekranu."""
import sys

from desktop import logovi


def test_headless_output_goes_to_log(tmp_path, monkeypatch):
    monkeypatch.setattr(logovi, "_headless", False)  # setup_headless ga postavi; vraća se poslije testa
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    log = logovi.setup_headless(tmp_path)
    assert log == tmp_path / "logs" / "guitarlab.log"
    print("ćao")
    print("greška", file=sys.stderr)
    sys.stdout.flush()
    sys.stderr.flush()
    text = log.read_text(encoding="utf-8")
    assert "ćao" in text and "greška" in text


def test_with_console_nothing_changes(tmp_path):
    out = sys.stdout
    assert logovi.setup_headless(tmp_path) is None
    assert sys.stdout is out and not (tmp_path / "logs").exists()


def test_big_log_is_rotated(tmp_path, monkeypatch):
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "guitarlab.log").write_bytes(b"x" * (6 * 1024 * 1024))
    monkeypatch.setattr(logovi, "_headless", False)
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    log = logovi.setup_headless(tmp_path)
    assert (tmp_path / "logs" / "guitarlab.1.log").stat().st_size == 6 * 1024 * 1024
    assert log.stat().st_size < 1024


def test_fatal_shows_message_without_console(monkeypatch):
    shown = []
    monkeypatch.setattr(logovi, "_message_box", lambda text: shown.append(text))
    monkeypatch.setattr(logovi, "_headless", True)
    logovi.fatal("Port 47801 je zauzet")
    assert shown == ["Port 47801 je zauzet"]


def test_fatal_with_console_only_prints(monkeypatch, capsys):
    shown = []
    monkeypatch.setattr(logovi, "_message_box", lambda text: shown.append(text))
    monkeypatch.setattr(logovi, "_headless", False)
    logovi.fatal("Greška: x")
    assert shown == [] and "Greška: x" in capsys.readouterr().err


def test_headless_flag_does_not_leak_between_tests():
    assert logovi._headless is False
