"""Zaštita lokalnog servera: samo naša stranica (Host i Origin), JSON za POST, ograničena veličina tijela.

Čisti ASGI middleware (ne BaseHTTPMiddleware), da upload audija može ići kao stream.
"""
import json
from urllib.parse import urlsplit

MAX_BODY = 8_000_000  # bajtova za JSON; podaci pjesme + tekst su daleko manji


async def _reply(send, status: int, message: str) -> None:
    body = json.dumps({"error": message}, ensure_ascii=False).encode("utf-8")
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json; charset=utf-8"),
                            (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


def origin_of(url: str) -> str:
    """Porijeklo kakvo šalje preglednik: shema://host[:port], mala slova, bez putanje i bez zadanog porta."""
    u = urlsplit(url.strip())
    host = (u.hostname or "").lower()
    default = {"https": 443, "http": 80}.get(u.scheme.lower())
    port = f":{u.port}" if u.port and u.port != default else ""
    return f"{u.scheme.lower()}://{host}{port}"


# rute koje web aplikacija (samo s web_origin) smije zvati: je li program instaliran i predaja naloga
WEB_ROUTES = {("GET", "/api/ping"), ("GET", "/api/nalog"), ("POST", "/api/nalog")}


class GuardMiddleware:
    def __init__(self, app, port: int, upload_paths: tuple[str, ...] = (), web_origin: str | None = None):
        self.app = app
        self.ours = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self.upload_paths = upload_paths
        self.web = origin_of(web_origin) if web_origin else None

    async def _preflight(self, send, headers: dict) -> None:
        out = [(b"access-control-allow-origin", self.web.encode()), (b"vary", b"Origin"),
               (b"access-control-allow-methods", b"GET, POST"),
               (b"access-control-allow-headers", b"Content-Type"), (b"access-control-max-age", b"600"),
               (b"content-length", b"0")]
        if headers.get("access-control-request-private-network") == "true":  # Chrome: javna stranica → 127.0.0.1
            out.append((b"access-control-allow-private-network", b"true"))
        await send({"type": "http.response.start", "status": 204, "headers": out})
        await send({"type": "http.response.body", "body": b""})

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        origin = headers.get("origin")
        if headers.get("host") not in self.ours:
            return await _reply(send, 403, "Zahtjev nije s ove stranice")
        if origin is not None and origin.removeprefix("http://") not in self.ours:
            if not self.web or origin != self.web:
                return await _reply(send, 403, "Zahtjev nije s ove stranice")
            method = scope["method"]
            if method == "OPTIONS":
                wanted = headers.get("access-control-request-method", "")
                if (wanted, scope["path"]) not in WEB_ROUTES:
                    return await _reply(send, 403, "Web stranica ne smije zvati ovu rutu")
                return await self._preflight(send, headers)
            if (method, scope["path"]) not in WEB_ROUTES:
                return await _reply(send, 403, "Web stranica ne smije zvati ovu rutu")
            inner_send = send

            async def send(message):  # odgovor smije pročitati samo web stranica
                if message["type"] == "http.response.start":
                    message = {**message, "headers": [*message.get("headers", []),
                                                      (b"access-control-allow-origin", self.web.encode()),
                                                      (b"vary", b"Origin")]}
                await inner_send(message)
        if scope["method"] in ("POST", "PUT", "PATCH", "DELETE"):
            ctype = headers.get("content-type", "").split(";")[0].strip().lower()
            if scope["path"] in self.upload_paths:  # audio ide kao stream; ruta sama broji bajtove
                if ctype not in ("audio/mpeg", "audio/wav", "audio/x-wav", "audio/wave"):
                    return await _reply(send, 415, "Očekujem mp3 ili wav")
            else:
                if ctype != "application/json":
                    return await _reply(send, 415, "Očekujem application/json")
                length = headers.get("content-length")
                if length is None:
                    return await _reply(send, 411, "Nedostaje Content-Length")
                if not length.isdigit() or int(length) > MAX_BODY:
                    return await _reply(send, 413, "Zahtjev je prevelik")
        return await self.app(scope, receive, send)
