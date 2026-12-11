"""FastAPI aplikacija programa za računar."""
import json
import logging
import shutil
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from desktop import __version__
from desktop.guard import GuardMiddleware
from desktop.jobs import NIVOI, ZADANI_NIVO, JobQueue
from desktop.kod import KodError, povuci, stanje
from desktop.library import (STEMS, SongRef, audio_file, list_songs, resolve, safe_folder_name, song_state,
                             unique_folder)
from desktop.izvor import read_izvor, video_id, write_izvor
from desktop.objava import ObjavaError, publish, published
from desktop.oblak import Oblak, OblakError
from desktop.player import SERVED_STEMS, dodaci, player_data
from desktop import prijedlozi, zajednica
from desktop.potvrdjene import pending, publish_confirmed
from desktop.review import make_router
from desktop.runtime import NeedModels, Runtime, data_dir, detect
from desktop.settings import Settings
from desktop.sistem import Sistem, SistemError
from desktop.trajanja import Brzine, duzina_pjesme
from engine.config import AnalysisConfig
from tools.rijeci import zatvori_poruku

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "app" / "dist"
UPLOAD_PATH = "/api/songs/upload"
MEDIA = {".mp3": "audio/mpeg", ".wav": "audio/wav"}
MAX_UPLOAD = 300 * 1024 * 1024  # bajtova
NO_BUILD = ("<!doctype html><meta charset=utf-8><title>GuitarLab</title>"
            "<p>Frontend nije izgrađen: u folderu app pokreni <code>npm install</code> i <code>npm run build</code>.</p>")


class AppFiles(StaticFiles):
    """index.html se uvijek provjerava kod servera, da novi build odmah stigne u preglednik."""

    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        if r.media_type == "text/html":
            r.headers["Cache-Control"] = "no-cache"
        return r


def launch_detached(argv: list[str]) -> None:
    """Pokrene instalaciju nove verzije odvojeno od programa (program se odmah zatim gasi)."""
    import subprocess
    import sys

    flags = {}
    if sys.platform == "win32":
        flags["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        flags["start_new_session"] = True
    subprocess.Popen(argv, close_fds=True, **flags)


def _kuke(settings: Settings):
    """Admin: sačuvane analize po nivou (desktop/analize.py); pjesma s ground_truth ima nacrt."""
    from desktop.analize import Kuke

    def ima_nacrt(job) -> bool:
        try:
            ref = resolve(settings, job.song_id)
        except KeyError:
            return False
        return (ref.source.gt / f"{ref.folder}.json").is_file()

    return Kuke(_model(), ima_nacrt)


def _model() -> str:
    from desktop.analize import model_verzija

    try:
        return model_verzija(ROOT)
    except FileNotFoundError:
        return "?"


def create_app(settings: Settings, cfg: AnalysisConfig | None = None, port: int = 47800,
               dist: Path | None = None, *, max_upload: int = MAX_UPLOAD,
               jobs: JobQueue | None = None, runtime: Runtime | None = None, launcher=launch_detached,
               oblak: Oblak | None = None) -> FastAPI:
    rt = runtime or detect(ROOT)
    if jobs is None:
        from desktop.jobs import make_commands
        jobs = JobQueue(ROOT, commands=make_commands(rt), path_dirs=rt.path_dirs,
                        brzine=None if rt.korisnik else Brzine(data_dir() / "trajanja.json"),  # admin rt.data je repo
                        kuke=None if rt.korisnik else _kuke(settings))
    sistem = Sistem(rt, jobs)
    oblak = oblak or Oblak(rt.server_url, rt.data / "nalog.json")

    @asynccontextmanager
    async def lifespan(app):
        yield
        jobs.shutdown()  # gašenje servera gasi i posao u toku

    app = FastAPI(title="GuitarLab", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.jobs = jobs
    app.state.settings = settings
    app.state.cfg = cfg or AnalysisConfig()
    app.state.runtime = rt
    app.state.sistem = sistem
    app.state.oblak = oblak
    app.state.shutdown = lambda: None  # __main__ postavi gašenje servera (poslije pokretanja instalacije)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request, exc):  # greške uvijek kao {"error": ...}
        msg = exc.detail if isinstance(exc.detail, str) else "Greška"
        return JSONResponse({"error": msg}, status_code=exc.status_code)

    @app.get("/api/ping")
    def ping():  # web stranica (web_url) ovako vidi da je program instaliran
        return {"app": "guitarlab", "verzija": __version__}

    @app.post("/api/ping")
    def ping_post():
        return {"ok": True}

    @app.post("/api/prozor/naprijed")
    def window_front():  # drugo pokretanje programa dovodi postojeći prozor naprijed
        show = getattr(app.state, "show_window", None)
        if show is None:
            return {"ok": False}
        show()
        return {"ok": True}

    @app.get("/api/info")
    def info(osvjezi: int = 0):
        if osvjezi:
            sistem.refresh()
        data = sistem.info()
        if not rt.korisnik and rt.repo is not None:
            data["kod"] = stanje(rt.repo, fetch=False)  # commit i grana za „O programu“
        return data

    def system_action(fn):
        try:
            return fn()
        except SistemError as e:
            raise HTTPException(e.status, str(e))

    @app.post("/api/modeli/preuzmi")
    def models_download():
        return system_action(lambda: sistem.start_models().to_dict())

    @app.post("/api/program/preuzmi")
    def program_download():
        return system_action(lambda: sistem.start_program().to_dict())

    @app.post("/api/program/instaliraj")
    def program_install():
        system_action(lambda: sistem.install(launcher))
        app.state.shutdown()
        return {"ok": True}

    def cloud(fn):
        try:
            return fn()
        except OblakError as e:
            raise HTTPException(e.status, str(e))

    def account() -> dict:
        return {**oblak.status(), "web": rt.web_url}

    @app.get("/api/nalog")
    def account_status():
        return account()

    @app.post("/api/nalog")
    def account_connect(body: dict):  # web stranica predaje zaseban refresh token programa
        if set(body) != {"refresh"}:
            raise HTTPException(400, "Očekujem samo refresh")
        cloud(lambda: oblak.connect(body["refresh"]))
        return account()

    @app.post("/api/nalog/odjava")
    def account_logout():
        oblak.logout()
        return account()

    def song(song_id: str) -> SongRef:
        try:
            return resolve(app.state.settings, song_id)
        except KeyError:
            raise HTTPException(404, "Nema te pjesme")

    def audio_response(path) -> FileResponse:  # FileResponse daje Range (206, 416, bytes=-N)
        return FileResponse(path, media_type=MEDIA.get(path.suffix.lower(), "application/octet-stream"),
                            headers={"Cache-Control": "no-store"})

    def job_of(song_id: str) -> dict | None:
        j = jobs.for_song(song_id)
        return j.to_dict() if j else None

    models_dir = None if rt.korisnik else ROOT / ".venv-sep" / "models"  # admin: dugmad za dodatke

    def card(r: SongRef) -> dict:
        st = song_state(r, job_of(r.id))
        if models_dir is not None:
            st["dodaci"] = dodaci(st, models_dir, r.work_dir)
        return st

    @app.get("/api/songs")
    def songs():
        return {"songs": [card(r) for r in list_songs(app.state.settings)]}

    @app.get("/api/jobs")
    def job_list():
        return {"jobs": [j.to_dict() for j in jobs.list()]}

    @app.post("/api/songs/{song_id}/jobs")
    def start_job(song_id: str, body: dict):
        ref = song(song_id)
        nivo = body.get("nivo")
        if body.get("vrsta") == "analiza" and nivo and nivo not in NIVOI:
            raise HTTPException(400, f"Nepoznat nivo analize: {nivo}")
        try:
            return jobs.submit(str(body.get("vrsta")), ref, nivo=str(nivo) if nivo else None).to_dict()
        except NeedModels as e:
            raise HTTPException(409, str(e))
        except (ValueError, FileNotFoundError) as e:
            raise HTTPException(400, str(e))

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: str):
        try:
            return jobs.cancel(job_id).to_dict()
        except KeyError:
            raise HTTPException(404, "Nema tog posla")

    @app.post(UPLOAD_PATH)
    async def upload(request: Request, name: str):
        s = app.state.settings
        src = next((x for x in s.sources if x.key == s.default_source), None)
        if src is None:
            raise HTTPException(400, "Nije podešen izvor za nove pjesme (default_source)")
        nivo = request.query_params.get("nivo") or None
        if nivo is not None and nivo not in NIVOI:
            raise HTTPException(400, f"Nepoznat nivo analize: {nivo}")
        ext = Path(name).suffix.lower()
        if ext not in MEDIA:
            raise HTTPException(400, "Pjesma mora biti mp3 ili wav")
        src.training.mkdir(parents=True, exist_ok=True)
        folder = unique_folder(src.training, safe_folder_name(name))
        target = src.training / folder
        target.mkdir()
        part = target / f"audio{ext}.part"
        size = 0
        try:
            with open(part, "wb") as f:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > max_upload:
                        raise HTTPException(413, "Fajl je prevelik (najviše 300 MB)")
                    f.write(chunk)
            if size == 0:
                raise HTTPException(400, "Fajl je prazan")
            part.rename(target / f"audio{ext}")
        except BaseException:
            part.unlink(missing_ok=True)
            shutil.rmtree(target, ignore_errors=True)
            raise
        song_id = f"{src.key}:{folder}"
        try:
            job = jobs.submit("analiza", resolve(app.state.settings, song_id), nivo=nivo).to_dict()
        except (KeyError, ValueError, FileNotFoundError):
            job = None
        return {"id": song_id, "job": job}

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

    @app.get("/api/songs/{song_id}/objava")
    def publication(song_id: str):
        st = published(song(song_id), oblak)
        if not st:
            return {"version_id": None}
        url = f"{rt.web_url.rstrip('/')}/#/verzija/{st['version_id']}" if rt.web_url else None
        return {"version_id": st["version_id"], "revizija": st["revizija"], "url": url,
                "javno": st.get("javno", False), "tekst_javno": st.get("tekst_javno", True)}

    @app.get("/api/songs/{song_id}/youtube")
    def get_youtube(song_id: str):
        return {"youtube": read_izvor(song(song_id)).get("youtube")}

    @app.post("/api/songs/{song_id}/youtube")
    def set_youtube(song_id: str, body: dict):
        link = body.get("youtube")
        if set(body) != {"youtube"} or not isinstance(link, str) or len(link) > 300 or not video_id(link.strip()):
            raise HTTPException(400, "youtube mora biti link na YouTube video (youtube.com ili youtu.be)")
        write_izvor(song(song_id), youtube=link.strip())
        return {"youtube": link.strip()}

    @app.post("/api/songs/{song_id}/objavi")
    def publish_song(song_id: str, body: dict):
        if set(body) - {"javno", "tekst_javno"}:
            raise HTTPException(400, "Dozvoljeni su samo javno i tekst_javno")
        javno, tekst = body.get("javno", False), body.get("tekst_javno", True)
        if not isinstance(javno, bool) or not isinstance(tekst, bool):
            raise HTTPException(400, "javno i tekst_javno moraju biti true ili false")
        ref = song(song_id)
        try:
            return publish(oblak, ref, javno, tekst, rt.web_url)
        except ObjavaError as e:
            raise HTTPException(409, str(e))
        except OblakError as e:
            raise HTTPException(e.status, str(e))

    if not rt.korisnik:
        # koraci nove pjesme po nivou (gornja granica, s modelima): procjena za tooltip prekidača i meni „Analiziraj“
        nivo_koraci = {"brza": ["razdvajanje", "akordi"], "srednja": ["razdvajanje", "stereo", "gitara", "akordi"],
                       "duboka": ["razdvajanje_becruily", "karaoke", "klavir_sw", "stereo", "gitara", "akordi"],
                       "korisnicka": ["razdvajanje", "akordi"]}

        @app.get("/api/analiza/nivoi")
        def nivoi(song_id: str | None = Query(None, alias="song")):
            brzine = jobs.brzine or Brzine(data_dir() / "trajanja.json")
            trajanje = duzina_pjesme(song(song_id)) if song_id else 240.0
            return {"trajanje_s": trajanje, "zadano": ZADANI_NIVO,
                    "nivoi": [{"id": n, "procjena_s": brzine.procjena(nivo_koraci[n], trajanje)} for n in NIVOI]}

    models_dir = None if rt.korisnik else ROOT / ".venv-sep" / "models"  # admin: dugmad za vokale i klavir
    model = "?" if rt.korisnik else _model()
    app.state.model = model  # verzija modela za prvu sačuvanu analizu stare pjesme (pregled je u desktop/review.py)

    @app.get("/api/songs/{song_id}/player")
    def player(song_id: str):
        ref = song(song_id)
        if rt.korisnik:
            return player_data(ref, models=models_dir, model=model)
        from desktop.analize import popravi, zakljucaj

        with zakljucaj(ref.work_dir):  # kraj posla (kuka) ili promjena aktivne ne smiju biti napola pročitani
            if not radi_posao(ref):
                try:
                    popravi(ref.work_dir)  # prekinuto vraćanje aktivne (zatvoren program, zauzet fajl)
                except OSError as e:
                    log.warning("Aktivna analiza %s se ne može popraviti: %s", ref.id, e)
            return player_data(ref, admin=True, models=models_dir, model=model)

    @app.post("/api/songs/{song_id}/aktivna")
    def set_aktivna(song_id: str, body: dict):
        """Admin: sačuvana analiza postaje aktivna (spec 2026-12-11-aktivna-analiza)."""
        from desktop.analize import NIVOI_SVI, stanje, vrati, zakljucaj

        if rt.korisnik:
            raise HTTPException(403, "Samo u admin programu")
        nivo = body.get("nivo")
        if nivo not in NIVOI_SVI:
            raise HTTPException(400, f"Nepoznat nivo analize: {nivo}")
        ref = song(song_id)
        with zakljucaj(ref.work_dir):
            zauzeta(ref)
            if not any(a["nivo"] == nivo for a in stanje(ref.work_dir)["analize"]):
                raise HTTPException(404, "Ta analiza nije urađena")
            try:
                vrati(ref.work_dir, nivo)
            except OSError as e:
                raise HTTPException(500, f"Analiza se nije mogla vratiti ({e}). Izaberi je ponovo kad fajl bude slobodan.")
            return player_data(ref, admin=True, models=models_dir, model=model)

    @app.post("/api/songs/{song_id}/osnova")
    def set_osnova(song_id: str, body: dict):
        """Admin: startna analiza za akorde u editoru. Postojeći nacrt se arhivira (.arhiva) i pravi iznova iz nove
        analize: nacrt iz teksta zadrži oznake akorada, a nacrt modela kreće od teksta (tekst.txt)."""
        from desktop.analize import AKTIVNA, NIVOI_SVI, postavi, stanje, vrati, zakljucaj
        from desktop.priprema import KANDIDAT
        from tools.groundtruth import TEKST, archive_file

        if rt.korisnik:
            raise HTTPException(403, "Samo u admin programu")
        nivo = body.get("nivo")
        if nivo not in NIVOI_SVI:
            raise HTTPException(400, f"Nepoznat nivo analize: {nivo}")
        ref = song(song_id)
        with zakljucaj(ref.work_dir):
            zauzeta(ref)
            st = stanje(ref.work_dir)
            if not any(a["nivo"] == nivo for a in st["analize"]):
                raise HTTPException(404, "Ta analiza nije urađena")
            gt = ref.source.gt / f"{ref.folder}.json"
            chart, tekst = ref.dir / "akordi.txt", ref.dir / TEKST
            kandidat = ref.work_dir / KANDIDAT
            # stanje prije promjene: ako se priprema ne može pokrenuti, nacrt i startna se vrate kakvi su bili
            prije = {p: (p.read_bytes() if p.is_file() else None) for p in (gt, chart, kandidat, ref.work_dir / AKTIVNA)}
            try:  # prvo analiza: ako vraćanje pukne, nacrt ostaje netaknut
                vrati(ref.work_dir, nivo)
            except OSError as e:
                raise HTTPException(500, f"Analiza se nije mogla vratiti ({e}). Nacrt nije diran.")
            postavi(ref.work_dir, aktivna=nivo, osnova=nivo)
            nacrt = gt.is_file()
            prijedlog = kandidat.is_file() and chart.is_file()  # priprema stare startne analize
            if nacrt:
                try:
                    source = json.loads(gt.read_text(encoding="utf-8")).get("source")
                except (OSError, ValueError, AttributeError):
                    source = None
                archive_file(gt, ref.folder)
                archive_file(chart, "akordi")
                gt.unlink()
                if source == "model" and tekst.is_file():
                    chart.write_text(tekst.read_text(encoding="utf-8"), encoding="utf-8")
            kandidat.unlink(missing_ok=True)
            # posao se predaje dok brava drži pjesmu: kuka na početku posla čeka bravu, pa koraci kreću tek poslije
            try:
                posao = jobs.submit("priprema", ref).to_dict() if nacrt or prijedlog else None
            except (ValueError, FileNotFoundError) as e:
                _vrati_osnovu(ref, st, nivo, prije)
                raise HTTPException(409, f"Nacrt se nije mogao pripremiti ({e}). Startna analiza i nacrt su ostali "
                                         "kakvi su bili.")
        return {"posao": posao, "aktivna": nivo, "osnova": nivo}

    def _vrati_osnovu(ref: SongRef, st: dict, nivo: str, prije: dict) -> None:
        """Promjena startne nije uspjela: dosadašnja aktivna analiza i fajlovi nacrta (sa aktivna.json) se vrate."""
        from desktop.analize import vrati

        try:
            if st["aktivna"] and st["aktivna"] != nivo and any(a["nivo"] == st["aktivna"] for a in st["analize"]):
                vrati(ref.work_dir, st["aktivna"])
            for p, data in prije.items():
                if data is None:
                    p.unlink(missing_ok=True)
                else:
                    p.write_bytes(data)
        except OSError as e:
            log.warning("Startna analiza %s se nije mogla vratiti: %s", ref.id, e)

    def radi_posao(ref: SongRef) -> bool:
        j = jobs.for_song(ref.id)
        return j is not None and j.state in ("ceka", "radi")

    def zauzeta(ref: SongRef) -> None:
        j = jobs.for_song(ref.id)
        if j is not None and j.state in ("ceka", "radi"):
            raise HTTPException(409, "Sačekaj da posao na pjesmi završi")

    @app.post("/api/songs/{song_id}/rijeci/poruka/zatvori")
    def close_words_notice(song_id: str):  # „U redu“ na poruci o vraćenim vremenima riječi
        zatvori_poruku(song(song_id).work_dir)
        return {"ok": True}

    if not rt.korisnik:  # pregled akorada i ground truth su samo Elvisovi
        app.include_router(make_router(app.state))

        if rt.repo is not None:
            code_seen = {"t": 0.0}

            @app.get("/api/admin/kod")
            def code_status():  # GitHub se pita najviše jednom u 10 minuta
                fetch = time.monotonic() - code_seen["t"] > 600 or not code_seen["t"]
                if fetch:
                    code_seen["t"] = time.monotonic()
                return stanje(rt.repo, fetch=fetch)

            @app.post("/api/admin/kod/povuci")
            def code_pull():
                try:
                    out = povuci(rt.repo)
                except KodError as e:
                    raise HTTPException(e.status, str(e)) from None
                restart = getattr(app.state, "restart", None)
                if restart:
                    restart()  # novi kod radi tek u novom procesu
                return out

        zdir = zajednica.state_dir(rt)

        def admin_call(fn):
            try:
                return fn()
            except OblakError as e:
                if e.status == 404:  # server skriva admin rute od ostalih naloga
                    raise HTTPException(403, "Povezani nalog nije admin na serveru") from None
                raise HTTPException(e.status, str(e)) from None

        @app.post("/api/zajednica/povuci")
        def community_pull():
            if not oblak.status().get("prijavljen"):
                raise HTTPException(409, "Poveži nalog (gore desno) pa povuci izmjene")
            return admin_call(lambda: zajednica.pull(oblak, zdir))

        @app.get("/api/zajednica")
        def community_list():
            return {"stavke": zajednica.items(app.state.settings, oblak, zdir),
                    "prijavljen": bool(oblak.status().get("prijavljen"))}

        @app.post("/api/zajednica/{vid}/uvezi")
        def community_import(vid: int):
            try:
                ref = zajednica.import_version(app.state.settings, zdir, oblak.server, vid)
            except KeyError:
                raise HTTPException(404, "Te verzije nema u povučenim izmjenama") from None
            except ValueError as e:
                raise HTTPException(422, str(e)) from None
            return {"song_id": ref.id, "folder": str(ref.dir)}

        @app.post("/api/zajednica/{vid}/odbaci")
        def community_dismiss(vid: int):
            if not oblak.server:
                raise HTTPException(409, "Program nema server")
            zajednica.dismiss(zdir, oblak.server, vid)
            return {"ok": True}

        def linked(song_id: str) -> tuple[SongRef, dict]:
            ref = song(song_id)
            try:
                return ref, zajednica.linked_version(ref, oblak, zdir)
            except KeyError:
                raise HTTPException(404, "Nema povučene verzije sa servera za ovu pjesmu (Iz zajednice → Povuci)")

        @app.get("/api/songs/{song_id}/zajednica/prijedlozi")
        def community_proposals(song_id: str):
            ref, v = linked(song_id)
            try:
                out = prijedlozi.proposals(ref, v)
            except ObjavaError as e:
                raise HTTPException(409, str(e))
            return {**out, "version_id": v["id"], "revizija": v.get("revizija"),
                    "autor": (v.get("vlasnik") or {}).get("ime", "")}

        @app.post("/api/songs/{song_id}/zajednica/osnova")
        def community_base(song_id: str):
            ref, v = linked(song_id)
            try:
                prijedlozi.set_base(ref, v)
            except ValueError as e:
                raise HTTPException(409, str(e))
            return {"ok": True, "revizija": v.get("revizija")}

        @app.get("/api/potvrdjene")
        def confirmed_pending():
            return {**pending(app.state.settings, oblak), "prijavljen": bool(oblak.status().get("prijavljen"))}

        @app.post("/api/potvrdjene/objavi")
        def confirmed_publish():
            if not oblak.status().get("prijavljen"):
                raise HTTPException(401, "Prvo se prijavi (poveži nalog)")
            try:
                return publish_confirmed(app.state.settings, oblak, rt.web_url)
            except OblakError as e:
                raise HTTPException(e.status, str(e))

    dist = DIST if dist is None else Path(dist)
    if (dist / "index.html").exists():
        app.mount("/", AppFiles(directory=dist, html=True), name="app")
    else:
        @app.get("/", response_class=HTMLResponse)
        def no_build():
            return NO_BUILD

    app.add_middleware(GuardMiddleware, port=port, upload_paths=(UPLOAD_PATH,), web_origin=rt.web_url)
    return app
