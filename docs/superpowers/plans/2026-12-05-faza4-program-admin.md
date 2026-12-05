# Faza 4: GuitarLab za računar (admin) — plan implementacije

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Jedan lokalni program (FastAPI na 127.0.0.1 + Svelte frontend) u kojem Elvis vidi sve pjesme, pokreće razdvajanje i analizu u pozadini, svira uz mikser (karaoke, backing track) i pregleda/potvrđuje akorde, umjesto servera po pjesmi.

**Odstupanje od speca (moja odluka):** spec kaže da server drži stanje pregleda po pjesmi kao stari server; plan ga ne drži (svaki GET čita disk, svaki POST nosi `data`), jer stari i novi pregled mogu raditi istovremeno na istoj pjesmi, a frontend ionako uvijek ima podatke. Ponašanje za Elvisa je isto.

**Architecture:** Python paket `desktop/` (FastAPI) čita izvore pjesama iz `guitarlab.json`, servira audio i trake s `Range`, vodi red poslova koji pokreće `tools.razdvoji` u `.venv-sep` i `engine` u `.venv` kao procese, i izlaže rute pregleda nad postojećim `tools/groundtruth.py` bez stanja na serveru. Frontend `app/` (Svelte 5 + TypeScript + Vite) ima tri ekrana prema platnu dizajna (Biblioteka, Player, Editor akorada), mikser na Web Audio s time-stretchom (`signalsmith-stretch`, MIT) i logiku pregleda prenesenu iz `tools/pregled.js` u TypeScript.

**Tech Stack:** Python 3.11, FastAPI, uvicorn, httpx (TestClient), pytest; Node 24, Svelte 5, Vite 8, TypeScript, Vitest, svelte-check; `signalsmith-stretch` 1.3.x (MIT); `@fontsource-variable/big-shoulders`, `@fontsource-variable/instrument-sans`, `@fontsource-variable/jetbrains-mono` (OFL-1.1); `material-symbols` (Apache-2.0).

**Spec:** `docs/superpowers/specs/2026-12-05-faza4-program-admin-design.md`

## Global Constraints
- Server sluša samo `127.0.0.1`; podrazumijevani port **47800** (`--port` za drugi).
- Host mora biti `127.0.0.1:<port>` ili `localhost:<port>`; Origin, ako postoji, isto (`http://`). Inače **403** `{"error": "Zahtjev nije s ove stranice"}`.
- POST tijelo: `application/json` (inače **415**), najviše **8 000 000** bajtova (inače **413**). Izuzetak: upload audija, `audio/mpeg` ili `audio/wav`, najviše **300 MB** (314 572 800 bajtova).
- Naziv pjesme i putanje određuje server; ID pjesme je `<key>:<naziv foldera>` i prihvata se samo ako ga je server izlistao (inače **404**).
- Ništa samo za Windows: `pathlib`, Python okruženja kroz `desktop/envs.venv_python` (`Scripts/python.exe` ili `bin/python`), gašenje procesa za oba sistema, pokretanje `GuitarLab.cmd` i `GuitarLab.command`.
- `.venv-sep` (PyTorch) samo kao poseban proces; nikad `import torch`/`audio_separator` u `.venv` kodu.
- Ne commitaju se: audio, trake, `akordi.txt`/`napomene.txt` sadržaj u testovima (testovi prave svoje sintetičke pjesme), `guitarlab.json`, `app/node_modules/`, `app/dist/`.
- `ground_truth/` se piše samo kroz `save_ground_truth` (bez teksta pjesme).
- Izgled: podloga `#121819`, paneli `#1B2527`, okviri `#2F4044`, tekst `#F2EADB`, prigušeno `#A3AFAB`, akcent `#FF8A3D`, bas `#4FC3D9`; Big Shoulders (naslovi, akordi), Instrument Sans (tekst), JetBrains Mono (editor), Material Symbols Rounded; fontovi i ikone iz npm paketa, **bez** `fonts.googleapis.com`.
- Tekstovi na ekranu su na bosanskom/hrvatskom/srpskom, kao na platnu.
- Commit poruke završavaju sa `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; ništa se ne pusha bez Elvisovog pitanja.
- Provjera na pravoj pjesmi samo na **kopiji u privremenom folderu**, nikad na Elvisovom nacrtu.
- Ekrani se rade prema platnu `https://claude.ai/artifact/GHKdCKYZfC1sGnsGAnpuuU` (slug `7bc0752b-e97c-4eae-ba58-d6de2b03e8bb`): pročitati `project/Biblioteka.dc.html`, `project/Main.dc.html`, `project/Editor.dc.html`, `project/Nav.dc.html` alatom `claude-artifacts` `read_file` prije rada na ekranu.

## Review Focus
1. **Prekid ili pad usred razdvajanja** (Otkaži, gašenje servera, nestanak struje): sljedeće pokretanje ne smije uzeti polovičan `sep/<korak>/` ili `stems_model/` kao gotov. Pokriva Task 5 (`test_unfinished_step_is_redone`, `test_stems_model_with_marker_is_not_ready`).
2. **Gašenje procesa na Windowsu:** `.venv\Scripts\python.exe` pokreće dijete (osnovni Python iz uv-a); ugasiti treba cijelo stablo, inače razdvajanje radi dalje. Pokriva Task 6 (`test_cancel_kills_grandchild`).
3. **Nazivi pjesama** s č/ć/đ/š/ž, razmacima, apostrofom i crticom (`Queen - You Don't Fool Me`, `Bijelo Dugme - Đurđevdan`) kroz ID u URL-u, argumente procesa i nazive fajlova. Pokriva Task 2 (`test_ids_roundtrip_unicode_names`) i Task 3 (`test_audio_route_with_unicode_id`).
4. **Nepotpune trake:** nema klavira, `stems_model/` bez `info.json`, samo `audio.wav`, pjesma bez `akordi.txt`. Player mora raditi sa onim što postoji. Pokriva Task 3 (`test_player_without_piano`, `test_player_without_stems_plays_original`, `test_player_without_chart_uses_analysis`).
5. **Stari pregled i novi program na istoj pjesmi:** server nema stanje pregleda, svaki `GET .../review` čita disk, svaki POST nosi `data`. Pokriva Task 7 (`test_review_get_reads_disk_every_time`, `test_review_post_requires_data`).

## Struktura fajlova
```
desktop/__init__.py
desktop/__main__.py        # python -m desktop: port, server, preglednik
desktop/settings.py        # Settings, Source, load_settings
desktop/library.py         # SongRef, list_songs, resolve, song_state, safe_folder_name
desktop/envs.py            # venv_python, kill_tree
desktop/guard.py           # Host/Origin/tip/veličina (ASGI middleware)
desktop/ranges.py          # file_response s Range
desktop/player.py          # player_data
desktop/jobs.py            # Job, JobQueue, commands_for
desktop/priprema.py        # python -m desktop.priprema: kandidat pregleda u fajl
desktop/review.py          # rute pregleda (APIRouter)
desktop/server.py          # create_app
requirements-desktop.txt
guitarlab.example.json
GuitarLab.cmd, GuitarLab.command
tests/desktop/conftest.py  # sintetičke pjesme, TestClient
tests/desktop/test_*.py
app/                       # Vite + Svelte 5 + TS
  package.json, vite.config.ts, tsconfig.json, index.html
  src/main.ts, src/App.svelte, src/theme.css
  src/lib/api.ts, src/lib/router.ts, src/lib/types.ts
  src/lib/review/timeline.ts, src/lib/review/messages.ts      # bivši GL
  src/lib/library/view.ts
  src/lib/audio/mixer.ts, src/lib/audio/transport.ts
  src/lib/player/chords.ts, src/lib/player/shapes.ts, src/lib/player/lyrics.ts
  src/components/… , src/screens/Biblioteka.svelte, Player.svelte, Editor.svelte
  src/**/*.test.ts
```

---

### Task 1: Server kostur, zaštita i serviranje frontenda

**Files:**
- Create: `requirements-desktop.txt` (`-r requirements-core.txt`, `fastapi`, `uvicorn`, `httpx`), `desktop/__init__.py`, `desktop/guard.py`, `desktop/server.py`, `tests/desktop/__init__.py`, `tests/desktop/conftest.py`, `tests/desktop/test_guard.py`
- Modify: `requirements-dev.txt` (dodati `-r requirements-desktop.txt`), `.gitignore` (`guitarlab.json`, `app/node_modules/`, `app/dist/`)

**Interfaces:**
- Produces: `create_app(settings: Settings, cfg: AnalysisConfig, port: int, dist: Path | None = None) -> FastAPI`; `GuardMiddleware(app, port: int, upload_paths: tuple[str, ...])`; `GET /api/ping` → `{"app": "guitarlab"}`; conftest fixture `client` (`TestClient(app, base_url="http://127.0.0.1:47800")`) i `make_library(tmp_path) -> Settings` (Task 2 je puni).
- Consumes: `Settings` iz Task 2 (u ovom tasku dovoljan je prazan `Settings(sources=[], default_source=None)`; Task 2 ga definiše, pa Task 1 i 2 idu zajedno ako je lakše — vidi Step 3).

- [ ] **Step 1: Instalirati pakete**
Run: `.venv\Scripts\python -m pip install -r requirements-desktop.txt`
Expected: fastapi, uvicorn, httpx instalirani.

- [ ] **Step 2: Failing testovi** u `tests/desktop/test_guard.py`:
```python
def test_ping(client): assert client.get("/api/ping").json() == {"app": "guitarlab"}
@pytest.mark.parametrize("headers", [{"Host": "evil.example"}, {"Origin": "https://evil.example"},
                                     {"Origin": "http://127.0.0.1:9999"}])
def test_foreign_requests_get_403(client, headers):
    r = client.get("/api/ping", headers=headers); assert r.status_code == 403 and "error" in r.json()
def test_localhost_host_allowed(client): assert client.get("/api/ping", headers={"Host": "localhost:47800"}).status_code == 200
def test_post_requires_json(client): assert client.post("/api/ping", content=b"x", headers={"Content-Type": "text/plain"}).status_code == 415
def test_post_too_big(client): assert client.post("/api/ping", content=b"{}", headers={"Content-Type": "application/json", "Content-Length": "8000001"}).status_code == 413
def test_index_without_build_explains(client_no_dist): assert "npm run build" in client_no_dist.get("/").text
def test_index_served_from_dist(tmp_path, ...): # dist/index.html postoji → GET / vraća ga
```
(`POST /api/ping` postoji samo za ovaj test i vraća `{"ok": true}`.)

- [ ] **Step 3: Implementacija.** `Settings`/`Source` kao dataclass u `desktop/settings.py` (puna logika učitavanja u Task 2). `GuardMiddleware` je čisti ASGI middleware (ne `BaseHTTPMiddleware`, da upload može ići kao stream): provjera Host/Origin za sve zahtjeve; za POST/PUT tip i `Content-Length` (bez `Content-Length` → 411, osim za upload rute koje broje bajtove same). Frontend: ako `dist/index.html` postoji, `StaticFiles(directory=dist, html=True)` na `/`; inače `GET /` vraća kratku HTML poruku „Frontend nije izgrađen: u folderu app pokreni npm install i npm run build“.

- [ ] **Step 4:** Run `.venv\Scripts\python -m pytest tests/desktop -q` → PASS.
- [ ] **Step 5: Commit** `desktop: server kostur sa zaštitom Host/Origin i serviranjem frontenda`.

---

### Task 2: Izvori, pjesme i stanje

**Files:**
- Create: `desktop/settings.py` (puno), `desktop/library.py`, `guitarlab.example.json` (sadržaj iz speca), `tests/desktop/test_library.py`
- Modify: `tests/desktop/conftest.py` (`make_library`)

**Interfaces:**
- Produces:
  - `Source(key: str, name: str, training: Path, work: Path, gt: Path)`; `Settings(sources: list[Source], default_source: str | None)`.
  - `load_settings(path: Path, root: Path) -> Settings`: ako fajl ne postoji, primjer iz speca; relativne putanje u odnosu na `root`, `~` se širi; nepoznat ključ ili `default_source` koji nije među izvorima → `ValueError`.
  - `SongRef(id: str, source: Source, folder: str)` sa svojstvima `dir` (= `source.training/folder`), `work_dir` (= `source.work/folder`), `paths` (`tools.groundtruth.Paths(source.training, source.work, source.gt)`).
  - `list_songs(s: Settings) -> list[SongRef]` (sortirano po izvoru pa nazivu); `resolve(s: Settings, song_id: str) -> SongRef` (`KeyError` ako nije u listi).
  - `song_state(ref: SongRef, jobs: dict | None = None) -> dict` s ključevima `id, title, artist, source, source_name, akordi ("nema"|"nacrt"|"potvrdjeno"), trake ("nema"|"gotove"), guitar_share, guitar_model, key, tempo, chords (jedinstveni redom, najviše 8), posao`.
  - `audio_file(folder: Path) -> Path | None` (isto pravilo kao `song_paths`: `audio.mp3`, `audio.wav`, pa prvi mp3/wav).
  - `stems_ready(work_dir: Path) -> bool`: `stems_model/` ima `vocals, bass, drums, other` wav, `info.json` i **nema** `.nedovrseno`.
- Consumes: `tools.groundtruth.Paths`, `engine.jsonio.read_json`.

- [ ] **Step 1: Failing testovi** (`make_library(tmp_path)` pravi dva izvora sa sintetičkim wav-ovima; nazivi uključuju `"Bijelo Dugme - Đurđevdan"` i `"Queen - You Don't Fool Me"`, folder `batch2` unutar prvog izvora i `README.md`):
  - `test_default_settings_when_file_missing` — tri izvora `training`, `batch2`, `moje`; `moje.training == Path.home()/"Documents"/"GuitarLab"`.
  - `test_settings_reject_unknown_default` → `ValueError`.
  - `test_lists_only_song_folders` — `README.md`, folder bez audija i folder `batch2` (koji je sam izvor) nisu pjesme.
  - `test_ids_roundtrip_unicode_names` — `resolve(s, ref.id) == ref` za svaku; ID ima oblik `"training:Bijelo Dugme - Đurđevdan"`.
  - `test_resolve_rejects_unknown_and_traversal` — `"training:../x"`, `"nepoznat:a"`, `"training:"` → `KeyError`.
  - `test_state_chart_and_review` — bez `akordi.txt` → `"nema"`; s `akordi.txt` bez GT → `"nacrt"`; GT `reviewed: true` → `"potvrdjeno"`.
  - `test_state_stems_and_analysis` — `stems_model` + `info.json` `{"guitar_share": 0.37, "guitar_model": "becruily"}` → `trake == "gotove"`, `guitar_share == 0.37`; `analysis.json` `{"key": "Bm", "tempo": 129.2, "chords": [...]}` → `key == "Bm"`, `tempo == 129`.
  - `test_title_and_artist_split` — `"Smak - Ljudi nije fer"` → artist `"Smak"`, title `"Ljudi nije fer"`; naziv bez „ - “ → artist `""`.
- [ ] **Step 2:** Run `pytest tests/desktop/test_library.py -v` → FAIL (nema modula).
- [ ] **Step 3: Implementacija** prema Interfaces. Izvor se ne gleda dublje od jednog nivoa; folder čija je putanja jednaka `training` putanji nekog drugog izvora se preskače. Iz `analysis.json`: `key` je string iz `engine/key.estimate_key` (npr. `"C"`, `"Bm"`; `"N"` → `None`), `tempo` se zaokruži na cijeli broj.
- [ ] **Step 4:** Run `pytest tests/desktop -q` → PASS.
- [ ] **Step 5: Commit** `desktop: izvori pjesama, ID-evi i stanje pjesme`.

---

### Task 3: Rute pjesama: spisak, audio s Range, podaci za Player

**Files:**
- Create: `desktop/ranges.py`, `desktop/player.py`, `tests/desktop/test_songs.py`
- Modify: `desktop/server.py`

**Interfaces:**
- Produces:
  - `GET /api/songs` → `{"songs": [song_state…]}`.
  - `GET /api/songs/{id}/audio`, `GET /api/songs/{id}/stems/{name}` (`name` ∈ `guitar, vocals, bass, drums, piano, other, bez_gitare, bez_vokala`); `file_response(path: Path, range_header: str | None, media_type: str) -> Response` (200 cijeli, 206 dio, 416 izvan; pravila kao `tools/pregled.py._audio`, uključujući `bytes=-N`).
  - `GET /api/songs/{id}/player` → `player_data(ref) -> dict`: `{id, title, artist, key, tempo, transpose, chords: [{c, s, e, sec, flag, confirmed}], lines: list | None, sections: list, audio: str, stems: [{name, url}], guitar_model, chords_source: "ground_truth" | "analiza" | None}`.
  - `{id}` u ruti je jedan segment putanje: frontend šalje `encodeURIComponent(id)`; ruta ga prima kao `{song_id}` (ID ne sadrži `/`).
- Consumes: `resolve`, `audio_file`, `stems_ready` (Task 2); `tools.groundtruth.load_draft`.

- [ ] **Step 1: Failing testovi:**
  - `test_songs_list` — broj i ID-evi kao `list_songs`.
  - `test_audio_supports_range` — `Range: bytes=0-99` → 206, 100 bajtova, `Content-Range: bytes 0-99/<size>`; `bytes=-10` → zadnjih 10; `bytes=999999999-` → 416.
  - `test_audio_route_with_unicode_id` — `GET /api/songs/{quote("training:Bijelo Dugme - Đurđevdan")}/audio` → 200.
  - `test_unknown_song_404` i `test_unknown_stem_404` (`stems/../../x`, `stems/audio`).
  - `test_player_with_draft` — pjesma s `akordi.txt` i GT nacrtom → `chords_source == "ground_truth"`, `lines` nije prazan, `sections` iz nacrta.
  - `test_player_without_chart_uses_analysis` — samo `analysis.json` → `chords_source == "analiza"`, `lines is None`, akordi iz analize.
  - `test_player_without_stems_plays_original` — `stems == []`, `audio` URL postoji.
  - `test_player_without_piano` — `stems_model` bez `piano.wav` → nema `piano` u `stems`, `bez_gitare`/`bez_vokala` se **ne** nude kao trake miksera (samo `guitar, vocals, bass, drums, piano?, other`).
  - `test_player_nothing` — bez GT i analize → `chords == []`, `chords_source is None`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3: Implementacija.** `player_data`: GT nacrt kroz `load_draft(ref.folder, ref.paths)` samo kad postoje i `akordi.txt` i GT; `FileNotFoundError` → pada na analizu. Trake iz `stems_model` samo kad `stems_ready`.
- [ ] **Step 4:** PASS (`pytest tests/desktop -q`).
- [ ] **Step 5: Commit** `desktop: spisak pjesama, audio s Range i podaci za player`.

---

### Task 4: Dodavanje pjesme (upload)

**Files:**
- Modify: `desktop/library.py` (`safe_folder_name`, `unique_folder`), `desktop/server.py`
- Create: `tests/desktop/test_upload.py`

**Interfaces:**
- Produces: `safe_folder_name(filename: str) -> str` (bez ekstenzije; uklanja `<>:"/\|?*` i kontrolne znakove; skida tačke i razmake na kraju; prazno → `"Pjesma"`); `unique_folder(parent: Path, name: str) -> str` (`name`, `name (2)`, `name (3)`…). `POST /api/songs/upload?name=<ime fajla>` s tijelom audija → `{"id": ..., "job": <job dict ili null>}`; upisuje `<default_source.training>/<folder>/audio.<mp3|wav>`; posao Analiza dodaje Task 6 (do tada `job` je `null`).
- Consumes: `Settings.default_source`.

- [ ] **Step 1: Failing testovi:**
  - `test_safe_folder_name` — `"AC/DC: Back?.mp3"` → `"ACDC Back"`; `"  .mp3"` → `"Pjesma"`; `"Đurđevdan.wav"` → `"Đurđevdan"`.
  - `test_unique_folder` — postoje `X` i `X (2)` → `X (3)`.
  - `test_upload_writes_audio` — `audio/mpeg`, ime `"Moja pjesma.mp3"` → fajl `audio.mp3` u `moje/Moja pjesma/`, odgovor ima `id == "moje:Moja pjesma"`, pjesma je u `GET /api/songs`.
  - `test_upload_rejects_type` — `text/plain` → 415; ekstenzija `.exe` uz `audio/mpeg` → 400.
  - `test_upload_too_big` — limit u testu smanjen (`create_app(..., max_upload=1000)`), tijelo 1001 bajt → 413 i **nema** polovičnog foldera.
  - `test_upload_without_default_source` → 400 s porukom.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3: Implementacija:** tijelo se čita kao stream u privremeni fajl u istom folderu i preimenuje na kraju; prekoračenje briše privremeni fajl i folder.
- [ ] **Step 4:** PASS.
- [ ] **Step 5: Commit** `desktop: dodavanje pjesme prevlačenjem`.

---

### Task 5: Razdvajanje: napredak i nedovršeni koraci

**Files:**
- Modify: `tools/razdvoji.py`, `tests/test_razdvoji.py`

**Interfaces:**
- Produces: `MARKER = ".nedovrseno"`; `_run(out, src, local=None)` briše folder koji ima `MARKER`, prije razdvajanja upiše `MARKER`, a briše ga tek kad separator završi; `separate_song(song, training, work, progress=None)` — `progress(korak: str, gotovo: float)` se zove sa `("demucs6s", 0)`, `("demucs6s", 1)`, … `("becruily_guitar", …)`, `("becruily_demucs6s", …)`, `("spremanje", …)`; `stems_model/` dobija `MARKER` na početku pisanja, `info.json` se piše zadnji, pa se `MARKER` briše. CLI `--progress` ispisuje svaki poziv kao JSON red `{"korak": ..., "gotovo": ...}` na stdout (uz `flush`).
- Consumes: ništa novo.

- [ ] **Step 1: Failing testovi** (bez PyTorcha: `monkeypatch.setattr(razdvoji, "_separator", fake)` gdje `fake(out, local)` vraća objekat sa `separate(src)` koji upiše sintetičke `audio_(Vocals)_x.wav` itd.):
  - `test_unfinished_step_is_redone` — folder `sep/demucs6s` s jednim wav-om **i** `MARKER` → `_run` pozove separator ponovo i na kraju nema `MARKER`.
  - `test_finished_step_is_reused` — bez `MARKER` → separator se ne poziva.
  - `test_stems_model_with_marker_is_not_ready` — kroz `desktop.library.stems_ready` (preskočiti ako `desktop` nije uvezen u `.venv-sep`; test je u `tests/desktop/test_library.py`).
  - `test_progress_steps_in_order` — `separate_song(..., progress=rec)` za udio gitare ispod praga daje `["demucs6s", "spremanje"]` koraka (svaki s 0 pa 1), iznad praga `["demucs6s", "becruily_guitar", "becruily_demucs6s", "spremanje"]`.
  - `test_cli_progress_prints_json_lines` — `main([... , "--progress"])` uz lažni separator, `capsys` → svaki red je JSON s ključevima `korak` i `gotovo`.
- [ ] **Step 2:** Run `.venv\Scripts\python -m pytest tests/test_razdvoji.py -v` → FAIL.
- [ ] **Step 3: Implementacija** prema Interfaces.
- [ ] **Step 4:** PASS u `.venv`; ručno `.venv-sep\Scripts\python -m tools.razdvoji --help` radi.
- [ ] **Step 5: Commit** `razdvajanje: napredak po koracima i ponavljanje nedovršenih koraka`.

---

### Task 6: Red poslova

**Files:**
- Create: `desktop/envs.py`, `desktop/jobs.py`, `tests/desktop/test_jobs.py`
- Modify: `desktop/server.py` (rute), `desktop/library.py` (`song_state` dobija `posao`), upload iz Task 4 pokreće Analizu

**Interfaces:**
- Produces:
  - `venv_python(root: Path, name: str) -> Path` (`Scripts/python.exe` pa `bin/python`; inače `FileNotFoundError` s porukom „Nema okruženja <name>“).
  - `kill_tree(proc: subprocess.Popen) -> None` (Windows: `taskkill /PID <pid> /T /F`; ostalo: `os.killpg(proc.pid, SIGTERM)`, procesi se pokreću sa `start_new_session=True`).
  - `Job(id: str, song_id: str, kind: str, lane: str, steps: list[str], state: "ceka"|"radi"|"gotovo"|"greska"|"otkazano", step: str | None, progress: float, error: str | None, cleanup: list[Path])`, `Job.to_dict()`.
  - `commands_for(kind: str, ref: SongRef, root: Path) -> list[tuple[str, list[str]]]` — parovi (naziv koraka, komanda):
    - `"razdvajanje"` → `[("razdvajanje", [<.venv-sep python>, "-m", "tools.razdvoji", ref.folder, "--training", str(ref.source.training), "--work", str(ref.source.work), "--progress"])]`;
    - `"analiza"` → razdvajanje (ako `not stems_ready`) + `("akordi", [sys.executable, "-m", "engine", "analyze-stems", str(ref.work_dir / "stems_model")])`;
    - `"priprema"` → `[("priprema", [sys.executable, "-m", "desktop.priprema", ref.folder, "--training", …, "--work", …, "--gt", …])]`.
  - `JobQueue(root: Path, run=subprocess.Popen)`: `submit(kind, ref) -> Job` (isti posao za istu pjesmu koji čeka ili radi se ne duplira — vraća postojeći), `cancel(job_id) -> Job`, `list() -> list[Job]`, `for_song(song_id) -> Job | None`, `shutdown()`. Dvije trake (`lane`): `"teski"` (razdvajanje, analiza) i `"laki"` (priprema); u svakoj traci jedan posao u isto vrijeme, redom predaje. Radni procesi se prate u nitima; stdout redovi koji su JSON `{"korak","gotovo"}` ažuriraju `step`/`progress`; zadnji neprazan red stderr-a je `error` kad je izlazni kod ≠ 0.
  - `cleanup` pri otkazivanju: za razdvajanje `ref.work_dir/"sep"` podfolderi s `.nedovrseno` i `stems_model` s `.nedovrseno` (marker iz Task 5 to već čini sigurnim; brisanje je samo da ne ostane smeće).
  - Rute: `GET /api/jobs` → `{"jobs": [...]}`; `POST /api/songs/{id}/jobs` `{"vrsta": "razdvajanje"|"analiza"|"priprema"}` → job; `POST /api/jobs/{job}/cancel`. Nepoznata vrsta → 400; nepoznat posao → 404.
  - `create_app` gasi red na shutdown.
- Consumes: `SongRef`, `stems_ready` (Task 2), `--progress` (Task 5).

- [ ] **Step 1: Failing testovi** (lažne komande kroz `monkeypatch` na `commands_for`: `[sys.executable, "-c", "<skripta>"]`):
  - `test_jobs_run_in_order_one_at_a_time` — dva teška posla; drugi je `"ceka"` dok prvi radi; oba završe `"gotovo"`.
  - `test_light_lane_runs_beside_heavy` — teški radi (skripta čeka fajl-signal), laki završi.
  - `test_progress_lines_update_job` — skripta ispiše `{"korak":"demucs6s","gotovo":0.5}` → `job.step == "demucs6s"`, `progress == 0.5`.
  - `test_error_keeps_last_stderr_line` — izlaz 1, stderr `"x\nGreška: nema fajla\n"` → `state == "greska"`, `error == "Greška: nema fajla"`.
  - `test_cancel_kills_grandchild` — skripta pokrene dijete (`subprocess.Popen([sys.executable, "-c", "import time,os; open(pidfile,'w').write(str(os.getpid())); time.sleep(60)"])`) i čeka; nakon `cancel` u roku 5 s proces s tim PID-om ne postoji (`psutil` nije dozvoljen: na Windowsu `tasklist /FI "PID eq <pid>"`, inače `os.kill(pid, 0)` → `ProcessLookupError`); `state == "otkazano"`.
  - `test_same_job_not_duplicated` — dva `submit("analiza", ref)` → isti `id`.
  - `test_venv_python_both_layouts` — `tmp/.venv-sep/Scripts/python.exe` i `tmp/.venv-sep/bin/python` se nalaze; bez njih `FileNotFoundError`.
  - `test_jobs_routes` — POST posla, GET spisak, cancel, nepoznata vrsta 400.
  - `test_upload_starts_analysis` — upload vraća `job.kind == "analiza"`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3: Implementacija** prema Interfaces.
- [ ] **Step 4:** PASS.
- [ ] **Step 5: Commit** `desktop: red poslova za razdvajanje, analizu i pripremu pregleda`.

---

### Task 7: Rute pregleda (bez stanja na serveru) i priprema kandidata

**Files:**
- Create: `desktop/review.py`, `desktop/priprema.py`, `tests/desktop/test_review.py`
- Modify: `desktop/server.py`

**Interfaces:**
- Produces:
  - `KANDIDAT = "pregled_kandidat.json"` (u `ref.work_dir`; **ne** `kandidat.json`, to je GP nacrt u batch2).
  - `python -m desktop.priprema <pjesma> --training --work --gt [--config]` → `build_candidate` i upis u `work/<pjesma>/pregled_kandidat.json`.
  - `review_data(ref, cfg) -> dict | None`: `load_draft` ako GT postoji, inače `pregled_kandidat.json` (uz svježe `lines` iz `akordi.txt` kroz `chart_lines`), inače `None`.
  - `GET /api/songs/{id}/review` → podaci; `None` → **409** `{"error": "Pregled nije pripremljen", "priprema": true}`; pjesma bez `akordi.txt` → 404.
  - `POST /api/songs/{id}/review/<ruta>` za `realign, chart/text, sections/solo, sections/boundary, sections/vocal, chord, chart/transpose, chart/fill, chart/check, chart, save` — ista tijela i odgovori kao `tools/pregled.py`, ali **`data` je obavezan** u svakoj ruti (osim `chart/fill` koja ga ne koristi) — bez njega 400; `data["song"]` se uvijek prepisuje sa `ref.folder`; greške `ValueError, FileNotFoundError, KeyError, TypeError` → 400 `{"error"}`; tekst preko `MAX_CHART_TEXT` → 413.
  - Uspješan `save` briše `pregled_kandidat.json` (nacrt je sad u GT).
- Consumes: sve funkcije iz `tools/groundtruth.py` i `tools/lyricfill.fill_lyrics` kao u `tools/pregled.py`.

- [ ] **Step 1: Failing testovi:** prenijeti sve testove iz `tests/test_pregled.py` na `TestClient` i nove rute (`test_get_song` → `test_review_get`, `test_save_draft_then_confirm`, `test_save_ignores_client_song_name`, `test_save_rejects_foreign_requests` (403/415), `test_save_validates_chords`, `test_save_rejects_gap_between_chords`, `test_chart_text_route_returns_file`, `test_chart_apply_writes_and_merges`, `test_chart_apply_rejects_foreign_and_huge`, `test_chart_check_route`, `test_chart_fill_route_places_pasted_lyrics_without_writing`, `test_section_routes`, `test_chord_route_changes_label`, `test_transpose_route_changes_text_not_track`, `test_realign_bad_chart`) s istim tvrdnjama. Plus:
  - `test_review_409_before_priprema` i `test_priprema_writes_candidate_then_review_works` (poziv `desktop.priprema.main([...])` u istom procesu).
  - `test_review_get_reads_disk_every_time` — GET, pa promjena GT fajla izvana (npr. drugi akord promijenjen), pa GET → nova vrijednost.
  - `test_review_post_requires_data` — `POST .../review/save {"confirm": false}` → 400.
  - `test_save_removes_candidate`.
  - `test_review_unknown_route_404`.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3: Implementacija:** `APIRouter` s prefiksom `/api/songs/{song_id}/review`; mapa ruta na funkcije umjesto niza `if`-ova.
- [ ] **Step 4:** PASS: `pytest tests/desktop -q` i cijeli `pytest -q`.
- [ ] **Step 5: Commit** `desktop: rute pregleda za sve pjesme, bez stanja na serveru`.

---

### Task 8: Pokretanje programa

**Files:**
- Create: `desktop/__main__.py`, `GuitarLab.cmd`, `GuitarLab.command`, `tests/desktop/test_main.py`
- Modify: `README.md` (odjeljak „Program za računar“: pokretanje, prečica na radnoj površini, `guitarlab.json`)

**Interfaces:**
- Produces: `main(argv=None) -> int` s opcijama `--port` (47800), `--settings` (`guitarlab.json`), `--config`, `--no-browser`; `port_owner(port: int) -> "nas" | "drugi" | "slobodan"` (TCP spoj na 127.0.0.1; `GET /api/ping` vraća `{"app": "guitarlab"}` → `"nas"`). `"nas"` → samo otvori preglednik, izlaz 0; `"drugi"` → poruka „Port 47800 je zauzet drugim programom; pokreni s --port“ i izlaz 1. Server: `uvicorn.run(app, host="127.0.0.1", port=port)`.
  - `GuitarLab.cmd`: `cd /d "%~dp0"`; ako `app\dist\index.html` ne postoji, `cd app && npm install && npm run build`; pa `.venv\Scripts\python -m desktop`. `GuitarLab.command`: isto za bash (`cd "$(dirname "$0")"`, `.venv/bin/python`). Ponovna gradnja kad je `app/src` noviji ostaje za Task 9 (`npm run build` je brz; skripta gradi ako je bilo koji fajl u `app/src` noviji od `app/dist/index.html` — u `.cmd` preko `powershell -NoProfile -Command`, u `.command` preko `find -newer`).
- Consumes: `create_app`, `load_settings`.

- [ ] **Step 1: Failing testovi:** `test_port_owner_free`, `test_port_owner_ours` (server iz `create_app` u niti na slučajnom portu), `test_port_owner_other` (običan socket server koji ne odgovara HTTP-om) → `"drugi"`.
- [ ] **Step 2:** FAIL. **Step 3:** implementacija. **Step 4:** PASS i ručno `.venv\Scripts\python -m desktop --no-browser` → `curl http://127.0.0.1:47800/api/ping`.
- [ ] **Step 5: Commit** `desktop: pokretanje programa i prečice za Windows i Mac`.

---

### Task 9: Frontend kostur: Svelte, tema, navigacija, API

**Files:**
- Create: `app/package.json` (skripte `dev`, `build`, `check` = `svelte-check`, `test` = `vitest run`), `app/vite.config.ts` (proxy `/api` → `http://127.0.0.1:47800`), `app/tsconfig.json`, `app/index.html`, `app/src/main.ts`, `app/src/App.svelte`, `app/src/theme.css`, `app/src/lib/api.ts`, `app/src/lib/router.ts`, `app/src/lib/types.ts`, `app/src/components/Nav.svelte`, `app/src/lib/router.test.ts`, `app/src/lib/api.test.ts`
- Modify: `README.md` (razvoj frontenda)

**Interfaces:**
- Produces:
  - `types.ts`: `SongState`, `PlayerData`, `Chord {c, s, e, sec, flag, confirmed}`, `Job`, `ReviewData` — polja tačno kao JSON iz Task 2/3/6/7.
  - `api.ts`: `songs(): Promise<SongState[]>`, `player(id)`, `jobs()`, `startJob(id, vrsta)`, `cancelJob(jobId)`, `upload(file: File)`, `review(id)`, `reviewPost<T>(id, route, body)`; greška servera → `ApiError(status, message, body)` s porukom iz `{"error"}`; `songUrl(id, ...rest)` koristi `encodeURIComponent(id)`.
  - `router.ts`: `parseHash(hash: string): Route` gdje je `Route = {name: "biblioteka"} | {name: "player", id} | {name: "editor", id}`; `href(route): string` (`#/`, `#/pjesma/<enc>`, `#/pjesma/<enc>/uredi`); nepoznat hash → biblioteka.
  - `theme.css`: CSS varijable iz Global Constraints, fontovi iz `@fontsource-variable/*`, `material-symbols/rounded.css`.
  - `Nav.svelte`: logo „GUITARLAB“ s narandžastom tačkom-lampicom i samo „Moja biblioteka“ (prema `project/Nav.dc.html`).
- Consumes: rute iz Task 1–7.

- [ ] **Step 1:** `npm create vite@latest app -- --template svelte-ts` (ili ručno ista struktura), pa `npm install -D vitest svelte-check` i `npm install signalsmith-stretch @fontsource-variable/big-shoulders @fontsource-variable/instrument-sans @fontsource-variable/jetbrains-mono material-symbols`. Provjeriti licence u `node_modules/*/package.json` (MIT/OFL/Apache) i upisati ih u `app/README.md`.
- [ ] **Step 2: Failing testovi:** `parseHash("#/pjesma/training%3ASmak%20-%20Ljudi")` → `{name: "player", id: "training:Smak - Ljudi"}`; `href` i `parseHash` su inverzni za ID s `Đ`, apostrofom i razmakom; `"#/bla"` → biblioteka. `api.test.ts` sa `fetch` zamjenom: 409 s `{"error": "Pregled nije pripremljen", "priprema": true}` → `ApiError` sa `status 409` i `body.priprema === true`; `songUrl("batch2:A/B", "audio")` → `"/api/songs/batch2%3AA%2FB/audio"`.
- [ ] **Step 3:** `cd app && npm test` → FAIL. **Step 4:** implementacija; `npm test`, `npm run check`, `npm run build` prolaze; `python -m desktop` servira `app/dist` i prikazuje navigaciju (provjera u ugrađenom pregledniku, nema zahtjeva prema `fonts.googleapis.com` u `read_network_requests`).
- [ ] **Step 5: Commit** `app: Svelte kostur, tema s platna, navigacija i API klijent`.

---

### Task 10: Logika pregleda u TypeScriptu

**Files:**
- Create: `app/src/lib/review/timeline.ts`, `app/src/lib/review/messages.ts`, `app/src/lib/review/timeline.test.ts`, `app/src/lib/review/messages.test.ts`

**Interfaces:**
- Produces: iste funkcije i ponašanje kao `GL` u `tools/pregled.js`, tipizirano (`Chord[]` iz `types.ts`): `timeline.ts` — `setBoundary, pushBoundary, setTextStart, setTextEnd, tapStartIndex, confirmAll, resizeEdge, confirmTarget, deleteChord, sectionBoundary, isInstrumental`; `messages.ts` — `plural, checkMessage, fillMessage, sectionMessage, transposeLabel, toneShiftLabel, textShift, shiftOptions` (tačna lista = sve što `GL` izvozi; pročitati `tools/pregled.js` do kraja).
- Consumes: `types.ts`.

- [ ] **Step 1:** Prenijeti **svih 29** testova iz `tests/js/pregled.test.js` u Vitest, s istim nazivima i tvrdnjama (`assert.deepStrictEqual` → `expect(...).toEqual`).
- [ ] **Step 2:** `npm test` → FAIL. **Step 3:** prenijeti kod. **Step 4:** PASS; stari `tests/js/pregled.test.js` i dalje prolazi (stari pregled radi do Task 16).
- [ ] **Step 5: Commit** `app: logika granica i poruka pregleda u TypeScriptu`.

---

### Task 11: Ekran Biblioteka

**Files:**
- Create: `app/src/lib/library/view.ts`, `app/src/lib/library/view.test.ts`, `app/src/lib/jobs.ts` (store koji pita `GET /api/jobs` svake 1 s dok ima posla u stanju `ceka`/`radi`, inače svakih 10 s), `app/src/screens/Biblioteka.svelte`, `app/src/components/SongCard.svelte`, `app/src/components/DropZone.svelte`, `app/src/components/JobSteps.svelte`
- Modify: `app/src/App.svelte`

**Interfaces:**
- Produces: `groupBySource(songs: SongState[], query: string, order: "naziv" | "izvodjac"): {source: string, name: string, songs: SongState[]}[]` (pretraga bez obzira na velika slova i dijakritiku: `"djurdjevdan"` i `"đurđevdan"` nalaze `Đurđevdan`; `đ`→`dj`, ostali dijakritici skinuti); `jobLabel(job: Job): string` (`"Razdvajanje traka 40 %"`, `"Čeka"`, `"Greška: …"`); `stepList(kind): string[]` (`analiza` → `["Razdvajanje traka", "Akordi i tempo"]`).
- UI prema `project/Biblioteka.dc.html` (samo kartica „Moje“): naslov, pretraga, redoslijed, zona za prevlačenje (mp3/wav; drugi tip → poruka bez slanja), kartice s nazivom, izvođačem, tonalitetom, tempom, akordima, oznakama `nacrt`/`potvrđeno`/`bez akorada`, `gitara 37 % · becruily`, dugmad Vježbaj, Uredi akorde (samo kad `akordi !== "nema"`), Razdvoji trake (kad `trake === "nema"`), Analiziraj (kad nema `key`), i blok posla s koracima i „Otkaži“ kao na platnu.
- Consumes: `api.ts`, `router.ts`.

- [ ] **Step 1: Failing testovi** za `groupBySource` (grupe redom izvora, pretraga s dijakritikom, sortiranje po izvođaču pa nazivu), `jobLabel`, `stepList`.
- [ ] **Step 2:** FAIL. **Step 3:** implementacija. **Step 4:** `npm test`, `npm run check` PASS; ručno u ugrađenom pregledniku na privremenoj biblioteci (`guitarlab.json` u scratchpadu, `--settings`): kartice, pretraga, upload malog wav-a pokrene posao, „Otkaži“ radi. Screenshot.
- [ ] **Step 5: Commit** `app: ekran Biblioteka s poslovima u pozadini`.

---

### Task 12: Mikser i transport (Web Audio)

**Files:**
- Create: `app/src/lib/audio/mixer.ts`, `app/src/lib/audio/mixer.test.ts`, `app/src/lib/audio/transport.ts`, `app/src/lib/audio/transport.test.ts`

**Interfaces:**
- Produces:
  - `mixer.ts`: `type Track = "guitar"|"bass"|"vocals"|"drums"|"piano"|"other"`; `MixState {volume: Record<Track, number>, solo: Set<Track>, mute: Set<Track>, preset: "sve"|"karaoke"|"backing"|null}`; `preset(name, tracks): MixState` (karaoke: vocals 0, ostalo 1; backing: guitar 0, ostalo 1; sve: sve 1, bez solo/mute); `gains(m: MixState, tracks: Track[]): Record<Track, number>` (ako ima solo, svira samo solo, i to sa svojom jačinom; mute uvijek 0; inače `volume`); `setVolume(m, t, v)` vraća novo stanje s `preset: null`; `save(id, m)`/`load(id, tracks)` u `localStorage` (ključ `gl.mix.<id>`; nepoznate trake se ignorišu).
  - `transport.ts`: `class Transport` nad `AudioContext`: `load(urls: Record<string, string>, onProgress?)`, `play()`, `pause()`, `seek(t)`, `setRate(0.5|0.75|1)`, `setLoop(a: number|null, b: number|null)`, `setGains(g)`, `time(): number`, `duration`, `playing`, događaj `onend`. Svaka traka: dekodiran `AudioBuffer` → `SignalsmithStretch` čvor (`signalsmith-stretch`) → `GainNode` → izlaz; sve trake se pokreću/zaustavljaju/pomjeraju istim `schedule` pozivom s istim `outputTime` (sinhrono). Petlja: kad `time() >= b`, `seek(a)`. Čista logika vremena izdvojena u `clock(rate, startedAt, offset, now): number` i `loopTarget(t, a, b): number | null` radi testiranja.
  - Pjesma bez traka: isti `Transport` s jednom „trakom“ `audio`.
- Consumes: `signalsmith-stretch` (pročitati njegov README u `node_modules/signalsmith-stretch` za `addBuffers`/`schedule`).

- [ ] **Step 1: Failing testovi:** `gains` za karaoke (vocals 0), backing (guitar 0), solo bas (samo bas > 0), solo + mute iste trake (0), `setVolume` briše preset; `load` ignoriše nepoznate trake; `clock(0.5, 10, 4, 14) === 6`; `loopTarget(20.01, 10, 20) === 10`, `loopTarget(15, 10, 20) === null`, `loopTarget(5, null, 20) === null`.
- [ ] **Step 2:** FAIL. **Step 3:** implementacija. Ako API biblioteke ne dopušta isto `outputTime` za više čvorova, upisati odluku (`Ruling:`) i koristiti jedan zajednički `AudioWorklet` sat — ne `<audio>` elemente.
- [ ] **Step 4:** PASS; ručno: test stranica u `app` (privremena ruta `#/proba-zvuka`, briše se prije commita) sa dvije sintetičke trake (sinus 440 Hz u lijevom kanalu i klik na doba) potvrdi sinhronost i brzinu 50 % bez promjene visine (ton ostaje 440 Hz — provjeriti `AnalyserNode` vrhom spektra u `javascript_tool`).
- [ ] **Step 5: Commit** `app: mikser i transport s time-stretchom`.

---

### Task 13: Ekran Player

**Files:**
- Create: `app/src/lib/player/chords.ts`, `app/src/lib/player/shapes.ts`, `app/src/lib/player/lyrics.ts` (+ `*.test.ts`), `app/src/screens/Player.svelte`, `app/src/components/ChordCard.svelte`, `app/src/components/ChordDiagram.svelte`, `app/src/components/Mixer.svelte`, `app/src/components/Lyrics.svelte`, `app/src/components/SongFlow.svelte`, `app/src/components/Transport.svelte`
- Modify: `app/src/App.svelte`

**Interfaces:**
- Produces:
  - `chords.ts`: `playable(chords: Chord[]): Chord[]` (bez `X` i `N`, a susjedni isti spojeni); `nowAndNext(chords, t, n = 3): {now: Chord | null, left: number, next: {chord: Chord, in: number}[]}`.
  - `shapes.ts`: `Shape {frets: (number | null)[] /* 6 žica E A D G B e, null = ne svira */, base: number, barre: number | null}`; `shapeFor(label: string): Shape | null` — H = B, `/bas` se ignoriše za hvat, otvoreni hvatovi za `C A G E D Am Em Dm E7 A7 D7 G7 B7 C7 Am7 Em7 Dm7 Cmaj7 Fmaj7 Amaj7 Dmaj7 Gmaj7`, inače E-oblik ili A-oblik barre (bliži nultom pragu) za `""`, `m`, `7`, `m7`, `maj7`; ostalo (`sus4`, `dim`…) → `null`.
  - `lyrics.ts`: `tokenMap(data: PlayerData): Map<number, {line: [sec: number, line: number], k: number}>` — i-ti akord iz `chords` (bez X) dobija k-ti akord teksta u svom dijelu (`sec`) redom; dio s manje tokena nego akorada mapira koliko ima; `activeToken(data, map, t)`.
  - Player prema `project/Main.dc.html` (bez vrata, taba, drugog tonaliteta, kapodastera, fokusa i PDF-a): zaglavlje (naziv, izvođač, tonalitet, tempo, „Uredi akorde“ kad ima `akordi.txt`), transport (play/pauza, vrijeme, traka napretka, brzina 50/75/100, petlja A–B), kartice „Sada“ + 3 sljedeća s dijagramom, mikser „Trake“ (klizač, Solo, Mute, dugmad Sve / Karaoke / Backing track; pamti se po pjesmi), tekst s akordima (akord koji svira istaknut, stih u vidu), tok pjesme (klik premotava). Razmaknica = play/pauza. Bez traka: poruka i dugme „Razdvoji trake“. Bez akorada: „Analiziraj“. Greška učitavanja/dekodiranja → poruka na ekranu.
- Consumes: `Transport`, `mixer` (Task 12), `api.player` (Task 3/9).

- [ ] **Step 1: Failing testovi:** `nowAndNext` (prije prvog akorda `now === null`; u sredini; zadnji akord nema sljedećih; X se preskače), `shapeFor("Bm")` → `frets [null,2,4,4,3,2]`, `shapeFor("E")` → `[0,2,2,1,0,0]`, `shapeFor("F#")` → `[2,4,4,3,2,2]`, `shapeFor("H7") ` = `shapeFor("B7")`, `shapeFor("D/F#")` = `shapeFor("D")`, `shapeFor("Esus4") === null`; `tokenMap` za dio s izbrisanim akordom i za akorde van teksta.
- [ ] **Step 2:** FAIL. **Step 3:** implementacija. **Step 4:** `npm test`, `npm run check` PASS; ručno na kopiji Smaka (trake `stems_model` kopirane u privremenu biblioteku): sviranje, Karaoke/Backing, Solo, petlja, brzina, kartice i tekst prate muziku. Screenshot.
- [ ] **Step 5: Commit** `app: Player s mikserom, karticama akorada i tekstom`.

---

### Task 14: Editor akorada — pogled Precizno

**Files:**
- Create: `app/src/screens/Editor.svelte`, `app/src/components/editor/Timeline.svelte`, `app/src/components/editor/ConfirmPanel.svelte`, `app/src/components/editor/ChordDialog.svelte`, `app/src/components/editor/SectionDialog.svelte`, `app/src/components/editor/DeleteDialog.svelte`, `app/src/lib/review/store.ts` (+ `store.test.ts`)
- Modify: `app/src/App.svelte`

**Interfaces:**
- Produces:
  - `store.ts`: `ReviewStore` drži `ReviewData`, `dirty: boolean`, `selected: number`; `apply(response)` zamjenjuje podatke iz odgovora servera; `post(route, extra)` uvijek šalje `{data, ...extra}`; 409 `priprema` → stanje `"priprema"` (ekran nudi dugme koje pokreće posao `priprema` i čeka ga); zatvaranje/odlazak s ekrana uz `dirty` pita „Imaš nespremljene izmjene“.
  - Precizno = sve iz kontrolne liste u specu (traka s dijelovima i akordima, kursor, klik premotava, samopomjeranje; povlačenje ivica i strelice sa Shift, privlačenje na dobu, mreža ×2/÷2; Kucaj od ovdje / Esc; Tekst počinje/završava ovdje; Sljedeći označeni; Potvrdi akord (Enter), Potvrdi sve, Izbriši akord (Backspace/Delete s dijalogom); dupli klik na akord → `ChordDialog` → `review/chord`; dupli klik na dio → `SectionDialog` (solo) → `review/sections/solo` → otvara Tekst s prijedlogom; povlačenje ivice dijela → `review/sections/boundary` → Tekst s prijedlogom; „bez vokala?“ iz `review/sections/vocal`; „Tekst prema snimku“ → `review/chart/transpose`; Uredi tekst i akorde → pogled Tekst; brzina 50/75/100; Spremi nacrt / Potvrdi pjesmu → `review/save`). Zvuk kroz isti `Transport` s originalnim audijem.
  - Desni panel `ConfirmPanel`: akordi s `flag && !confirmed` redom, Poslušaj (od 1 s prije) / Potvrdi / Sljedeći, i `warnings`.
  - Tipke stranice su isključene dok je otvoren dijalog ili pogled Tekst.
  - Izgled prema `project/Editor.dc.html` (zaglavlje, prekidač Tekst/Precizno, „Poslušaj od kursora“, desni panel); traka u bojama teme.
- Consumes: `timeline.ts`, `messages.ts` (Task 10), `api.review*` (Task 7/9), `Transport` (Task 12).

- [ ] **Step 1: Failing testovi** za `ReviewStore` (sa zamjenom `api`): `post` uvijek nosi `data`; 409 → `"priprema"`; `apply` čisti `dirty` samo nakon `save`; brisanje akorda kroz `deleteChord` postavlja `dirty`.
- [ ] **Step 2:** FAIL. **Step 3:** implementacija; ponašanje svake stavke prepisati iz `tools/pregled.html` (rukovaoci događaja, poruke i tooltipovi su tamo).
- [ ] **Step 4:** `npm test`, `npm run check` PASS; ručno na **kopiji** Bajage u privremenom folderu proći cijelu kontrolnu listu iz speca (svaka stavka jednom), screenshot trake.
- [ ] **Step 5: Commit** `app: editor akorada, pogled Precizno`.

---

### Task 15: Editor akorada — pogled Tekst

**Files:**
- Create: `app/src/components/editor/TextView.svelte`, `app/src/components/editor/FillDialog.svelte`
- Modify: `app/src/screens/Editor.svelte`, `app/src/lib/review/store.ts` (+ testovi)

**Interfaces:**
- Produces: pogled Tekst (JetBrains Mono, širina po najdužem redu): učitava `review/chart/text`; **Provjeri** → `review/chart/check` i `checkMessage` (greška s `line` označi i skroluje taj red); **Zalijepi cijeli tekst** → `FillDialog` → `review/chart/fill` → `fillMessage`, „Poništi raspored“; **Primijeni** → `review/chart` i sažetak (zadržano / izbrisano / dodano / promijenjeno), pa nazad na Precizno; **Odustani**. Prijedlozi iz solo/granice otvaraju Tekst s predloženim tekstom i porukom `sectionMessage`. `store.ts`: `openText(proposal?: {text, report})`.
- Consumes: Task 10, 14.

- [ ] **Step 1: Failing testovi** (store): `openText` bez prijedloga traži tekst sa servera; s prijedlogom ga ne traži; greška provjere vraća `line`.
- [ ] **Step 2:** FAIL. **Step 3:** implementacija prema dijalozima u `tools/pregled.html`. **Step 4:** PASS; ručno na kopiji Bajage: izbriši i dodaj akord u tekstu, Primijeni → vremena ostala, novi akord s „?“; Zalijepi tekst; prijedlog sola.
- [ ] **Step 5: Commit** `app: editor akorada, pogled Tekst`.

---

### Task 16: Provjera pokrivenosti i brisanje starog pregleda

**Files:**
- Delete: `tools/pregled.py`, `tools/pregled.html`, `tools/pregled.js`, `tests/test_pregled.py`, `tests/test_pregled_js.py`, `tests/js/pregled.test.js`
- Modify: `CLAUDE.md` (Trenutno stanje: `python -m desktop` umjesto `python -m tools.pregled`; Sljedeći korak 4 označen kao urađen u prvoj verziji), `README.md`, `training/batch2/README.md` ako spominje `tools.pregled`

- [ ] **Step 1:** U ugrađenom pregledniku, na kopiji jedne batch2 pjesme i kopiji Bajage, proći kontrolnu listu iz speca još jednom i zapisati rezultat (stavka → radi) u poruci commita. Ako ijedna stavka ne radi, ovaj task staje i to se javlja Elvisu.
- [ ] **Step 2:** `rg "tools.pregled|pregled.js|pregled.html"` → nema pogodaka van istorije (`docs/` planovi i specovi smiju ostati).
- [ ] **Step 3:** Brisanje fajlova i izmjena dokumentacije.
- [ ] **Step 4:** `.venv\Scripts\python -m pytest -q` i `cd app && npm test && npm run check && npm run build` → sve PASS.
- [ ] **Step 5: Commit** `pregled: stari server po pjesmi zamijenjen programom za računar`. Prije ovog koraka pitati Elvisa da li je završio pregled na starim serverima koji još rade (Bajaga, Đurđevdan, Hanka) — njihove nespremljene izmjene bi se izgubile gašenjem.
