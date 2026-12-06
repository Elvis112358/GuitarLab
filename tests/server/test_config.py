"""Podešavanja servera iz okruženja; Railway daje bazu kao DATABASE_URL (postgresql://…)."""
from server.config import from_env

BASE = {"GUITARLAB_SECRET": "test-tajna-dovoljno-duga-za-hs256-0123456789", "GOOGLE_CLIENT_ID": "cid"}


def test_railway_database_url_uses_psycopg_driver():
    s = from_env({**BASE, "DATABASE_URL": "postgresql://u:p@db.internal:5432/railway"})
    assert s.db_url == "postgresql+psycopg://u:p@db.internal:5432/railway"
    assert from_env({**BASE, "DATABASE_URL": "postgres://u:p@h/db"}).db_url == "postgresql+psycopg://u:p@h/db"


def test_guitarlab_db_wins_and_explicit_driver_is_kept():
    s = from_env({**BASE, "GUITARLAB_DB": "postgresql+psycopg://a@h/x", "DATABASE_URL": "postgresql://b@h/y"})
    assert s.db_url == "postgresql+psycopg://a@h/x"
    assert from_env(BASE).db_url == "sqlite:///guitarlab-server.db"
