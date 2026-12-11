"""Verzija programa: tools.verzija diže verziju i upisuje šta je novo u desktop/izmjene.json."""
import json
from datetime import date

import pytest

import desktop
from tools.verzija import bump, release


def test_bump():
    assert bump("0.1.0", "minor") == "0.2.0"
    assert bump("0.2.3", "patch") == "0.2.4"
    assert bump("0.2.3", "major") == "1.0.0"
    with pytest.raises(ValueError):
        bump("0.2", "patch")


def _repo(tmp_path):
    (tmp_path / "desktop").mkdir()
    (tmp_path / "desktop" / "__init__.py").write_text('"""Opis."""\n__version__ = "0.1.0"\n', encoding="utf-8")
    (tmp_path / "desktop" / "izmjene.json").write_text(
        json.dumps([{"verzija": "0.1.0", "datum": "2026-12-06", "novo": ["Prva"]}]), encoding="utf-8")
    return tmp_path


def test_release_writes_version_and_changes(tmp_path):
    repo = _repo(tmp_path)
    assert release(repo, "minor", ["Vlastiti prozor"], date(2026, 12, 9)) == "0.2.0"
    assert '__version__ = "0.2.0"' in (repo / "desktop" / "__init__.py").read_text(encoding="utf-8")
    changes = json.loads((repo / "desktop" / "izmjene.json").read_text(encoding="utf-8"))
    assert changes[0] == {"verzija": "0.2.0", "datum": "2026-12-09", "novo": ["Vlastiti prozor"]}
    assert changes[1]["verzija"] == "0.1.0"


def test_release_needs_description(tmp_path):
    repo = _repo(tmp_path)
    with pytest.raises(ValueError):
        release(repo, "patch", [], date(2026, 12, 9))
    assert '__version__ = "0.1.0"' in (repo / "desktop" / "__init__.py").read_text(encoding="utf-8")


def test_izmjene_prati_verziju():
    assert desktop.izmjene()[0]["verzija"] == desktop.__version__
