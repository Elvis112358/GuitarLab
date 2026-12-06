"""FastAPI aplikacija servera.  python -m server [--host 127.0.0.1] [--port 8000]  (podešavanja iz okruženja)"""
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from server.auth import google_verifier
from server.config import ServerSettings
from server.db import Base, make_sessionmaker
from server.youtube import youtube_verifier


class BodyLimit:
    """Odbija tijelo veće od max_body (prema Content-Length i stvarno pročitanim bajtovima)."""

    def __init__(self, app, max_body: int):
        self.app, self.max_body = app, max_body

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        length = dict(scope["headers"]).get(b"content-length")
        if length is not None and (not length.isdigit() or int(length) > self.max_body):
            resp = JSONResponse({"error": "Zahtjev je prevelik"}, status_code=413)
            return await resp(scope, receive, send)
        seen = 0

        async def limited():
            nonlocal seen
            msg = await receive()
            seen += len(msg.get("body", b""))
            if seen > self.max_body:
                raise ValueError("tijelo preveliko")
            return msg

        return await self.app(scope, limited, send)


def create_app(settings: ServerSettings, verify_google=google_verifier, create_tables: bool = True,
               verify_youtube=youtube_verifier) -> FastAPI:
    from server.routes import auth, collab, community, ispravke, izvoz, versions

    engine, sessions = make_sessionmaker(settings.db_url)
    if create_tables:  # razvoj i testovi; na hostingu tabele pravi alembic upgrade head
        Base.metadata.create_all(engine)
    app = FastAPI(title="GuitarLab server", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings, app.state.sessions, app.state.verify_google = settings, sessions, verify_google
    app.state.verify_youtube = verify_youtube

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request, exc):
        msg = exc.detail if isinstance(exc.detail, str) else "Greška"
        return JSONResponse({"error": msg}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)  # tijelo koje nije JSON objekat; ulaz se ne vraća nazad
    async def _bad_request(request, exc):
        return JSONResponse({"error": "Neispravan zahtjev"}, status_code=400)

    @app.get("/api/ping")
    def ping():
        return {"app": "guitarlab-server"}

    for module in (auth, versions, collab, community, ispravke, izvoz):
        app.include_router(module.router)
    if settings.web_origin:
        app.add_middleware(CORSMiddleware, allow_origins=[settings.web_origin], allow_credentials=False,
                           allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                           allow_headers=["Authorization", "Content-Type"])
    app.add_middleware(BodyLimit, max_body=settings.max_body)
    return app
