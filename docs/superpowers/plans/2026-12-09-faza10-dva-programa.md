# Faza 10: dva programa kao .exe, plan implementacije

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Cilj:** admin i korisnički GuitarLab kao dva instalirana programa s vlastitim prozorom. Rade istovremeno, verzije se prate, admin povlači najnoviji kod, a korisnički se objavljuje na GitHub Releases.

**Arhitektura:**
- `desktop/__main__.py` ostaje ulaz. Uvicorn ide u nit, a pywebview prozor drži glavnu nit.
- Način rada (admin/korisnik) se zna prije izbora porta.
- Admin instalacija je samo pokretač s `admin.json` koji pokazuje na repo. Korisnička instalacija ostaje pun paket iz `tools/paket.py`.

**Tehnologije:** Python 3.11, FastAPI/uvicorn, pywebview (WebView2), Inno Setup 6, Svelte 5 + TypeScript, `gh` CLI, git.

**Spec:** `docs/superpowers/specs/2026-12-09-faza10-dva-programa-design.md`

## Globalna ograničenja
- Portovi: korisnik **47800**, admin **47801**. `--port` uvijek ima prednost.
- Prva nova verzija je **0.2.0**. Format verzije je `X.Y.Z`, samo brojevi.
- AppId korisnika ostaje `{8C4C8B9E-6E3A-4C55-9C7E-4F7A1B2C3D4E}`. Admin dobija nov, stalan AppId, upisan u kod.
- Instalacija bez administratorskih prava (`PrivilegesRequired=lowest`), u `{localappdata}\Programs\GuitarLab` ili `…\GuitarLab Admin`.
- Repo s izdanjima je `Elvis112358/GuitarLab` (javan). Izdanja su `kanal` (prerelease, stalni URL-ovi `program.json` i `manifest.json`), `modeli-<verzija>` (prerelease) i `v<verzija>` (latest).
- Ništa se ne objavljuje i ne pusha bez Elvisovog izričitog odobrenja.
- Testovi: `.venv\Scripts\python -m pytest` i u `app/` `npx vitest run`. Sve što je prolazilo mora i dalje prolaziti.
- Poruke korisniku su na bosanskom/hrvatskom/srpskom, kao ostatak programa.

## Fokus pregleda
1. **Pokretanje preko `pythonw`** (nema konzole, `sys.stdout`/`sys.stderr` su `None`). Program ne smije pasti na `sys.stdout.reconfigure` ni na uvicorn logovanju. Izlaz ide u `<podaci>/logs/guitarlab.log`, a greška pri pokretanju se pokaže u poruci na ekranu. *Zadatak 3.*
2. **Drugo pokretanje dok program radi.** Postojeći prozor dolazi naprijed, a drugi proces se ugasi bez greške. *Zadatak 4.*
3. **Povlačenje koda kad repo nije čist, nije na `main`, nema mreže ili nema gita.** Repo se ne dira, a ekran kaže zašto. *Zadatak 6.*
4. **Restart poslije povlačenja.** Novi proces čeka da stari oslobodi port, umjesto da zaključi da „GuitarLab već radi“ i ugasi se. *Zadatak 4.*
5. **Loš `admin.json`** (pokvaren JSON, nepoznat ključ, repo ne postoji). Jasna poruka, a ne tihi izlaz. *Zadatak 2.*

---

### Zadatak 1: verzije i „šta je novo“

**Fajlovi:**
- Novi: `tools/verzija.py`, `desktop/izmjene.json`, `tests/test_verzija.py`
- Mijenja se: `desktop/__init__.py`, `desktop/sistem.py` (`info`), `app/src/lib/types.ts` (`Info`)

**Interfejsi:**
- Daje:
  - `tools.verzija.bump(version: str, kind: Literal["patch","minor","major"]) -> str`
  - `tools.verzija.release(repo: Path, kind: str, novo: list[str], today: date) -> str`: upisuje `__version__` u `desktop/__init__.py`, stavlja stavku na početak `desktop/izmjene.json` i vraća novu verziju.
  - `desktop.izmjene() -> list[dict]` (čita `desktop/izmjene.json`; ako fajl fali ili je pokvaren, vraća `[]`).
  - `/api/info` dobija ključ `"izmjene": list[{"verzija","datum","novo":[str]}]`.

- [ ] **Korak 1: testovi koji padaju**, u `tests/test_verzija.py`:
  - `bump("0.1.0","minor") == "0.2.0"`, `bump("0.2.3","patch") == "0.2.4"`, `bump("0.2.3","major") == "1.0.0"`; `bump("0.2","patch")` diže `ValueError`.
  - `release(tmp_repo, "minor", ["Vlastiti prozor"], date(2026,12,9)) == "0.2.0"`, `__init__.py` sadrži `__version__ = "0.2.0"`, a prva stavka u `izmjene.json` je `{"verzija":"0.2.0","datum":"2026-12-09","novo":["Vlastiti prozor"]}`.
  - `release` s praznim `novo` diže `ValueError` (verzija bez opisa se ne pravi).
  - `test_izmjene_prati_verziju`: prva stavka pravog `desktop/izmjene.json` ima `verzija == desktop.__version__`.
- [ ] **Korak 2:** `.venv\Scripts\python -m pytest tests/test_verzija.py -v`. Očekivano: FAIL (nema modula).
- [ ] **Korak 3:** implementirati `tools/verzija.py`.
  - CLI: `python -m tools.verzija minor --novo "…" [--novo "…"]`.
  - Verzija se mijenja regexom na liniji `__version__ = "…"`.
  - Nema regexa za izmjene.json: fajl se čita i piše kao JSON (`ensure_ascii=False`, `indent=1`).
- [ ] **Korak 4:** `desktop/izmjene.json` za postojeće stanje: `[{"verzija":"0.1.0","datum":"2026-12-06","novo":["Prva korisnička verzija"]}]`. `desktop.izmjene()` u `desktop/__init__.py`, a `info()` u `sistem.py` dodaje `"izmjene": izmjene()` u oba načina. Polje dodati u TS `Info`.
- [ ] **Korak 5:** `pytest tests/test_verzija.py tests/desktop -q`. Očekivano: PASS.
- [ ] **Korak 6:** commit „verzije: tools.verzija i izmjene.json, /api/info vraća izmjene“.

### Zadatak 2: admin.json i port po načinu rada

**Fajlovi:**
- Mijenja se: `desktop/runtime.py`, `desktop/__main__.py`, `tests/desktop/test_runtime.py`

**Interfejsi:**
- Daje:
  - `Runtime` dobija polje `port: int` (zadano 47800 za korisnika i 47801 za admina) i `repo: Path | None` (admin: korijen repoa).
  - `detect(root, force_user=False, env=os.environ, admin_json: Path | None = None) -> Runtime`.
  - `ADMIN_PORT = 47801`, `USER_PORT = 47800` u `desktop/runtime.py`.
- `admin.json` ključevi: `repo` (obavezan), `server_url`, `web_url`, `port`. Nepoznat ključ, loš JSON ili nepostojeći `repo` diže `ValueError` s nazivom fajla u poruci. Env `GUITARLAB_SERVER`/`GUITARLAB_WEB` i dalje imaju prednost.

- [ ] **Korak 1: testovi koji padaju**, u `test_runtime.py`:
  - admin bez json-a ima `port == 47801` i `repo == root`,
  - korisnik ima `port == 47800`,
  - `admin.json` s `{"repo": str(tmp), "server_url": "https://s", "port": 47900}` daje `server_url == "https://s"` i `port == 47900`,
  - `{"repo": "C:/nema"}` → `ValueError` koji sadrži `admin.json`,
  - `{"repo": …, "x": 1}` → `ValueError`,
  - `"{"` → `ValueError`.
- [ ] **Korak 2:** `pytest tests/desktop/test_runtime.py -v`. Očekivano: FAIL.
- [ ] **Korak 3:** implementacija.
  - U `__main__.py`: `--admin-json PATH`, a `--port` je bez zadane vrijednosti (`None`).
  - `detect` se poziva **prije** `port_owner`, a `port = a.port or rt.port`.
  - `url` i `create_app(..., port)` koriste taj port.
- [ ] **Korak 4:** `pytest tests/desktop -q`. Očekivano: PASS.
- [ ] **Korak 5:** commit „program: admin.json i zadani port po načinu rada (admin 47801, korisnik 47800)“.

### Zadatak 3: rad bez konzole (log i poruka o grešci)

**Fajlovi:**
- Novi: `desktop/logovi.py`, `tests/desktop/test_logovi.py`
- Mijenja se: `desktop/__main__.py`

**Interfejsi:**
- Daje:
  - `desktop.logovi.setup_headless(data: Path) -> Path | None`: kad su `sys.stdout` ili `sys.stderr` `None`, preusmjeri ih u `data/logs/guitarlab.log` (UTF-8, dopisuje, fajl se zarotira na `guitarlab.1.log` iznad 5 MB) i vrati putanju. Inače vrati `None`.
  - `desktop.logovi.fatal(msg: str) -> None`: upiše poruku u stderr. Bez konzole uz to pokaže Windows poruku (`ctypes.windll.user32.MessageBoxW`, naslov „GuitarLab“). Na drugim sistemima samo upiše.
- `main()`:
  - `setup_headless` ide prije `reconfigure`, a `reconfigure` samo kad stream ima taj atribut,
  - sve grane `return 1` idu kroz `fatal`,
  - prije `detect` ne postoji folder podataka, pa se za taj korak koristi `data_dir()` iz `runtime`.

- [ ] **Korak 1: testovi koji padaju:**
  - uz `monkeypatch.setattr(sys, "stdout", None)` i isto za stderr, `setup_headless(tmp)` vraća `tmp/"logs"/"guitarlab.log"`, a `print("ćao")` završi u fajlu,
  - kad streamovi postoje, vraća `None`,
  - fajl od 6 MB se premjesti u `guitarlab.1.log`,
  - `fatal` uz lažni `MessageBoxW` (monkeypatch) zove ga jednom s porukom kad je stdout `None`.
- [ ] **Korak 2:** pokrenuti testove. Očekivano: FAIL.
- [ ] **Korak 3:** implementacija i povezivanje u `main()`. Uvicorn `log_config` mora pisati u preusmjereni `sys.stderr`: proslijediti `log_config=None` i postaviti `logging.basicConfig(stream=sys.stderr)`.
- [ ] **Korak 4:** ručno: `.venv\Scripts\pythonw.exe -m desktop --preglednik` otvara preglednik. Gašenje preko Task Managera. Log ima liniju „GuitarLab: http://127.0.0.1:47801/“.
- [ ] **Korak 5:** commit „program: rad bez konzole (log u folderu podataka, poruka o grešci)“.

### Zadatak 4: vlastiti prozor, jedna instanca, čekanje porta

**Fajlovi:**
- Novi: `desktop/prozor.py`, `tests/desktop/test_prozor.py`
- Mijenja se: `desktop/__main__.py`, `desktop/server.py` (ruta), `requirements-desktop.txt`, `requirements-korisnik.txt`, `tests/desktop/test_main.py`

**Interfejsi:**
- Daje:
  - `desktop.prozor.run_window(url: str, title: str, on_ready: Callable[[object], None] | None = None) -> bool`: otvori pywebview prozor (blokira do zatvaranja). Vraća `False` ako se `webview` ne može uvesti ili pokrenuti, a `True` kad je prozor zatvoren.
  - `desktop.prozor.bring_front(window) -> None`.
  - `desktop.__main__.wait_port_free(port: int, timeout: float) -> bool`.
  - Ruta `POST /api/prozor/naprijed` vraća `{"ok": bool}` i zove `app.state.show_window()` ako je postavljen. Ista zaštita kao ostale POST rute (`GuardMiddleware`).
  - CLI: `--preglednik` (staro ponašanje) i `--cekaj-port` (čeka do 20 s da port bude slobodan prije `port_owner`).
- Tok u `main()`:
  1. `server.run` ide u nit.
  2. Kad je server pokrenut, `run_window(url, "GuitarLab" | "GuitarLab Admin")` u glavnoj niti.
  3. Po zatvaranju: `server.should_exit = True` i `join`.
  4. Ako `run_window` vrati `False`: `webbrowser.open` i `join` niti servera (kao sada).
  5. Kad je `port_owner == "nas"`: `POST /api/prozor/naprijed`. Ako vrati `ok: false` (stari proces je u načinu preglednika), otvara se preglednik.
- pywebview: dodati `pywebview` u `requirements-desktop.txt`, a u `requirements-korisnik.txt` tačne verzije koje `uv pip install pywebview` instalira u `.venv` (pywebview, pythonnet, clr-loader, proxy-tools, bottle…, kako ih uv riješi).

- [ ] **Korak 1: testovi koji padaju:**
  - `run_window` vraća `False` kad je `sys.modules["webview"] = None` (monkeypatch),
  - `wait_port_free` vraća `True` za slobodan port i `False` za zauzet port uz `timeout=0.3`,
  - u `test_main.py` `POST /api/prozor/naprijed` (TestClient) vraća `{"ok": False}` bez prozora, a uz `app.state.show_window = lambda: None` vraća `{"ok": True}`.
- [ ] **Korak 2:** pokrenuti testove. Očekivano: FAIL.
- [ ] **Korak 3:** instalirati `uv pip install --python .venv\Scripts\python.exe pywebview`, implementirati i dopisati requirements.
- [ ] **Korak 4:** `pytest tests/desktop -q` → PASS. Ručno `.venv\Scripts\pythonw.exe -m desktop`:
  - otvara se prozor „GuitarLab Admin“ bez konzole,
  - drugo pokretanje dovodi isti prozor naprijed,
  - zatvaranje prozora gasi proces (port 47801 je slobodan).
- [ ] **Korak 5:** commit „program: vlastiti prozor (pywebview), jedna instanca, --preglednik i --cekaj-port“.

### Zadatak 5: gradnja frontenda iz programa (admin)

**Fajlovi:**
- Novi: `desktop/frontend.py`, `tests/desktop/test_frontend.py`
- Mijenja se: `desktop/__main__.py`

**Interfejsi:**
- Daje:
  - `desktop.frontend.needs_build(app_dir: Path) -> bool`, ista logika kao `GuitarLab.cmd`: `dist/index.html` ne postoji ili je bilo koji fajl u `src/`, `index.html` ili `package.json` noviji od njega.
  - `desktop.frontend.build(app_dir: Path) -> None`: `npm install` ako nema `node_modules`, pa `npm run build`, preko `npm.cmd` na Windowsu, uz `CREATE_NO_WINDOW`. Kad ne uspije, diže `RuntimeError` sa zadnjih 20 linija izlaza.
- U `main()` samo za admin i kad postoji `app/package.json`: ako `needs_build`, onda `build` **prije** pokretanja servera. Greška ide kroz `fatal`, ali program se ipak pokreće ako stari `dist` postoji.

- [ ] **Korak 1: testovi koji padaju:** `needs_build` je `True` bez dist-a, `False` kad je dist noviji od svih izvora i `True` kad se `src/x.ts` promijeni poslije dist-a (`os.utime`).
- [ ] **Korak 2:** pokrenuti testove. Očekivano: FAIL.
- [ ] **Korak 3:** implementacija.
- [ ] **Korak 4:** `pytest tests/desktop/test_frontend.py -v` → PASS.
- [ ] **Korak 5:** commit „program: admin sam gradi frontend kad je kod noviji“.

### Zadatak 6: admin povlači najnoviji kod s GitHuba

**Fajlovi:**
- Novi: `desktop/kod.py`, `tests/desktop/test_kod.py`
- Mijenja se: `desktop/server.py` (admin rute), `desktop/__main__.py` (restart)

**Interfejsi:**
- Daje:
  - `desktop.kod.stanje(repo: Path, fetch: bool = True) -> dict` sa ključevima:
    - `grana: str | None`, `commit: str | None` (kratki hash), `iza: int`, `ispred: int`, `cisto: bool`,
    - `moze_povuci: bool` (tačno kad je `grana == "main"`, `cisto`, `iza > 0`, `ispred == 0`),
    - `poruka: str | None`: razlog na našem jeziku, npr. „repo ima lokalne izmjene“, „nisi na grani main“, „nema gita“, „GitHub nije dostupan, poređeno sa zadnjim poznatim stanjem“.
  - `desktop.kod.povuci(repo: Path) -> dict`: ponovo provjeri `stanje`. Ako `moze_povuci` nije tačno, diže `KodError(409, poruka)`. Inače `git pull --ff-only` i vraća novo `stanje`.
  - Rute (samo admin, `rt.repo` postoji):
    - `GET /api/admin/kod`: `stanje`. Fetch radi najviše jednom u 10 minuta, keš na `app.state`.
    - `POST /api/admin/kod/povuci`: `povuci`, pa `app.state.restart()`.
  - `/api/info` u adminu dobija `"kod": stanje(repo, fetch=False)`, za commit u „O programu“.
  - `restart`: `launch_detached([sys.executable, "-m", "desktop", *sys.argv[1:], "--cekaj-port"])`, pa `app.state.shutdown()`.
- Svi git pozivi idu preko `subprocess.run([...], cwd=repo, capture_output=True, timeout=30, CREATE_NO_WINDOW)`. Fetch ima `timeout=15`.

- [ ] **Korak 1: testovi koji padaju**, s pravim git repoima u `tmp_path` (`git init --bare` origin i dva klona):
  - klon iza origina, čist, na `main` → `moze_povuci` je `True`, `iza == 1`; `povuci` → `iza == 0`, a fajl iz origina postoji,
  - klon s lokalno izmijenjenim fajlom → `moze_povuci` je `False`, poruka sadrži „lokalne izmjene“, `povuci` diže `KodError`, a fajl je nepromijenjen,
  - klon na grani `test` → poruka sadrži „main“,
  - `repo` koji nije git → `grana is None` i poruka bez izuzetka,
  - origin URL koji ne postoji → `fetch` ne uspije, ali `stanje` se vrati s porukom o GitHubu.
- [ ] **Korak 2:** pokrenuti testove. Očekivano: FAIL.
- [ ] **Korak 3:** implementacija i rute.
- [ ] **Korak 4:** `pytest tests/desktop -q` → PASS.
- [ ] **Korak 5:** commit „admin: provjera i povlačenje najnovijeg koda s GitHuba, restart programa“.

### Zadatak 7: „O programu“ i traka „novi kod“ u prikazu

**Fajlovi:**
- Novi: `app/src/components/OProgramu.svelte`, `app/src/components/KodTraka.svelte`, `app/src/lib/kod.ts`, `app/src/lib/kod.test.ts`
- Mijenja se: `app/src/components/Nav.svelte`, `app/src/lib/api.ts`, `app/src/lib/types.ts`, `app/src/App.svelte`

**Interfejsi:**
- Troši: `/api/info` (`verzija`, `izmjene`, `kod`), `GET /api/admin/kod`, `POST /api/admin/kod/povuci` (zadatak 6).
- Daje:
  - `kodPoruka(s: KodStanje): { tekst: string; dugme: boolean } | null`: `null` kad je kod ažuran. Kad `moze_povuci`: „Na GitHubu je N novih izmjena koda“ i dugme. Inače tekst iz `poruka`, bez dugmeta.
  - `KodStanje` je TS tip iz zadatka 6.
- Prikaz:
  - u `Nav.svelte` dugme „v{verzija}“ otvara dijalog „O programu“: verzija, način rada, commit (admin), lista `izmjene` (najnovija prva),
  - `KodTraka` iznad sadržaja samo u adminu. Dugme „Povuci najnoviji kod“ prikaže „Povlačim… program će se ponovo pokrenuti“ i nakon odgovora čeka da `/api/ping` ponovo odgovori, pa uradi `location.reload()`.
  - Ikone su Material Symbols Rounded, kao u ostatku programa.

- [ ] **Korak 1: testovi koji padaju**, u `kod.test.ts`:
  - `kodPoruka({moze_povuci:true, iza:3, poruka:null, …})` → `{tekst:"Na GitHubu su 3 nove izmjene koda", dugme:true}` (pazi na množinu: 1 nova izmjena, 2–4 nove izmjene, 5+ novih izmjena),
  - `iza:0` → `null`,
  - `moze_povuci:false` s porukom → `{tekst:poruka, dugme:false}`.
- [ ] **Korak 2:** `npx vitest run src/lib/kod.test.ts`. Očekivano: FAIL.
- [ ] **Korak 3:** implementacija.
- [ ] **Korak 4:** `npx vitest run` i `npm run build` → PASS. Ručno u adminu: dijalog prikazuje 0.1.0 i izmjene.
- [ ] **Korak 5:** commit „prikaz: O programu (verzija, izmjene, commit) i traka za novi kod u adminu“.

### Zadatak 8: ikone i dvije instalacije

**Fajlovi:**
- Novi: `tools/ikone.py`, `desktop/ikone/guitarlab.ico`, `desktop/ikone/guitarlab-admin.ico`
- Mijenja se: `tools/paket.py`, `tests/test_paket.py`

**Interfejsi:**
- Daje:
  - `tools.ikone.make(out: Path, accent: str) -> None`: Pillow crta zaobljen kvadrat #121819, krem slovo „G“ (#F2EADB) i tačku u boji `accent`, u veličinama 16/32/48/256. Korisnik dobija #FF8A3D, a admin #4FC3D9.
  - `iss_text(version, src, outdir)`:
    - prečice i `[Run]` pokreću `{app}\python\pythonw.exe` s `Parameters: "-m desktop"` i `WorkingDir: {app}`,
    - `IconFilename: {app}\desktop\ikone\guitarlab.ico`, `SetupIconFile` je ista ikona,
    - dodaje `VersionInfoVersion={#Version}`.
    - `GuitarLab.cmd` ostaje u paketu za ručno pokretanje.
  - `ADMIN_APP_ID` je nov GUID, upisan kao konstanta.
  - `iss_admin_text(version, repo, admin_json, outdir) -> str`:
    - AppName „GuitarLab Admin“, `DefaultDirName={localappdata}\Programs\GuitarLab Admin`,
    - instalira samo `admin.json` i ikonu,
    - prečica: `Filename: <repo>\.venv\Scripts\pythonw.exe`, `Parameters: -m desktop --admin-json "{app}\admin.json"`, `WorkingDir: <repo>`.
  - `admin_json(repo, server_url, web_url) -> dict` sa ključevima `repo`, `server_url`, `web_url` i `port: 47801`, provjeren preko `detect(..., admin_json=...)` iz zadatka 2.
  - CLI:
    - `python -m tools.paket --admin [--repo C:\Code\GuitarLab] [--server-url …] [--web-url …]` pravi `build/GuitarLab-Admin-<verzija>-setup.exe`,
    - za korisničku verziju `--manifest-url` i `--program-url` ostaju obavezni,
    - zadani URL-ovi korisničke verzije su `https://github.com/Elvis112358/GuitarLab/releases/download/kanal/manifest.json` i `…/kanal/program.json`.

- [ ] **Korak 1: testovi koji padaju**, u `test_paket.py`:
  - `iss_text` sadrži `pythonw.exe`, `VersionInfoVersion` i `guitarlab.ico`, a ne sadrži `GuitarLab.cmd"; WorkingDir` u `[Icons]`,
  - `iss_admin_text` sadrži `ADMIN_APP_ID`, `GuitarLab Admin`, `.venv\Scripts\pythonw.exe` i `--admin-json`, a ne sadrži korisnički AppId,
  - `admin_json(...)` upisan u fajl daje `detect(...).port == 47801`,
  - `tools.ikone.make` pravi `.ico` koji Pillow otvara, s veličinom 256.
- [ ] **Korak 2:** `pytest tests/test_paket.py -v`. Očekivano: FAIL.
- [ ] **Korak 3:** implementacija. Ikone se generišu jednom (`python -m tools.ikone`) i commitaju.
- [ ] **Korak 4:**
  - `pytest -q` → PASS.
  - Build admina: `python -m tools.paket --admin --server-url https://guitarlab-production.up.railway.app --web-url https://guitarlab-6en.pages.dev`. Instalirati ga.
  - Build korisnika: `python -m tools.verzija minor --novo "Vlastiti prozor bez konzole" --novo "O programu: verzija i šta je novo" --novo "Može raditi uz admin program"`, pa `python -m tools.paket --server-url … --web-url … --izdanja-url https://github.com/Elvis112358/GuitarLab/releases/download/v0.2.0` (+ LGPL `--ffmpeg` ako je Elvis odlučio).
- [ ] **Korak 5:** commit „paket: korisnik preko pythonw s ikonom i VersionInfo, admin instalacija (pokretač za repo)“.

### Zadatak 9: objava korisničke verzije na GitHub Releases

**Fajlovi:**
- Novi: `tools/objavi_program.py`, `tests/test_objavi_program.py`
- Mijenja se: `docs/hosting.md` (odjeljak „Objava programa“)

**Interfejsi:**
- Troši: `tools.paket.program_json` (već postoji), folder iz `tools.objavi_modele` (opciono).
- Daje: `tools.objavi_program.commands(version: str, setup: Path, program_json_path: Path, repo: str, models_dir: Path | None, model: str | None) -> list[list[str]]`, sa `gh` komandama redom:
  1. `gh release view kanal` / `create kanal --prerelease --title kanal --notes …` (samo ako ne postoji, preko posebne funkcije `ensure_kanal`),
  2. ako je dat `models_dir`: `gh release create modeli-<model> <fajlovi bez manifest.json> --prerelease`, pa `gh release upload kanal <models_dir>/manifest.json --clobber`,
  3. `gh release create v<version> <setup> --title "GuitarLab <version>" --notes <izmjene te verzije> --latest`,
  4. `gh release upload kanal <program.json> --clobber`.
- CLI:
  - `python -m tools.objavi_program --setup build/GuitarLab-0.2.0-setup.exe --program-json build/program.json [--modeli out/objava-modela --model <v>] [--objavi]`,
  - bez `--objavi` samo ispiše komande,
  - s `--objavi` provjeri da su verzija u `program.json`, ime setup-a i `desktop.__version__` iste, a zatim pokreće komande.

- [ ] **Korak 1: testovi koji padaju:**
  - `commands("0.2.0", …)` bez modela daje tačno 2 komande (create v0.2.0 s `--latest` i upload `program.json` s `--clobber`) i nijednu za `modeli-`,
  - s modelima `manifest.json` ide u `kanal` i nije među fajlovima `modeli-<v>`,
  - neslaganje verzija (`program.json` 0.1.0 a setup 0.2.0) diže `ValueError` prije ijedne komande.
- [ ] **Korak 2:** pokrenuti testove. Očekivano: FAIL.
- [ ] **Korak 3:** implementacija i uputstvo u `docs/hosting.md`. Uputstvo pokriva:
  - redoslijed (modeli prije prve objave programa),
  - `VITE_PROGRAM_URL=https://github.com/Elvis112358/GuitarLab/releases/latest` na Cloudflare Pages (Elvis postavlja),
  - napomenu da su `kanal` i `modeli-*` prerelease, da „latest“ uvijek bude zadnji program.
- [ ] **Korak 4:** `pytest tests/test_objavi_program.py -v` → PASS. Suha proba bez `--objavi` ispisuje komande.
- [ ] **Korak 5:** commit „tools.objavi_program: objava korisničke verzije i modela na GitHub Releases (suha proba bez --objavi)“.

### Zadatak 10: završna provjera i dokumentacija

- [ ] `.venv\Scripts\python -m pytest -q` i `cd app; npx vitest run`: sve prolazi.
- [ ] Ručno na Windowsu:
  1. Instalirati korisničku 0.1.0 (`build/GuitarLab-0.1.0-setup.exe` postoji), pa novu 0.2.0. U „Postavke → Aplikacije“ je jedan GuitarLab 0.2.0, a „O programu“ pokazuje 0.2.0 i izmjene.
  2. Instalirati admin. Oba programa rade istovremeno (47800 i 47801), svaki u svom prozoru, bez konzole.
  3. Analiza jedne pjesme u korisničkoj verziji radi (posao iz `pythonw`, bez treptanja konzole).
  4. Web „Poveži program“ (`guitarlab-6en.pages.dev`) nalazi korisničku verziju.
  5. Admin: napraviti commit u drugom klonu i pushati na test granu. Ne na main bez Elvisa: povlačenje se proba na lokalnom bare originu iz testova. Ručno provjeriti traku s porukom kad repo ima lokalne izmjene.
- [ ] `README.md` i `CLAUDE.md`: kako se grade i instaliraju oba programa i kako se objavljuje. U `docs/projekt.json` stanje faze 10 (kad faza 11 napravi taj fajl).
- [ ] Prva javna objava (`tools.objavi_program --objavi`) **samo uz Elvisovo izričito odobrenje** i odluku o ffmpeg licenci.
