import pytest
from fastapi.testclient import TestClient

from server.config import ServerSettings
from server.main import create_app

WEB = "http://localhost:5173"


def fake_google(token: str, client_id: str) -> dict:
    """Lažna Google provjera: token „google:<sub>:<email>:<ime>“."""
    parts = token.split(":")
    if len(parts) != 4 or parts[0] != "google" or client_id != "cid":
        raise ValueError("neispravan token")
    return {"sub": parts[1], "email": parts[2], "name": parts[3], "email_verified": True}


def settings(**kw) -> ServerSettings:
    base = dict(db_url="sqlite://", secret="test-tajna-dovoljno-duga-za-hs256-0123456789", google_client_id="cid",
                web_origin=WEB, admins=frozenset({"elvis@example.com"}))
    base.update(kw)
    return ServerSettings(**base)


@pytest.fixture
def client():
    with TestClient(create_app(settings(), verify_google=fake_google)) as c:
        yield c


def login(c, sub="u1", email="ana@example.com", name="Ana") -> dict:
    r = c.post("/api/auth/google", json={"id_token": f"google:{sub}:{email}:{name}"})
    assert r.status_code == 200, r.text
    return r.json()


def auth(c, sub="u1", email="ana@example.com", name="Ana") -> dict:
    return {"Authorization": f"Bearer {login(c, sub, email, name)['access']}"}
