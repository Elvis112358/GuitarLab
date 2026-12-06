"""Prijava: Google ID token → naš access JWT + refresh token (rotacija, ponovna upotreba poništava sve)."""
import time
from datetime import timedelta

import jwt

from tests.server.conftest import WEB, auth, login


def test_login_creates_user_and_me(client):
    t = login(client)
    assert set(t) == {"access", "refresh", "korisnik"}
    assert t["korisnik"]["email"] == "ana@example.com" and not t["korisnik"]["admin"]
    me = client.get("/api/me", headers={"Authorization": f"Bearer {t['access']}"}).json()
    assert me["ime"] == "Ana" and me["salje_ispravke"] is True and me["trusted"] is False
    assert login(client)["korisnik"]["id"] == t["korisnik"]["id"]  # isti Google nalog, isti korisnik


def test_admin_by_email(client):
    assert login(client, "u9", "elvis@example.com", "Elvis")["korisnik"]["admin"] is True


def test_bad_google_token_and_missing_auth(client):
    assert client.post("/api/auth/google", json={"id_token": "laž"}).status_code == 401
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer nije.jwt"}).status_code == 401


def test_expired_or_foreign_access_token(client):
    t = login(client)
    claims = jwt.decode(t["access"], options={"verify_signature": False})
    old = jwt.encode({**claims, "exp": int(time.time()) - 10}, "test-tajna-dovoljno-duga-za-hs256-0123456789",
                     algorithm="HS256")
    assert client.get("/api/me", headers={"Authorization": f"Bearer {old}"}).status_code == 401
    other = jwt.encode(claims, "druga-tajna-druga-tajna-druga-tajna-1234", algorithm="HS256")
    assert client.get("/api/me", headers={"Authorization": f"Bearer {other}"}).status_code == 401


def later(monkeypatch, seconds):
    import server.auth
    real = server.auth.now
    monkeypatch.setattr(server.auth, "now", lambda: real() + timedelta(seconds=seconds))


def test_refresh_rotates_and_reuse_revokes_everything(client, monkeypatch):
    t = login(client)
    r = client.post("/api/auth/refresh", json={"refresh": t["refresh"]})
    assert r.status_code == 200
    new = r.json()
    assert new["refresh"] != t["refresh"]
    later(monkeypatch, 31)
    # stari refresh token je iskorišten: neko ga je ukrao → poništi sve tokene korisnika
    assert client.post("/api/auth/refresh", json={"refresh": t["refresh"]}).status_code == 401
    assert client.post("/api/auth/refresh", json={"refresh": new["refresh"]}).status_code == 401


def test_reuse_right_after_rotation_is_only_refused(client):
    """Izgubljen odgovor ili dupli klik: isti token odmah ponovo → 401, ali nova prijava ostaje."""
    t = login(client)
    new = client.post("/api/auth/refresh", json={"refresh": t["refresh"]}).json()
    assert client.post("/api/auth/refresh", json={"refresh": t["refresh"]}).status_code == 401
    assert client.post("/api/auth/refresh", json={"refresh": new["refresh"]}).status_code == 200


def test_refresh_after_logout_does_not_log_out_other_devices(client, monkeypatch):
    web, other = login(client), login(client)
    client.post("/api/auth/logout", json={"refresh": web["refresh"]})
    later(monkeypatch, 60)
    assert client.post("/api/auth/refresh", json={"refresh": web["refresh"]}).status_code == 401
    assert client.post("/api/auth/refresh", json={"refresh": other["refresh"]}).status_code == 200


def test_logout_revokes_refresh(client):
    t = login(client)
    assert client.post("/api/auth/logout", json={"refresh": t["refresh"]}).status_code == 200
    assert client.post("/api/auth/refresh", json={"refresh": t["refresh"]}).status_code == 401


def test_update_me(client):
    h = auth(client)
    r = client.patch("/api/me", json={"salje_ispravke": False}, headers=h)
    assert r.status_code == 200 and r.json()["salje_ispravke"] is False
    assert client.patch("/api/me", json={"admin": True}, headers=h).status_code == 400


def test_cors_only_for_web_origin(client):
    ok = client.options("/api/me", headers={"Origin": WEB, "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == WEB
    bad = client.options("/api/me", headers={"Origin": "https://zlo.example", "Access-Control-Request-Method": "GET"})
    assert bad.headers.get("access-control-allow-origin") is None


def test_body_too_large(client):
    h = auth(client)
    r = client.post("/api/versions", content=b"{" + b" " * 6_000_000 + b"}",
                    headers={**h, "Content-Type": "application/json"})
    assert r.status_code == 413


def test_program_gets_its_own_refresh_token(client):
    t = login(client)
    h = {"Authorization": f"Bearer {t['access']}"}
    p = client.post("/api/auth/program", headers=h)
    assert p.status_code == 200 and set(p.json()) == {"access", "refresh", "korisnik"}
    assert p.json()["refresh"] != t["refresh"]
    # odjava programa ne odjavljuje web (zaseban token), i obrnuto
    assert client.post("/api/auth/logout", json={"refresh": p.json()["refresh"]}).status_code == 200
    assert client.post("/api/auth/refresh", json={"refresh": t["refresh"]}).status_code == 200
    assert client.post("/api/auth/program").status_code == 401
