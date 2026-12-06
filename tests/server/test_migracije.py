"""Alembic migracije odgovaraju modelima; python -m server migrira bazu pa pokreće server (podešavanja iz okruženja)."""
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from server.__main__ import main
from server.db import Base
from server.migracije import upgrade

SECRET = "test-tajna-dovoljno-duga-za-hs256-0123456789"


def env_for(tmp_path, **kw):
    return {"GUITARLAB_DB": f"sqlite:///{(tmp_path / 's.db').as_posix()}", "GUITARLAB_SECRET": SECRET,
            "GOOGLE_CLIENT_ID": "cid", **kw}


def test_upgrade_head_gives_exactly_the_models(tmp_path):
    url = f"sqlite:///{(tmp_path / 'm.db').as_posix()}"
    upgrade(url)
    engine = create_engine(url)
    with engine.connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []
    upgrade(url)  # drugi put ništa ne radi
    engine.dispose()


def test_main_without_secret_explains_and_fails(tmp_path, capsys):
    assert main([], env={"GUITARLAB_DB": f"sqlite:///{(tmp_path / 'x.db').as_posix()}"}, run=None) == 2
    assert "GUITARLAB_SECRET" in capsys.readouterr().err
    assert not (tmp_path / "x.db").exists()


def test_main_migrates_then_serves_on_localhost(tmp_path):
    calls = []
    assert main(["--port", "8123"], env=env_for(tmp_path), run=lambda app, **kw: calls.append((app, kw))) == 0
    (app, kw), = calls
    assert kw["host"] == "127.0.0.1" and kw["port"] == 8123
    engine = create_engine(env_for(tmp_path)["GUITARLAB_DB"])
    assert "versions" in inspect(engine).get_table_names()
    engine.dispose()
    with TestClient(app) as c:
        assert c.get("/api/ping").json() == {"app": "guitarlab-server"}


def test_migriraj_only_migrates(tmp_path):
    calls = []
    assert main(["migriraj"], env=env_for(tmp_path), run=lambda app, **kw: calls.append(kw)) == 0
    assert calls == []
    engine = create_engine(env_for(tmp_path)["GUITARLAB_DB"])
    assert "alembic_version" in inspect(engine).get_table_names()
    engine.dispose()


def test_hosting_gives_host_and_port_through_environment(tmp_path):
    calls = []
    env = env_for(tmp_path, PORT="9123", GUITARLAB_HOST="0.0.0.0")
    assert main([], env=env, run=lambda app, **kw: calls.append(kw)) == 0
    assert calls == [{"host": "0.0.0.0", "port": 9123}]


def test_without_hosting_environment_stays_on_localhost(tmp_path):
    calls = []
    assert main([], env=env_for(tmp_path), run=lambda app, **kw: calls.append(kw)) == 0
    assert calls == [{"host": "127.0.0.1", "port": 8000}]
