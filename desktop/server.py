"""FastAPI aplikacija programa za računar."""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from desktop.guard import GuardMiddleware
from desktop.library import STEMS, SongRef, audio_file, list_songs, resolve, song_state
from desktop.player import SERVED_STEMS, player_data
from desktop.settings import Settings
from engine.config import AnalysisConfig

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "app" / "dist"
UPLOAD_PATH = "/api/songs/upload"
MEDIA = {".mp3": "audio/mpeg", ".wav": "audio/wav"}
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

    def song(song_id: str) -> SongRef:
        try:
            return resolve(app.state.settings, song_id)
        except KeyError:
            raise HTTPException(404, "Nema te pjesme")

    def audio_response(path) -> FileResponse:  # FileResponse daje Range (206, 416, bytes=-N)
        return FileResponse(path, media_type=MEDIA.get(path.suffix.lower(), "application/octet-stream"),
                            headers={"Cache-Control": "no-store"})

    @app.get("/api/songs")
    def songs():
        return {"songs": [song_state(r) for r in list_songs(app.state.settings)]}

    @app.get("/api/songs/{song_id}/audio")
    def audio(song_id: str):
        ref = song(song_id)
        path = audio_file(ref.dir)
        if path is None:
            raise HTTPException(404, "Nema audio fajla")
        return audio_response(path)

    @app.get("/api/songs/{song_id}/stems/{name}")
    def stem(song_id: str, name: str):
        ref = song(song_id)
        path = ref.work_dir / STEMS / f"{name}.wav"
        if name not in SERVED_STEMS or not path.is_file():
            raise HTTPException(404, "Nema te trake")
        return audio_response(path)

    @app.get("/api/songs/{song_id}/player")
    def player(song_id: str):
        return player_data(song(song_id))

    dist = DIST if dist is None else Path(dist)
    if (dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="app")
    else:
        @app.get("/", response_class=HTMLResponse)
        def no_build():
            return NO_BUILD

    app.add_middleware(GuardMiddleware, port=port, upload_paths=(UPLOAD_PATH,))
    return app
