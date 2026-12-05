"""Zaštita lokalnog servera: samo naša stranica (Host i Origin), JSON za POST, ograničena veličina tijela.

Čisti ASGI middleware (ne BaseHTTPMiddleware), da upload audija može ići kao stream.
"""
import json

MAX_BODY = 8_000_000  # bajtova za JSON; podaci pjesme + tekst su daleko manji


async def _reply(send, status: int, message: str) -> None:
    body = json.dumps({"error": message}, ensure_ascii=False).encode("utf-8")
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json; charset=utf-8"),
                            (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})


class GuardMiddleware:
    def __init__(self, app, port: int, upload_paths: tuple[str, ...] = ()):
        self.app = app
        self.ours = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self.upload_paths = upload_paths

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        origin = headers.get("origin")
        if headers.get("host") not in self.ours or (origin is not None and origin.removeprefix("http://") not in self.ours):
            return await _reply(send, 403, "Zahtjev nije s ove stranice")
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
