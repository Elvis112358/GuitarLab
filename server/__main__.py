"""Server GuitarLaba.

  python -m server [--host 127.0.0.1] [--port 8000]   primijeni migracije pa pokreni server
  python -m server migriraj                           samo migracije (alembic upgrade head)

Podešavanja iz okruženja (server/config.py): GUITARLAB_DB, GUITARLAB_SECRET, GOOGLE_CLIENT_ID, WEB_ORIGIN,
GUITARLAB_ADMINS. Na hostingu server sluša na 127.0.0.1 iza reverse proxyja (HTTPS).
"""
import argparse
import os
import sys

from server.config import from_env
from server.migracije import upgrade


def main(argv=None, env=os.environ, run="uvicorn") -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows konzola: naša slova
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m server", description="GuitarLab server")
    ap.add_argument("radnja", nargs="?", choices=["migriraj"], help="samo primijeni migracije")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args(argv)
    try:
        settings = from_env(env)
    except ValueError as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 2
    upgrade(settings.db_url)
    if a.radnja == "migriraj":
        print("Baza je na zadnjoj migraciji.", flush=True)
        return 0
    from server.main import create_app

    if run == "uvicorn":
        import uvicorn
        run = uvicorn.run
    run(create_app(settings, create_tables=False), host=a.host, port=a.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
