"""Podešavanja servera, sva iz okruženja (ništa tajno u repozitoriju).

  GUITARLAB_DB         SQLAlchemy URL (postgresql+psycopg://… na hostingu; zadano sqlite:///guitarlab-server.db)
  GUITARLAB_SECRET     tajna za potpis tokena (najmanje 32 znaka)
  GOOGLE_CLIENT_ID     OAuth client ID (aud u Google ID tokenu)
  WEB_ORIGIN           porijeklo web aplikacije za CORS (npr. https://guitarlab.app)
  GUITARLAB_ADMINS     emailovi admina, odvojeni zarezom (Elvis)
"""
import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ServerSettings:
    db_url: str
    secret: str
    google_client_id: str
    web_origin: str | None = None
    admins: frozenset[str] = field(default_factory=frozenset)
    access_minutes: int = 15
    refresh_days: int = 30
    max_body: int = 5_000_000  # bajtova; otisak zvuka pjesme je ispod 1 MB, audio se ne prima

    def __post_init__(self):
        if len(self.secret) < 32:
            raise ValueError("GUITARLAB_SECRET mora imati najmanje 32 znaka")


def from_env(env=os.environ) -> ServerSettings:
    missing = [k for k in ("GUITARLAB_SECRET", "GOOGLE_CLIENT_ID") if not env.get(k)]
    if missing:
        raise ValueError(f"Nedostaje u okruženju: {', '.join(missing)}")
    admins = frozenset(e.strip().lower() for e in env.get("GUITARLAB_ADMINS", "").split(",") if e.strip())
    return ServerSettings(env.get("GUITARLAB_DB", "sqlite:///guitarlab-server.db"), env["GUITARLAB_SECRET"],
                          env["GOOGLE_CLIENT_ID"], env.get("WEB_ORIGIN") or None, admins)
