"""Alembic okruženje: URL iz konfiguracije (python -m server) ili iz GUITARLAB_DB (alembic CLI)."""
import os

from alembic import context
from sqlalchemy import engine_from_config, pool

from server.db import Base

cfg = context.config
if not cfg.get_main_option("sqlalchemy.url"):
    cfg.set_main_option("sqlalchemy.url",
                        os.environ.get("GUITARLAB_DB", "sqlite:///guitarlab-server.db").replace("%", "%%"))
target_metadata = Base.metadata


def run() -> None:
    url = cfg.get_main_option("sqlalchemy.url")
    batch = url.startswith("sqlite")  # SQLite mijenja tabele samo kopiranjem (batch)
    if context.is_offline_mode():
        context.configure(url=url, target_metadata=target_metadata, literal_binds=True, render_as_batch=batch)
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = engine_from_config(cfg.get_section(cfg.config_ini_section, {}), prefix="sqlalchemy.",
                                poolclass=pool.NullPool)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata, render_as_batch=batch)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run()
