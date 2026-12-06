"""Alembic migracije baze servera.

  python -m server migriraj                       primijeni sve migracije na GUITARLAB_DB
  alembic -c server/alembic.ini revision --autogenerate -m "opis"   nova migracija poslije izmjene server/db.py
"""
from pathlib import Path

from alembic import command
from alembic.config import Config

HERE = Path(__file__).resolve().parent


def config(url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(HERE))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))  # configparser: % u lozinci
    return cfg


def upgrade(url: str) -> None:
    command.upgrade(config(url), "head")
