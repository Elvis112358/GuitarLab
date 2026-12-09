"""Admin sam gradi frontend (app/dist) kad je izvorni kod noviji, kao GuitarLab.cmd."""
import os

from desktop.frontend import needs_build


def _app(tmp_path):
    app = tmp_path / "app"
    (app / "src").mkdir(parents=True)
    (app / "src" / "x.ts").write_text("1", encoding="utf-8")
    (app / "index.html").write_text("<p>", encoding="utf-8")
    (app / "package.json").write_text("{}", encoding="utf-8")
    return app


def _dist(app, t):
    (app / "dist").mkdir(exist_ok=True)
    (app / "dist" / "index.html").write_text("<p>", encoding="utf-8")
    os.utime(app / "dist" / "index.html", (t, t))


def test_needs_build_without_dist(tmp_path):
    assert needs_build(_app(tmp_path)) is True


def test_no_build_when_dist_is_newest(tmp_path):
    app = _app(tmp_path)
    for f in (app / "src" / "x.ts", app / "index.html", app / "package.json"):
        os.utime(f, (1000, 1000))
    _dist(app, 2000)
    assert needs_build(app) is False


def test_build_when_source_changed_after_dist(tmp_path):
    app = _app(tmp_path)
    for f in (app / "index.html", app / "package.json"):
        os.utime(f, (1000, 1000))
    _dist(app, 2000)
    os.utime(app / "src" / "x.ts", (3000, 3000))
    assert needs_build(app) is True
