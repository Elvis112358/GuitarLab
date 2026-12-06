"""Program kao klijent servera GuitarLaba (nalog i objava verzija).

Nalog program dobije od web stranice: zaseban refresh token (server POST /api/auth/program), koji program odmah
zamijeni (rotacija) i čuva samo u <podaci>/nalog.json. Access token je samo u memoriji. Refresh token se nikad
ne vraća kroz lokalni API.
"""
import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

from desktop.preuzimanje import DownloadError, check_url, replace_file


class OblakError(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status = status


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # Authorization ne smije otići na drugu adresu
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def urllib_transport(method: str, url: str, headers: dict, body: bytes | None, timeout: float = 20):
    try:
        check_url(url)
    except DownloadError as e:
        raise OblakError(400, str(e)) from None
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    except (urllib.error.URLError, OSError) as e:
        raise OblakError(503, f"Server nije dostupan ({e})") from None
    if 300 <= status < 400:
        raise OblakError(502, f"Server je preusmjerio zahtjev ({status}); provjeri adresu servera")
    try:
        return status, json.loads(raw.decode("utf-8")) if raw else {}
    except ValueError:
        return status, {"error": f"Neočekivan odgovor servera ({status})"}


class Oblak:
    def __init__(self, server_url: str | None, path: Path, transport=urllib_transport):
        self.server = server_url.rstrip("/") if server_url else None
        self.path = Path(path)
        self.transport = transport
        self.lock = threading.Lock()  # dva istovremena refresha bi server shvatio kao krađu tokena
        self._access: str | None = None
        self._mem: dict | None = None  # zadnji nalog; vrijedi i kad upis fajla ne uspije (rotiran token se ne gubi)

    # --- stanje naloga ---
    def _load(self) -> dict | None:
        if self._mem is not None:
            return self._mem
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return raw if isinstance(raw, dict) and isinstance(raw.get("refresh"), str) else None

    def _save(self, refresh: str, korisnik: dict) -> None:
        self._mem = {"server": self.server, "refresh": refresh,
                     "korisnik": {"ime": korisnik.get("ime", ""), "email": korisnik.get("email", "")}}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._mem, ensure_ascii=False), encoding="utf-8")
            replace_file(tmp, self.path)
        except OSError:
            pass  # token je u memoriji; upisuje se pri sljedećoj rotaciji

    def _forget(self) -> None:
        self._access = None
        self._mem = None
        self.path.unlink(missing_ok=True)

    def status(self) -> dict:
        if not self.server:
            return {"server": None, "prijavljen": False}
        st = self._load()
        if not st or st.get("server") != self.server:
            return {"server": self.server, "prijavljen": False}
        k = st.get("korisnik") or {}
        return {"server": self.server, "prijavljen": True, "ime": k.get("ime", ""), "email": k.get("email", "")}

    # --- HTTP ---
    def _call(self, method: str, path: str, body=None, token: str | None = None) -> tuple[int, dict]:
        if not self.server:
            raise OblakError(409, "Program nema adresu servera")
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return self.transport(method, self.server + path, headers, data)

    @staticmethod
    def _fail(status: int, data: dict):
        raise OblakError(status, data.get("error") if isinstance(data, dict) and data.get("error") else
                         f"Greška servera ({status})")

    def _rotate(self, refresh: str) -> None:
        status, data = self._call("POST", "/api/auth/refresh", {"refresh": refresh})
        if status != 200:
            if status == 401:
                self._forget()
                raise OblakError(401, "Prijava je istekla; prijavi se ponovo")
            self._fail(status, data)
        self._save(data["refresh"], data.get("korisnik") or {})
        self._access = data["access"]

    def connect(self, refresh: str) -> dict:
        if not self.server:
            raise OblakError(409, "Program nema adresu servera")
        if not isinstance(refresh, str) or not refresh or len(refresh) > 200:
            raise OblakError(400, "Nedostaje refresh token")
        with self.lock:
            status, data = self._call("POST", "/api/auth/refresh", {"refresh": refresh})
            if status != 200:
                self._fail(status, data)
            self._save(data["refresh"], data.get("korisnik") or {})
            self._access = data["access"]
        return self.status()

    def logout(self) -> None:
        with self.lock:
            st = self._load()
            self._forget()
        if st and self.server:
            try:
                self._call("POST", "/api/auth/logout", {"refresh": st["refresh"]})
            except OblakError:
                pass  # server nedostupan: lokalno je odjava gotova, token ističe sam

    def request(self, method: str, path: str, body=None) -> dict:
        for attempt in (0, 1):
            with self.lock:
                if self._access is None or attempt == 1:
                    st = self._load()
                    if not st or st.get("server") != self.server:
                        raise OblakError(401, "Program nije prijavljen; prijavi se preko web stranice")
                    self._rotate(st["refresh"])
                token = self._access
            status, data = self._call(method, path, body, token)
            if status == 401 and attempt == 0:
                continue
            if status >= 400:
                self._fail(status, data)
            return data
        raise OblakError(401, "Prijava je istekla; prijavi se ponovo")  # pragma: no cover
