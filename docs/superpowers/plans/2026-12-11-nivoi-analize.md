# Nivoi analize i prikaz faza: plan implementacije

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Admin bira Brza / Srednja / Duboka analizu prekidačem uz drop zonu, a kartica pjesme pokazuje faze, pod-korak i procjenu preostalog vremena.

**Architecture:**
- Nivo se pretvara u korake na serveru (`desktop/jobs.commands_for`).
- Posao zna svoje faze, bilježi trajanje koraka i iz `desktop/trajanja.py` dobija procjene (izmjerena brzina × dužina pjesme).
- Frontend samo bira nivo, šalje ga i crta faze iz `Job.phases`.
- Rečenice nivoa i faza žive u frontendu.

**Tech Stack:** Python 3.11 + FastAPI (`desktop/`, `tools/`, `engine/`); Svelte 5 + TypeScript (`app/src`); pytest, vitest.

**Spec:** `docs/superpowers/specs/2026-12-11-nivoi-analize-design.md`. Mockupi su na platnu `AnalizaNivo` i `AnalizaFaze`.

## Global Constraints

- Samo admin. Korisnička verzija (`make_commands` za `rt.korisnik`, `isUser()` u frontendu) ponaša se kao danas: nema prekidača, nema posla `gitare`, nivo se ignoriše.
- Model v4 i rezultat analize se ne mijenjaju; engine samo javlja pod-korake.
- Nikad push ni spajanje u `main`. Commit po tasku, poruka na bosanskom, završava s `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Testovi ne diraju Elvisove prave `training/` i `work/` (koristi `tmp_path` i `tests/desktop/conftest.make_library`).
- Nivoi: `NIVOI = ("brza", "srednja", "duboka")`, zadano je `"srednja"`.
- Početne brzine (sekundi rada po sekundi pjesme):

  | Ključ | Brzina |
  |---|---|
  | `razdvajanje` | 1.5 |
  | `razdvajanje_becruily` | 6.5 |
  | `karaoke` | 7.0 |
  | `klavir_sw` | 8.0 |
  | `stereo` | 0.05 |
  | `gitara` | 1.2 |
  | `akordi` | 0.5 |
  | `rijeci` | 0.4 |
  | `priprema` | 0.1 |
  | `trake` | 0.3 |

- Nova brzina = (stara + izmjerena) / 2.
- Napredak faze koja radi = proteklo / procjena, najviše 0,95. Bez procjene traka pulsira.
- Komande:
  - Python: `C:/Code/GuitarLab/.venv/Scripts/python -m pytest -q -p no:cacheprovider`.
  - Frontend (u `app/`): `npx vitest run`, `npm run check` (0 grešaka, 0 upozorenja), `npm run build`.
- U worktreeju nema `.venv-*` ni `app/node_modules`: za Task 8 napraviti junction `app/node_modules` na `C:\Code\GuitarLab\app\node_modules` i ukloniti ga poslije.

## Review Focus

1. **Ponovna Duboka analiza već analizirane pjesme:**
   - trake su razdvojene bez becruilyja, a gitara je glavna → razdvajanje ide ponovo;
   - glavni vokal i SW klavir koji već postoje se ne računaju ponovo.

   Testovi: Task 4, `test_duboka_ponovo_razdvaja_bez_becruilyja` i `test_duboka_preskace_gotove_dodatke`.
2. **Dužina pjesme nepoznata** (oštećen ili nečitljiv audio) → procjene su `None`, posao radi normalno, a frontend pokaže pulsiranje bez „još oko“. Testovi: Task 3, `test_procjena_bez_duzine`; Task 6, `fazeView bez procjene`.
3. **Pokvaren ili prazan `trajanja.json`** → početne brzine, bez rušenja posla. Test: Task 3, `test_pokvaren_fajl_daje_pocetne`.
4. **Neispravan nivo:**
   - nepoznat nivo pri uploadu ili pokretanju posla → 400 i nikakav folder pjesme ne ostaje;
   - nivo uz posao koji nije `analiza` se ignoriše.

   Testovi: Task 5, `test_upload_los_nivo` i `test_jobs_nivo_samo_za_analizu`.
5. **Otkazan ili pao korak** ne upisuje brzinu (pola koraka bi pokvarilo procjenu). Opcioni korak koji padne (`stereo`, `gitara`) takođe ne upisuje. Test: Task 4, `test_brzina_samo_za_uspjesan_korak`.

---

### Task 1: `razdvoji --bez-becruily`

**Files:**
- Modify: `tools/razdvoji.py` (`separate_song`, `main`)
- Test: `tests/test_razdvoji.py`

**Interfaces:**
- Produces: `separate_song(song, training, work, progress=None, becruily: bool = True)`; CLI `--bez-becruily`. Kad je `becruily=False`, a gitara je glavna i model postoji, becruily se preskače i `info["becruily"] = "preskočeno"`.

- [ ] **Step 1: Napiši pad-test** `test_bez_becruilyja_preskace_model_i_biljezi(tmp_path, fake_sep)`:
  - postavi `fake_sep["loud"] = True`;
  - pozovi `separate_song("P", training, work, progress=rec.append-lambda, becruily=False)`;
  - assert koraci napretka su samo `demucs6s` i `spremanje`;
  - assert `info["guitar_model"] == "htdemucs_6s"` i `info["becruily"] == "preskočeno"`.

  Drugi test, `test_cli_bez_becruilyja`: `main(["P", "--training", …, "--work", …, "--bez-becruily"])` vraća 0, a `info.json` ima `"becruily": "preskočeno"`.
- [ ] **Step 2: Pokreni** `…pytest tests/test_razdvoji.py -q -p no:cacheprovider -k becruily`. Expected: FAIL (`unexpected keyword argument 'becruily'`).
- [ ] **Step 3: Implementiraj.** Uslov za becruily postaje `share >= GUITAR_MAIN and becruily and has_guitar_model()`. Grana `else` bilježi `"preskočeno"` kad je gitara glavna i `becruily` je False, a `"nema modela"` kad model nema (kao danas). Dodaj argparse `--bez-becruily` (store_true) i proslijedi `becruily=not a.bez_becruily`.
- [ ] **Step 4: Pokreni** cijeli `tests/test_razdvoji.py`. Expected: PASS.
- [ ] **Step 5: Commit** `razdvajanje: zastavica --bez-becruily`.

### Task 2: Engine javlja pod-korake

**Files:**
- Modify: `engine/pipeline.py` (`analyze_stems`), `engine/__main__.py`
- Test: `tests/test_pipeline_cli.py`

**Interfaces:**
- Produces:
  - `analyze_stems(stem_dir, cfg, guitar_notes=None, progress=None)`. `progress(korak: str, gotovo: float)` se zove s `0.0` prije svakog dijela, redom: `udarci`, `akordi`, `melodija`, `bas`, `gitare`, `tonalitet`.
  - CLI `analyze-stems … --progress` ispisuje JSON red `{"korak": k, "gotovo": g}` po pozivu.
  - Zadnji red stdout-a ostaje putanja do `analysis.json`.

- [ ] **Step 1: Pad-testovi:**
  - `test_analyze_stems_javlja_pod_korake(synth_stems)`: rec iz progress-a == šest parova `(k, 0.0)` gornjim redom. Rezultat je jednak rezultatu bez `progress` (uporedi `json.dumps` oba, `sort_keys=True`).
  - `test_cli_progress_pod_koraci(synth_stems)`: pokreni CLI s `--progress` preko postojećeg `_run` pomagača. Iz stdout-a parsiraj redove koji počinju s `{`; ključevi `korak` su šest gornjih, a posljednji red završava s `analysis.json`.
- [ ] **Step 2: Pokreni** `…pytest tests/test_pipeline_cli.py -q -p no:cacheprovider -k "pod_kor"`. Expected: FAIL.
- [ ] **Step 3: Implementiraj.**
  - U `analyze_stems`: `report = progress or (lambda k, g: None)`, poziv prije `track_beats`, prije `compute_chroma`, prije `pitch_track` vokala, prije basa, prije `read_guitar_notes`, te prije `estimate_key` (izračunaj ključ u varijablu prije `out`).
  - U `__main__`: argument `--progress` na `analyze-stems`, `print(json.dumps(...), flush=True)`.
- [ ] **Step 4: Pokreni** `tests/test_pipeline_cli.py` cijeli (golden test mora ostati zelen). Expected: PASS.
- [ ] **Step 5: Commit** `engine: analiza javlja pod-korake (--progress)`.

### Task 3: `desktop/trajanja.py` (brzine i procjene)

**Files:**
- Create: `desktop/trajanja.py`
- Test: `tests/desktop/test_trajanja.py`

**Interfaces:**
- Produces:
  - `POCETNE: dict[str, float]` (vrijednosti iz Global Constraints).
  - `class Brzine` sa `__init__(self, path: Path)`.
  - `Brzine.get(key: str) -> float`: nepoznat ključ → 1.0.
  - `Brzine.zabiljezi(key: str, rad_s: float, pjesma_s: float) -> None`: piše fajl odmah; ignoriše `pjesma_s <= 0` i `rad_s < 0`.
  - `Brzine.procjena(keys: list[str], pjesma_s: float | None) -> float | None`.
  - `duzina_pjesme(ref: SongRef) -> float | None`:
    - prvo `duration` iz `work_dir/analysis.json`;
    - inače `soundfile.info(audio_file(ref.dir)).duration`;
    - svaka greška → None.

- [ ] **Step 1: Pad-testovi** u `tests/desktop/test_trajanja.py`:
  - `test_pocetne_bez_fajla`: `Brzine(tmp/"t.json").get("akordi") == 0.5`.
  - `test_zabiljezi_prosjek_i_trajno`: `zabiljezi("akordi", 240, 240)` → `get == 0.75`; nova instanca na istom fajlu → `0.75`.
  - `test_pokvaren_fajl_daje_pocetne`: fajl `"{nije json"` → `get("akordi") == 0.5`; `zabiljezi` ga prepiše ispravnim JSON-om.
  - `test_procjena_zbir`: `procjena(["razdvajanje", "akordi"], 100) == 200`.
  - `test_procjena_bez_duzine`: `procjena([...], None) is None`.
  - `test_duzina_iz_analize_pa_audija`:
    - pjesma iz `make_library` s `analysis.json` `{"duration": 12.5}` → 12.5;
    - bez analize, s `audio.wav` od 8000 uzoraka na 8000 Hz → 1.0;
    - pokvaren audio → None.
- [ ] **Step 2: Pokreni** `…pytest tests/desktop/test_trajanja.py -q -p no:cacheprovider`. Expected: FAIL (modul ne postoji).
- [ ] **Step 3: Implementiraj.** Fajl se čita jednom u `__init__`. Ne-broj vrijednosti se ignorišu. Pisanje je atomsko (privremeni fajl + `replace`).
- [ ] **Step 4: Pokreni.** Expected: PASS.
- [ ] **Step 5: Commit** `poslovi: izmjerene brzine koraka i procjena trajanja`.

### Task 4: Poslovi po nivou, faze i mjerenje koraka

**Files:**
- Modify: `desktop/jobs.py`
- Test: `tests/desktop/test_jobs.py`

**Interfaces:**
- Consumes: `Brzine`, `duzina_pjesme` (Task 3); `--bez-becruily` (Task 1); `--progress` na `analyze-stems` (Task 2).
- Produces:
  - `NIVOI`, `ZADANI_NIVO = "srednja"`; `KINDS` dobija `"gitare"` (traka `teski`).
  - `commands_for(kind, ref, root, nivo: str | None = None)`. `nivo` važi samo za `"analiza"`; `None` → `ZADANI_NIVO`; nepoznat → `ValueError("Nepoznat nivo analize: …")`.
  - `FAZA = {"razdvajanje": "razdvajanje", "karaoke": "vokali", "klavir_sw": "klavir", "stereo": "gitare", "gitara": "gitare", "akordi": "akordi", "rijeci": "tekst", "priprema": "tekst", "trake": "tekst"}`.
  - `phases_of(kind, steps: list[str]) -> list[dict]`:
    - za `analiza`: uzastopni koraci iste `FAZA` u jednu fazu;
    - za ostale vrste: jedna faza po koraku, `id` = ime koraka.
    - Svaka faza: `{"id", "koraci", "procjena_s", "trajanje_s", "stanje"}`.
  - `speed_key(step, work_dir) -> str`: `razdvajanje_becruily` kad poslije koraka `razdvajanje` `info.json` kaže `guitar_model == "becruily"`; inače ime koraka.
  - `JobQueue(root, commands=commands_for, popen=…, path_dirs=(), brzine: Brzine | None = None, duzina=duzina_pjesme)`.
  - `submit(kind, ref, nivo=None)`: zove `commands(kind, ref, root)` kad je `nivo is None`, inače `commands(kind, ref, root, nivo=nivo)`. Tako postojeće lambde u testovima rade.
  - `Job` dobija `nivo`, `phases`, `pocetak: float`, `korak_pocetak: float | None` i `pjesma_s: float | None`. `to_dict` ih vraća.
  - `make_commands` za korisnika prima `nivo=None` i ignoriše ga; `gitare` → `ValueError`.

Sastav po nivou (admin, kad trake nisu gotove):
- **brza:** `razdvajanje` (s `--bez-becruily`), `akordi`.
- **srednja:** `razdvajanje` (s `--bez-becruily`), `stereo`, `gitara`, `akordi`. `stereo` i `gitara` samo kad `basic_pitch_ready`, kao danas.
- **duboka:** `razdvajanje` (bez zastavice), `karaoke`, `klavir_sw`, `stereo`, `gitara`, `akordi`, te `rijeci` + `priprema` kad je `lyrics_only_chart(ref.dir / "akordi.txt")`.
  - `karaoke` i `klavir_sw` su iste komande kao u poslovima `vokali` / `klavir`.
  - `rijeci` je komanda iz `_priprema` (bez `--tekst`), a `priprema` je `desktop.priprema` komanda iz `_priprema`.
- **akordi** dobija `--progress` (samo admin).

Kad su trake gotove (`stems_ready`), razdvajanje se preskače, osim u Dubokoj kad su sva tri ispunjena:
- `info.json` ima `guitar_model != "becruily"`;
- `guitar_share >= razdvoji.GUITAR_MAIN`;
- `razdvoji.has_guitar_model()` je tačno.

U Dubokoj, kad se ne razdvaja ponovo:
- `karaoke` se preskače kad `info.get("vokali")` postoji;
- `klavir_sw` se preskače kad `info.get("klavir") == "sw"`.

Posao **`gitare`**: `stereo`, `gitara`, `akordi`.

- [ ] **Step 1: Pad-testovi:**
  - `test_nivoi_sastav(lib)`: parametrizovano po nivou; imena koraka za Queen bez traka, s `.venv-sep` i basic_pitch (pomagač `_venv`):
    - brza → `["razdvajanje", "akordi"]`;
    - srednja → `["razdvajanje", "stereo", "gitara", "akordi"]`;
    - duboka → `["razdvajanje", "karaoke", "klavir_sw", "stereo", "gitara", "akordi"]`.

    Brza i srednja: `"--bez-becruily" in` komanda razdvajanja; duboka: nije.
  - `test_nivo_none_je_srednja` i `test_los_nivo_greska` (`pytest.raises(ValueError)`).
  - `test_duboka_s_tekstom_dodaje_tekst(lib)`: akordi.txt samo s tekstom → zadnja dva koraka su `rijeci`, `priprema`.
  - `test_duboka_ponovo_razdvaja_bez_becruilyja(lib, monkeypatch)`: `stems_model` gotov, `info.json` `{"guitar_model": "htdemucs_6s", "guitar_share": 0.5}`, `monkeypatch.setattr(razdvoji, "has_guitar_model", lambda: True)` → prvi korak je `razdvajanje`. Srednja na istoj pjesmi nema `razdvajanje`.
  - `test_duboka_preskace_gotove_dodatke(lib)`: info s `"guitar_model": "becruily"`, `"vokali": "anvuew"`, `"klavir": "sw"` → nema `razdvajanje`, `karaoke` ni `klavir_sw`.
  - `test_commands_gitare(lib)` → `["stereo", "gitara", "akordi"]`; korisnička `make_commands` za `gitare` → `ValueError`.
  - `test_phases_of_grupise_analizu`: `phases_of("analiza", ["razdvajanje", "stereo", "gitara", "akordi"])` → id-evi `["razdvajanje", "gitare", "akordi"]`, `koraci` faze gitare `["stereo", "gitara"]`; `phases_of("priprema", ["rijeci", "priprema"])` → dvije faze.
  - `test_posao_biljezi_faze_i_brzinu(lib, tmp_path)`:
    - red s `Brzine(tmp/"t.json")`, `duzina=lambda ref: 100.0` i komandama `[("razdvajanje", script("import time; time.sleep(0.2)")), ("akordi", script("pass"))]` za `analiza`;
    - poslije `gotovo`: obje faze `stanje == "gotovo"`, `trajanje_s > 0`;
    - `procjena_s` razdvajanja == 150.0 (1,5 × 100);
    - `Brzine.get("razdvajanje") != 1.5` (izmjereno upisano).
  - `test_brzina_samo_za_uspjesan_korak`: korak `akordi` s izlaznim kodom 1 i opcioni `gitara` koji padne → brzine za `akordi` i `gitara` ostaju početne.
  - `test_submit_prosljeduje_nivo`: komande kao lambda koja vraća `[(nivo or "nema", script("pass"))]` uz `**kw`. `submit("analiza", ref, nivo="brza")` → `steps == ["brza"]`; `to_dict()["nivo"] == "brza"`.
- [ ] **Step 2: Pokreni** `…pytest tests/desktop/test_jobs.py -q -p no:cacheprovider`. Expected: FAIL na novim testovima; stari prolaze.
- [ ] **Step 3: Implementiraj** u `desktop/jobs.py`:
  - U `_run` zapamti `t0 = time.monotonic()` i `job.korak_pocetak = time.time()` po koraku.
  - Na uspjehu koraka:
    - `trajanje_s` faze += proteklo;
    - faza je `gotovo` kad joj je zadnji korak gotov;
    - `brzine.zabiljezi(speed_key(name, job.work_dir), proteklo, job.pjesma_s)`, kad `brzine` i `pjesma_s` postoje.
  - Faza koraka koji radi je `radi`, a kod greške `greska`.
  - `procjena_s` faze računa `submit` iz `brzine.procjena`. Za fazu razdvajanja u Dubokoj ključ je `razdvajanje_becruily`, a inače ključ je ime koraka.
- [ ] **Step 4: Pokreni** `tests/desktop -q -p no:cacheprovider`. Expected: PASS (svi, i stari testovi poslova).
- [ ] **Step 5: Commit** `poslovi: nivoi analize, faze i izmjereno trajanje koraka`.

### Task 5: Rute, dodaci i dugme „Note gitara“

**Files:**
- Modify: `desktop/server.py`, `desktop/player.py`
- Test: `tests/desktop/test_jobs.py`, `tests/desktop/test_upload.py`, `tests/desktop/test_songs.py`

**Interfaces:**
- Consumes: `NIVOI`, `ZADANI_NIVO`, `submit(…, nivo)`, `phases_of`, `Brzine`, `duzina_pjesme`.
- Produces:
  - `POST /api/songs/upload?name=…&nivo=…`: nivo je opcionalan, zadano `srednja`; nepoznat → 400 prije pisanja fajla.
  - `POST /api/songs/{id}/jobs` `{"vrsta", "nivo"?}`: nivo se šalje dalje samo za `analiza`.
  - `GET /api/analiza/nivoi?song=<id>` → `{"trajanje_s": float | None, "nivoi": [{"id", "procjena_s"}]}`:
    - bez `song`, `trajanje_s = 240`;
    - samo admin, korisnik → 404;
    - procjena je zbir brzina koraka iz `commands_for` za taj nivo, kao u Tasku 4.
  - `create_app` pravi `JobQueue(..., brzine=Brzine(rt.data / "trajanja.json"))`.
  - `player.dodaci(st, models, work_dir) -> dict`: `vokali`, `klavir`, `gitare`. `gitare` = trake gotove, nema `work_dir/"note_gitare.json"` i `models is not None`.
  - `/api/songs` za admina dodaje `"dodaci"` u svaku pjesmu, istom funkcijom (`models` kao za player).

- [ ] **Step 1: Pad-testovi:**
  - `test_upload_s_nivoom(lib)`: red koji bilježi nivo (lambda s `**kw`); upload s `nivo=brza` → posao ima `nivo == "brza"`.
  - `test_upload_los_nivo`: `nivo=xyz` → 400, a `training/` nema novog foldera.
  - `test_jobs_nivo_samo_za_analizu`: `{"vrsta": "razdvajanje", "nivo": "brza"}` → posao `nivo is None`.
  - `test_nivoi_ruta(lib)`:
    - `/api/analiza/nivoi` → `trajanje_s == 240`, tri id-a redom, `procjena_s` raste od brze ka dubokoj;
    - s `song` čija `analysis.json` ima `duration: 120` → `trajanje_s == 120`.
  - `test_nivoi_ruta_korisnik_404` (runtime korisnika, kao u `test_korisnik.py`).
  - `test_dodaci_gitare(lib)`: trake gotove, nema `note_gitare.json` → `dodaci["gitare"] is True`; s fajlom → False; u `/api/songs` za admina ključ `dodaci` postoji.
- [ ] **Step 2: Pokreni** te testove. Expected: FAIL.
- [ ] **Step 3: Implementiraj.** `_dodaci` iz `player.py` postaje javna `dodaci(st, models, work_dir)` i dobija ključ `gitare`; `player_data` je koristi.
- [ ] **Step 4: Pokreni** `tests/desktop -q -p no:cacheprovider`. Expected: PASS.
- [ ] **Step 5: Commit** `server: nivo analize u uploadu i poslu, procjene nivoa, dodatak note gitara`.

### Task 6: Frontend logika: tipovi, API, nivoi i prikaz faza

**Files:**
- Modify: `app/src/lib/types.ts`, `app/src/lib/api.ts`, `app/src/lib/library/view.ts`
- Create: `app/src/lib/library/nivoi.ts`
- Test: `app/src/lib/library/nivoi.test.ts`, `app/src/lib/library/view.test.ts`

**Interfaces:**
- Consumes: oblik `Job.to_dict` iz Taska 4 i rute iz Taska 5.
- Produces:
  - `types.ts`:
    - `type Nivo = "brza" | "srednja" | "duboka"`;
    - `interface Faza { id: string; koraci: string[]; procjena_s: number | null; trajanje_s: number | null; stanje: "ceka" | "radi" | "gotovo" | "greska" }`;
    - `Job` dobija `nivo: Nivo | null`, `phases: Faza[]`, `pocetak: number`, `korak_pocetak: number | null`; `kind` dobija `"gitare"`;
    - `SongState` dobija `dodaci?: { vokali: boolean; klavir: boolean; gitare: boolean }`.
  - `api.ts`:
    - `startJob(id, vrsta, nivo?: Nivo)`;
    - `upload(file, nivo: Nivo)` dodaje `&nivo=`;
    - `nivoi(songId?: string) => call<{ trajanje_s: number | null; nivoi: { id: Nivo; procjena_s: number | null }[] }>`.
  - `nivoi.ts`:
    - `NIVOI: { id: Nivo; naziv: string; opis: string }[]`, s tekstovima iz speca („Rečenice nivoa“);
    - `loadNivo(st: Storage): Nivo` (ključ `guitarlab.nivo`, nepoznato → `"srednja"`) i `saveNivo(st, n)`;
    - `oko(sekunde: number | null): string`: `null` → `""`; ispod 60 s → „1 min“; do 59 min → „N min“ (zaokruženo); inače „1 h 40 min“.
  - `view.ts`:
    - `FAZE: Record<string, { naziv: string; opis: string }>` za `razdvajanje`, `vokali`, `klavir`, `gitare`, `akordi`, `tekst`, s rečenicama iz speca. Ostali id-evi koriste postojeći `COMMAND` naziv i prazan opis.
    - `STEP` dobija `udarci: "udarci i takt"`, `akordi: "akordi"`, `melodija: "melodija vokala"`, `bas: "bas"`, `gitare: "note na vratu"`, `tonalitet: "tonalitet"`.
    - `fazeView(j: Job, now: number): { faze: { id: string; naziv: string; stanje: Faza["stanje"]; fill: number; puls: boolean }[]; tekuca: { naziv: string; pod: string; opis: string } | null; ostalo: string }`:
      - `fill`: gotovo → 1; čeka → 0; radi → `min(0.95, (now − korak_pocetak) / procjena_s)` (bez procjene ili `korak_pocetak` → 0 i `puls: true`);
      - `pod` = `STEP[j.step]`, kad postoji i razlikuje se od koraka;
      - `ostalo` = „još oko “ + `oko(preostalo)` (preostalo = procjena tekuće faze − proteklo, najmanje 0, + procjene faza koje čekaju); kad ijedna od njih nema procjenu → `""`.
    - `gotovoRed(j: Job): string`: „Analizirano za m:ss.“ iz zbira `trajanje_s`.
  - Poslovi bez `phases` (stari server) → `fazeView` pravi faze iz `steps` kao `stepStates`.

- [ ] **Step 1: Pad-testovi** (vitest):
  - `nivoi.test.ts`: `loadNivo` prazno → srednja; `saveNivo` pa `loadNivo` → duboka; smeće → srednja. `oko`: `null` → „“, 30 → „1 min“, 780 → „13 min“, 6000 → „1 h 40 min“.
  - `view.test.ts`:
    - `fazeView` s fazom koja radi 60 s od procjene 100 → `fill ≈ 0.6`;
    - 200 s → 0.95;
    - bez procjene → `puls`, `ostalo == ""`;
    - `ostalo` sabira fazu koja čeka;
    - `tekuca.pod == "melodija vokala"` za `step: "melodija"`, `command: "akordi"`;
    - stari posao bez `phases` daje faze iz `steps`;
    - `gotovoRed` za 760 s → „Analizirano za 12:40.“
- [ ] **Step 2: Pokreni** `npx vitest run src/lib/library`. Expected: FAIL.
- [ ] **Step 3: Implementiraj** po Interfaces bloku.
- [ ] **Step 4: Pokreni** `npx vitest run`. Expected: PASS (svi).
- [ ] **Step 5: Commit** `biblioteka: nivoi analize i prikaz faza (logika)`.

### Task 7: Prekidač nivoa, drop zona i „Analiziraj“

**Files:**
- Create: `app/src/components/NivoPrekidac.svelte`
- Modify: `app/src/components/DropZone.svelte`, `app/src/screens/Biblioteka.svelte`, `app/src/components/SongCard.svelte`

**Interfaces:**
- Consumes: `NIVOI`, `loadNivo`, `saveNivo`, `oko`, `api.nivoi`, `api.upload(file, nivo)`, `api.startJob(id, vrsta, nivo)`.
- Produces:
  - `NivoPrekidac` props: `{ nivo: Nivo; procjene: Record<Nivo, number | null>; onchange: (n: Nivo) => void }`.
  - `DropZone` props: `{ onfiles; admin: boolean; nivo; procjene; onnivo }`.
  - `SongCard` `onjob: (vrsta, nivo?: Nivo) => void`.

Izgled je kao na platnu `AnalizaNivo`:
- **Prekidač:**
  - `role="radiogroup"` s tri `role="radio"` dugmeta, svako visine najmanje 44 px;
  - izabrani je `var(--text)` pozadina s tamnim slovima i narandžastom lampicom (7 px krug, `var(--accent)`, blagi sjaj);
  - strelice lijevo i desno mijenjaju izbor.
- **Tooltip prekidača** (po uzoru na `Tip.svelte`: prelaz mišem i fokus, Esc zatvara) pokazuje „<Naziv>, oko <oko(procjena)>“ i opis nivoa.
- **Drop zona:** prekidač stoji samo za admina, između teksta i „Dodaj pjesmu“; podnaslov je „mp3 ili wav“. Klik na prekidač ne otvara izbor fajla: prekidač je izvan `<label>` za `input` ili zaustavlja događaj.
- **Biblioteka:**
  - `nivo = $state(loadNivo(localStorage))`; promjena zove `saveNivo`;
  - `procjene` iz `api.nivoi()` jednom pri učitavanju, samo za admina;
  - `upload` šalje `nivo`.
- **SongCard „Analiziraj“:** za admina je podijeljeno dugme:
  - glavni dio „Analiziraj“ i prigušeno ime zapamćenog nivoa (zapamćeni nivo dolazi prop-om `nivo`);
  - strelica otvara meni (`<menu>` s tri dugmeta: naziv i „oko N min“ iz `api.nivoi(song.id)`, učitano pri otvaranju);
  - izbor iz menija pokreće taj nivo i ne mijenja zapamćeni;
  - Esc i klik van zatvaraju meni.
  - Korisnik ima obično „Analiziraj“, kao danas.

- [ ] **Step 1:** Napravi komponentu i izmjene po gornjem opisu.
- [ ] **Step 2: Provjeri** `npm run check`. Expected: 0 errors, 0 warnings.
- [ ] **Step 3: Pokreni** `npx vitest run`. Expected: PASS.
- [ ] **Step 4: Commit** `biblioteka: prekidač nivoa analize i podijeljeno dugme Analiziraj`.

### Task 8: Prikaz faza na kartici, gotov red, dugme u playeru, provjera uživo

**Files:**
- Modify: `app/src/components/JobSteps.svelte`, `app/src/components/SongCard.svelte`, `app/src/screens/Biblioteka.svelte`, `app/src/screens/Player.svelte`, `CLAUDE.md`

**Interfaces:**
- Consumes: `fazeView`, `gotovoRed`, `FAZE`, `Tip.svelte`, `SongState.dodaci`, `api.startJob`.

Izgled je kao na platnu `AnalizaFaze`.
- **`JobSteps`:**
  - trake po fazi (postojeći stil, `fill` kao širina narandžastog dijela, `puls` = postojeća animacija; `prefers-reduced-motion` je gasi);
  - ispod traka jedan red: **naziv faze**, „: pod“, `Tip` s opisom faze (kad opis postoji), desno `ostalo` i „Otkaži“;
  - `now` se osvježava svake sekunde dok je posao aktivan (biblioteka već osvježava pjesme svake sekunde; dovoljan je `$state` sat u komponenti s `setInterval` od 1 s, očišćen u `$effect` povratku).
  - Kod greške red pokaže `Greška: …` i „Pokušaj ponovo“ (`onjob("analiza", job.nivo ?? undefined)` za analizu, inače ista vrsta).
- **Gotovo:** `SongCard` pokazuje gotov posao dok se ne klikne „U redu“ (`Biblioteka` drži `Set` sklonjenih id-eva poslova u memoriji). Red sadrži:
  - ikonu `check_circle`;
  - `gotovoRed(job)` + „ <tonalitet>, <tempo> BPM.“ kad postoje;
  - dugmad iz `song.dodaci`: „Glavni vokal“ (`vokali`), „Klavir (SW)“ (`klavir`), „Note gitara“ (`gitare`);
  - „U redu“.
- **Player:** `job()` prima `"gitare"`; dugme „Dodaj note gitara“ kad je `data.dodaci?.gitare`, uz postojeća dva, s `title` „basic-pitch na gitarskoj traci, nekoliko minuta“. Poruka pokretanja: „Note gitara se računaju.“
- **`CLAUDE.md`:** u tački 9 (Sve što je dizajnirano…) dodaj stavku „Nivoi analize (admin)“ sa specom, granom `analiza-nivoi` i kratkim opisom (prekidač Brza / Srednja / Duboka uz drop zonu, faze s procjenom, dodatak „Note gitara“).

- [ ] **Step 1:** Izmjene po gornjem opisu.
- [ ] **Step 2: Provjeri** `npm run check` (0/0), `npx vitest run`, `npm run build`, i cijeli pytest. Expected: sve zeleno.
- [ ] **Step 3: Provjera uživo:**
  - admin server na kopiji biblioteke u scratchpadu (ne na pravom `training/`), preko `preview_start`;
  - prekidač mijenja nivo i tooltip, a izbor ostaje poslije ponovnog učitavanja;
  - prevlačenje kratkog wav-a pokreće posao s izabranim nivoom; kartica pokazuje faze, pod-korak „Demucs“ i „još oko …“;
  - „Otkaži“ radi;
  - snimak ekrana kartice u toku i prekidača s tooltipom.
- [ ] **Step 4: Commit** `biblioteka: faze analize na kartici, gotov red i dodatak note gitara`.

---

## Self-review

- **Pokrivenost speca:**
  - nivoi i sastav → Task 4;
  - becruily zastavica → 1;
  - pod-koraci → 2;
  - brzine i procjene → 3 i 4;
  - rute i upload → 5;
  - prekidač i podijeljeno dugme → 7;
  - kartica, gotovo, greška i player → 8;
  - korisnička verzija ostaje ista → Tasks 4, 5 i 7.
- **Imena:** `Brzine.zabiljezi` / `procjena`, `phases_of`, `speed_key`, `fazeView`, `gotovoRed`, `oko`, `loadNivo` / `saveNivo` su ista u svim taskovima.
- **Odstupanje od speca:** `naziv` i `opis` faze nisu u `Job.phases` na serveru nego u frontendu (`FAZE`), jer spec rečenice drži u frontendu. Server šalje samo `id`.
