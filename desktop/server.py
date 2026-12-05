"""FastAPI aplikacija programa za računar."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from desktop.guard import GuardMiddleware
from desktop.settings import Settings
from engine.config import AnalysisConfig

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "app" / "dist"
UPLOAD_PATH = "/api/songs/upload"
NO_BUILD = ("<!doctype html><meta charset=utf-8><title>GuitarLab</title>"
            "<p>Frontend nije izgrađen: u folderu app pokreni <code>npm install</code> i <code>npm run build</code>.</p>")


def create_app(settings: Settings, cfg: AnalysisConfig | None = None, port: int = 47800,
               dist: Path | None = None) -> FastAPI:
    app = FastAPI(title="GuitarLab", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings
    app.state.cfg = cfg or AnalysisConfig()

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request, exc):  # greške uvijek kao {"error": ...}
        msg = exc.detail if isinstance(exc.detail, str) else "Greška"
        return JSONResponse({"error": msg}, status_code=exc.status_code)

    @app.get("/api/ping")
    def ping():
        return {"app": "guitarlab"}

    @app.post("/api/ping")
    def ping_post():
        return {"ok": True}

    dist = DIST if dist is None else Path(dist)
    if (dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="app")
    else:
        @app.get("/", response_class=HTMLResponse)
        def no_build():
            return NO_BUILD

    app.add_middleware(GuardMiddleware, port=port, upload_paths=(UPLOAD_PATH,))
    return app
