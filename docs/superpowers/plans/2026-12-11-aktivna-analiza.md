# Aktivna i startna analiza, Dodaj tekst: plan implementacije

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Admin program čuva svaku urađenu analizu (Brza, Srednja, Duboka, Korisnička), u playeru se bira aktivna, a u editoru startna analiza za akorde. Tekst dodan poslije analize se poravna s vokalom i odmah teče u playeru (Task 10–11).

**Architecture:** Aktivna analiza ostaje na starom mjestu (`work/<pjesma>/stems_model/`, `analysis.json`, `note_gitare.json`), pa sav postojeći kod radi bez izmjene. Sačuvane kopije su u `work/<pjesma>/analize/<nivo>/`; promjena aktivne vrati kopiju na staro mjesto. Novi modul `desktop/analize.py` drži sve operacije nad kopijama; `JobQueue` dobija kuke na početku i kraju posla, kojima admin sklanja i čuva analize.

**Tech Stack:** Python 3.11, FastAPI, pytest; Svelte 5 + TypeScript, vitest.

**Spec:** `docs/superpowers/specs/2026-12-11-aktivna-analiza-design.md` (uz njega i `2026-12-11-nivoi-analize-design.md`); za Task 10–11 `docs/superpowers/specs/2026-12-11-dodaj-tekst-design.md`.

## Global Constraints

- Samo admin program; korisnička verzija se ne mijenja (`rt.korisnik`: bez kuka, bez polja Analiza, `make_commands` korisnika isti).
- Nikad ne pushati i ne spajati u `main` bez Elvisa. Commit po zadatku, poruka završava s `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Audio ne ide na server; `analize/` i `aktivna.json` su u `work/` (nije u gitu).
- Model v4 i parametri analize se ne mijenjaju. Sinan ne ulazi u učenje.
- Testovi ne diraju Elvisove prave `training/` i `work/` (tmp_path).
- Nivoi, redom od najdubljeg: `duboka`, `srednja`, `brza`, `korisnicka`. Nazivi: Duboka, Srednja, Brza, Korisnička.
- Tooltip Korisničke (prekidač i meni): „Isto što dobija korisnik: Demucs trake i akordi s modelom koji korisnici imaju (sada v4), bez nota gitara.“
- Katanac u playeru: „Akordi se uređuju na <Startna u lokativu>“ (Dubokoj, Srednjoj, Brzoj, Korisničkoj).
- Upozorenje u editoru: „Akordi iz <stara, genitiv> s tvojim ispravkama zamijenit će se akordima iz <nova, genitiv>. Stara verzija ostaje u istoriji (.arhiva i git).“ (genitiv: Duboke, Srednje, Brze, Korisničke).
- Tekstovi „Dodaj tekst“: dugme „Dodaj tekst“ (ikona `lyrics`); prozor: naslov „Dodaj tekst“, „Zalijepi tekst stih po stih. Program nađe kad se pjeva svaka riječ i stavi akorde iznad riječi. Traje nekoliko minuta.“, [Otkaži] [Poravnaj s vokalom]; faze „Vremena riječi“, „Akordi iznad riječi“; obavještenje „Tekst i akordi iznad riječi su prijedlog programa, još ih nisi pregledao.“ s linkom „Pregledaj u editoru“.
- Testovi: `C:/Code/GuitarLab/.venv/Scripts/python -m pytest -q -p no:cacheprovider`; u `app/` `npx vitest run`, `npm run check` (0 grešaka i upozorenja). U worktreeju `app\node_modules` je privremeni junction na `C:\Code\GuitarLab\app\node_modules` (PowerShell `New-Item -ItemType Junction`; ukloniti s `[System.IO.Directory]::Delete('app\node_modules')` prije kraja).

## Review Focus

1. **Hardlink u aktivnoj kopiji.** Alati (`razdvoji`, `gitare_stereo`, `sf.write`) pišu preko postojećih fajlova u `work/<pjesma>/`; da je ijedan hardlink na `analize/`, pokvarili bi sačuvanu analizu. Test: poslije `vrati`, upis u `work/stems_model/guitar.wav` ne mijenja `analize/<nivo>/stems_model/guitar.wav` (Task 1).
2. **Posao koji padne ili se otkaže.** Aktivna mora ostati upotrebljiva: kuka `kraj` vrati sačuvanu aktivnu. Test u Task 3.
3. **Pjesma bez ijedne analize ili samo s trakama.** `prenesi` ne smije pasti ni napraviti praznu analizu; player i editor rade kao danas. Test u Task 1 i Task 5.
4. **Promjena aktivne dok radi posao** (i poravnanje teksta, i priprema): 409, bez kopiranja. Test u Task 5 i Task 6.
5. **Prekid usred `vrati`** (zatvoren program): `stems_model/` mora imati oznaku `.nedovrseno` dok se kopira, pa ga `stems_ready` ne uzima kao gotovog, a `cleanup_unfinished` ga obriše. Test u Task 1.

---

### Task 1: `desktop/analize.py`, čuvanje i vraćanje analiza

**Files:**
- Create: `desktop/analize.py`
- Test: `tests/test_analize.py`

**Interfaces:**
- Produces:
  - `NIVOI_SVI = ("duboka", "srednja", "brza", "korisnicka")`, `IZLAZI = ("stems_model", "analysis.json", "note_gitare.json")`, `FOLDER = "analize"`, `AKTIVNA = "aktivna.json"`
  - `sacuvaj(work_dir: Path, nivo: str, model: str, dodaci: list[str] | None = None, prenesena: bool = False) -> dict` → meta `{"nivo", "datum" (ISO, lokalno vrijeme, sekunde), "model", "fajlovi": [relativne posix putanje, sortirane], "dodaci", "prenesena"}`, upisana u `analize/<nivo>/analiza.json`
  - `vrati(work_dir: Path, nivo: str) -> dict[str, str]` → mapa `preuzeto`: relativna putanja fajla u aktivnoj koji izabrana analiza nema → nivo iz kojeg je ostao
  - `skloni(work_dir: Path) -> None`
  - `stanje(work_dir: Path) -> dict` → `{"aktivna": str | None, "osnova": str | None, "preuzeto": dict[str, str], "analize": [meta, ...]}` (analize po `NIVOI_SVI`)
  - `postavi(work_dir: Path, **polja) -> dict` (ključevi `aktivna`, `osnova`, `preuzeto`; ostali ostaju)
  - `zadana(st: dict) -> str | None`
  - `nivo_po_sadrzaju(work_dir: Path) -> str`
  - `prenesi(work_dir: Path, ima_nacrt: bool, model: str) -> bool`

- [ ] **Step 1: Napiši testove**

Pomoćna funkcija u testu pravi `work/` s `stems_model/{guitar,vocals,bass,drums,other}.wav` (sadržaj su bajtovi, ne pravi audio), `stems_model/info.json`, `analysis.json`, po potrebi `note_gitare.json`.

```python
def test_sacuvaj_kopira_izlaze_i_meta(tmp_path):
    w = _work(tmp_path, note=True)
    meta = sacuvaj(w, "srednja", "v4")
    d = w / "analize" / "srednja"
    assert (d / "analysis.json").read_bytes() == (w / "analysis.json").read_bytes()
    assert (d / "stems_model" / "guitar.wav").is_file() and (d / "note_gitare.json").is_file()
    assert meta["nivo"] == "srednja" and meta["model"] == "v4" and meta["prenesena"] is False
    assert "note_gitare.json" in meta["fajlovi"] and "stems_model/guitar.wav" in meta["fajlovi"]
    assert json.loads((d / "analiza.json").read_text(encoding="utf-8")) == meta

def test_sacuvaj_isti_fajl_dijeli_hardlinkom(tmp_path):
    w = _work(tmp_path)
    sacuvaj(w, "brza", "v4"); sacuvaj(w, "korisnicka", "v4")
    a = w / "analize" / "brza" / "stems_model" / "guitar.wav"
    b = w / "analize" / "korisnicka" / "stems_model" / "guitar.wav"
    assert os.path.samefile(a, b)

def test_sacuvaj_isti_nivo_zamijeni_staru_kopiju(tmp_path):
    w = _work(tmp_path, note=True); sacuvaj(w, "srednja", "v4")
    (w / "note_gitare.json").unlink(); (w / "analysis.json").write_text('{"key": "D"}', encoding="utf-8")
    meta = sacuvaj(w, "srednja", "v4")
    assert not (w / "analize" / "srednja" / "note_gitare.json").exists()
    assert "note_gitare.json" not in meta["fajlovi"]

def test_vrati_pravi_kopiju_ne_hardlink(tmp_path):
    w = _work(tmp_path); sacuvaj(w, "brza", "v4"); skloni(w)
    vrati(w, "brza")
    (w / "stems_model" / "guitar.wav").write_bytes(b"novo")
    assert (w / "analize" / "brza" / "stems_model" / "guitar.wav").read_bytes() != b"novo"

def test_vrati_ostavlja_sto_analiza_nema_i_javlja_odakle(tmp_path):
    w = _work(tmp_path, note=True, lead=True)  # Duboka: note gitara i vocals_lead.wav
    sacuvaj(w, "duboka", "v4"); postavi(w, aktivna="duboka")
    skloni(w); _work(tmp_path)  # Brza: bez nota i glavnog vokala
    sacuvaj(w, "brza", "v4")
    vrati(w, "duboka")
    preuzeto = vrati(w, "brza")
    assert (w / "note_gitare.json").is_file() and (w / "stems_model" / "vocals_lead.wav").is_file()
    assert preuzeto == {"note_gitare.json": "duboka", "stems_model/vocals_lead.wav": "duboka"}

def test_vrati_drzi_oznaku_dok_kopira(tmp_path, monkeypatch):
    w = _work(tmp_path); sacuvaj(w, "brza", "v4"); skloni(w)
    seen = []
    real = shutil.copy2
    monkeypatch.setattr(shutil, "copy2", lambda s, d, **k: (seen.append((Path(d).parent / MARKER).exists()), real(s, d))[1])
    vrati(w, "brza")
    assert any(seen) and not (w / "stems_model" / MARKER).exists() and stems_ready(w)

def test_skloni_brise_samo_izlaze(tmp_path):
    w = _work(tmp_path, note=True); (w / "rijeci.json").write_text("{}", encoding="utf-8"); (w / "sep").mkdir()
    skloni(w)
    assert not (w / "stems_model").exists() and not (w / "analysis.json").exists() and not (w / "note_gitare.json").exists()
    assert (w / "rijeci.json").is_file() and (w / "sep").is_dir()

def test_zadana_osnova_pa_najdublja():
    an = [{"nivo": "brza"}, {"nivo": "srednja"}]
    assert zadana({"osnova": None, "analize": an}) == "srednja"
    assert zadana({"osnova": "brza", "analize": an}) == "brza"
    assert zadana({"osnova": "duboka", "analize": an}) == "srednja"  # osnova bez kopije se ne uzima
    assert zadana({"osnova": None, "analize": []}) is None

@pytest.mark.parametrize("info, note, want", [
    ({"guitar_model": "becruily"}, False, "duboka"), ({"vokali": "anvuew"}, False, "duboka"),
    ({"klavir": "sw"}, False, "duboka"), ({"guitar_model": "htdemucs_6s"}, True, "srednja"),
    ({"guitar_model": "htdemucs_6s"}, False, "brza")])
def test_nivo_po_sadrzaju(tmp_path, info, note, want): ...

def test_prenesi_jednom(tmp_path):
    w = _work(tmp_path, note=True)
    assert prenesi(w, ima_nacrt=True, model="v4") is True
    st = stanje(w)
    assert st["aktivna"] == st["osnova"] == "srednja" and st["analize"][0]["prenesena"] is True
    assert prenesi(w, ima_nacrt=True, model="v4") is False

def test_prenesi_bez_analize_ne_radi_nista(tmp_path):
    w = tmp_path / "work" / "p"; w.mkdir(parents=True)
    assert prenesi(w, ima_nacrt=False, model="v4") is False and not (w / "analize").exists()

def test_stanje_ignorise_pokvaren_meta(tmp_path):
    w = _work(tmp_path); sacuvaj(w, "brza", "v4")
    (w / "analize" / "srednja").mkdir(); (w / "analize" / "srednja" / "analiza.json").write_text("{", encoding="utf-8")
    assert [a["nivo"] for a in stanje(w)["analize"]] == ["brza"]
```

- [ ] **Step 2: Pokreni i vidi da padaju**

Run: `C:/Code/GuitarLab/.venv/Scripts/python -m pytest tests/test_analize.py -q -p no:cacheprovider`
Expected: FAIL, `ModuleNotFoundError: No module named 'desktop.analize'`

- [ ] **Step 3: Napiši `desktop/analize.py`**

- `sacuvaj`: kopira u `analize/.<nivo>.novo/`, pa obriše stari `analize/<nivo>/` i preimenuje. Za svaki fajl: ako drugi `analize/<x>/` (x ≠ nivo) ima istu relativnu putanju, istu veličinu i isti sha256 → `os.link`, inače (i na `OSError`) `shutil.copy2`. Fajl s oznakom `MARKER` u `stems_model/` znači nedovršene trake: tada se `stems_model` ne kopira.
- `vrati`: za `stems_model/` prvo upiše `MARKER`, `info.json` kopira zadnji, pa ukloni `MARKER`. Svaki cilj se prvo obriše (`unlink`), pa `shutil.copy2`: nikad link. `preuzeto` = izlazni fajlovi u aktivnoj kojih nema u `fajlovi` izabrane analize; vrijednost je stari `preuzeto[putanja]` ako postoji, inače dotadašnja `aktivna`. Upiše `aktivna` i `preuzeto` (`postavi`).
- `postavi`: atomski upis `aktivna.json` (`.tmp` pa `os.replace`), čuva ključeve koje ne dira.
- `nivo_po_sadrzaju`: `info.json` iz `stems_model/` (`MARKER`, `STEMS` i `stems_ready` iz `desktop.library`).
- `prenesi`: radi samo kad nema `analize/` i postoji `analysis.json` ili gotove trake.

- [ ] **Step 4: Pokreni testove**

Run: `C:/Code/GuitarLab/.venv/Scripts/python -m pytest tests/test_analize.py -q -p no:cacheprovider`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add desktop/analize.py tests/test_analize.py
git commit -m "analize: čuvanje i vraćanje analiza po nivou"
```

---

### Task 2: kuke `JobQueue` na početku i kraju posla

**Files:**
- Modify: `desktop/jobs.py` (`JobQueue.__init__`, `_run`)
- Test: `tests/test_jobs.py`

**Interfaces:**
- Produces: `JobQueue(..., kuke=None)`; `kuke` ima `pocetak(job: Job) -> None` i `kraj(job: Job) -> None`. `pocetak` se zove u radnoj niti prije prvog koraka; izuzetak iz nje = posao `greska` s porukom izuzetka, bez pokretanja koraka. `kraj` se zove jednom, poslije konačnog stanja (`gotovo`, `greska`, `otkazano`) i poslije `cleanup_unfinished`; izuzetak iz nje se samo upiše u log. Posao otkazan dok čeka nema ni `pocetak` ni `kraj`.

- [ ] **Step 1: Testovi** (postojeći `FakePopen` iz `test_jobs.py`)

```python
def test_kuke_pocetak_i_kraj_redom(tmp_path):
    calls = []
    class K:
        def pocetak(self, job): calls.append(("pocetak", job.state))
        def kraj(self, job): calls.append(("kraj", job.state))
    q = JobQueue(tmp_path, commands=lambda *a, **k: [("akordi", ["x"])], popen=fake_ok, kuke=K())
    job = q.submit("analiza", ref); wait(job)
    assert calls == [("pocetak", "radi"), ("kraj", "gotovo")]

def test_kuke_pocetak_greska_ne_pokrece_korake(tmp_path):  # popen se ne zove, job.state == "greska", job.error == poruka
def test_kuke_kraj_na_gresci_i_otkazu(tmp_path):            # kraj vidi "greska" i "otkazano"
def test_kuke_kraj_izuzetak_ne_rusi_posao(tmp_path):        # job.state ostaje "gotovo"
```

- [ ] **Step 2:** Run `... -m pytest tests/test_jobs.py -q -k kuke` → FAIL (`unexpected keyword argument 'kuke'`)
- [ ] **Step 3:** Implementiraj kuke u `_run` (jedan izlaz iz funkcije, npr. `try/finally` oko koraka koji zove `kraj`).
- [ ] **Step 4:** Run `... -m pytest tests/test_jobs.py -q` → PASS
- [ ] **Step 5: Commit** `jobs: kuke na početku i kraju posla`

---

### Task 3: admin kuke, nivo Korisnička i spajanje u server

**Files:**
- Modify: `desktop/analize.py` (klasa `Kuke`, `model_verzija`), `desktop/jobs.py` (`NIVOI`, `_analiza`), `desktop/server.py` (`create_app`, `nivo_koraci`)
- Test: `tests/test_analize.py`, `tests/test_jobs.py`, `tests/test_server.py` (gdje su testovi `/api/analiza/nivoi`)

**Interfaces:**
- Consumes: Task 1, Task 2.
- Produces:
  - `model_verzija(root: Path) -> str`: ime (`stem`) zadnjeg fajla iz `engine/verzije/` (`tools.objavi_modele.latest_engine`), npr. `"v4"`.
  - `DODACI = ("vokali", "klavir", "gitare", "becruily")`.
  - `class Kuke: __init__(self, model: str, ima_nacrt: Callable[[Path], bool])`, plus `pocetak(job)` i `kraj(job)`.
  - `jobs.NIVOI = ("brza", "srednja", "duboka", "korisnicka")`; `ZADANI_NIVO` ostaje `"srednja"`.

Ponašanje `Kuke`:
- `pocetak`, posao `analiza`: `prenesi(...)`, pa `skloni(job.work_dir)`. Ostale vrste: samo `prenesi`.
- `kraj`, `analiza` gotova: `sacuvaj(work_dir, job.nivo, model)`; zatim `z = zadana(stanje)`; ako `z != job.nivo`, `vrati(work_dir, z)`, inače `postavi(aktivna=job.nivo, preuzeto={})`.
- `kraj`, posao iz `DODACI` gotov: `a = stanje.aktivna`; `sacuvaj(work_dir, a, model, dodaci=stari_dodaci + [job.kind])` (bez duplikata). Bez aktivne (pjesma bez analize): ništa.
- `kraj`, `priprema` gotova: ako `osnova` nije postavljena, a `aktivna` jeste → `postavi(osnova=aktivna)`.
- `kraj`, `analiza` s greškom ili otkazana: ako postoji `aktivna`, `vrati(work_dir, aktivna)`.

`_analiza` (admin):
- Razdvajanje je uvijek prvi korak, jer `pocetak` skloni trake. Demucs, becruily, karaoke i SW izlazi su u kešu `sep/`, pa se modeli ne pokreću ponovo.
  - **Ruling za izvršioca:** ovo mijenja pravilo iz spec-a nivoa „gotove trake se ne razdvajaju ponovo“. Testove nivoa koji to očekuju prilagodi i zapiši u ledger.
- `korisnicka`: `razdvajanje` s `--bez-becruily`, bez `_gitare`, akordi s `--config <engine/verzije/<model_verzija>.json>`.

`nivo_koraci["korisnicka"] = ["razdvajanje", "akordi"]`.

Server: `JobQueue(..., kuke=None if rt.korisnik else Kuke(model_verzija(ROOT), ima_nacrt=<gt fajl pjesme postoji>))`. `ima_nacrt` dobija `work_dir`, a ref se nađe po `job.song_id` (`resolve`). Ako je jednostavnije, `Kuke` dobija funkciju `ima_nacrt(song_id)`; izbor je izvršioca, uz Ruling u ledgeru.

- [ ] **Step 1: Testovi**

```python
def test_kuke_analiza_cuva_nivo_i_vraca_zadanu(tmp_path):
    w = _work(tmp_path, note=True); sacuvaj(w, "duboka", "v4"); postavi(w, aktivna="duboka", osnova="duboka")
    k = Kuke("v4", ima_nacrt=lambda _: True)
    job = SimpleNamespace(kind="analiza", nivo="brza", state="radi", work_dir=w, song_id="s:p")
    k.pocetak(job); assert not (w / "analysis.json").exists()
    _work(tmp_path)  # posao napravio Brzu
    job.state = "gotovo"; k.kraj(job)
    st = stanje(w)
    assert [a["nivo"] for a in st["analize"]] == ["duboka", "brza"] and st["aktivna"] == "duboka"
    assert (w / "note_gitare.json").is_file()  # vraćena Duboka

def test_kuke_analiza_greska_vraca_aktivnu(tmp_path):     # poslije pocetak + state "greska": analysis.json je opet Dubokin
def test_kuke_dodatak_dopuni_aktivnu(tmp_path):           # kind "vokali" gotov → analize/duboka ima vocals_lead.wav, dodaci == ["vokali"]
def test_kuke_priprema_postavi_osnovu(tmp_path):          # osnova None, aktivna "brza" → osnova "brza"

def test_commands_korisnicka(tmp_path):
    steps = commands_for("analiza", ref, root, nivo="korisnicka")
    assert [n for n, _ in steps] == ["razdvajanje", "akordi"]
    assert "--bez-becruily" in steps[0][1]
    assert steps[1][1][steps[1][1].index("--config") + 1].endswith("v4.json")

def test_commands_analiza_uvijek_razdvaja(tmp_path):      # gotove trake: prvi korak je ipak "razdvajanje" (brza, srednja, duboka)
def test_nivoi_endpoint_ima_korisnicku(client):           # /api/analiza/nivoi: id-jevi ["brza", "srednja", "duboka", "korisnicka"]
def test_upload_korisnicka(client):                        # ?nivo=korisnicka → 200, posao s nivo "korisnicka"
def test_korisnik_bez_kuka(...):                           # create_app s korisnik runtime: jobs.kuke is None
```

- [ ] **Step 2:** Run `... -m pytest tests/test_analize.py tests/test_jobs.py tests/test_server.py -q` → novi testovi FAIL
- [ ] **Step 3:** Implementacija po opisu iznad.
- [ ] **Step 4:** Run cijeli `pytest` → PASS (stari testovi nivoa prilagođeni Rulingom)
- [ ] **Step 5: Commit** `analize: admin kuke, nivo Korisnička`

---

### Task 4: nacrt akorada iz trake aktivne analize

Danas `tools/groundtruth.py` (`build_candidate`, `chords_from_lyrics`) pravi nacrt iz starih traka `work/<pjesma>/stems/` (DSP ili demucs-onnx iz `analyze_song`), a ne iz analize nivoa. Da bi startna analiza bila startna tačka, nacrt čita njene trake.

**Files:**
- Modify: `tools/groundtruth.py`
- Test: `tests/test_groundtruth.py`

**Interfaces:**
- Produces: `candidate_stems(work: Path, audio: Path, cfg) -> Path`. Vraća `work/stems_model` kad su trake gotove (`info.json` postoji, nema `MARKER`). Inače vraća `work/stems`, a kad tamo fale `REQUIRED` trake, prvo pozove `analyze_song`, kao danas.

- [ ] **Step 1: Testovi**

```python
def test_candidate_stems_uzima_model_trake(tmp_path, monkeypatch):
    w = tmp_path / "p"; (w / "stems_model").mkdir(parents=True); (w / "stems_model" / "info.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(groundtruth, "analyze_song", lambda *a: pytest.fail("ne treba DSP"))
    assert candidate_stems(w, tmp_path / "a.mp3", AnalysisConfig()) == w / "stems_model"

def test_candidate_stems_bez_modela_kao_danas(tmp_path, monkeypatch):   # nema stems_model → analyze_song pozvan, vraća w / "stems"
def test_candidate_stems_nedovrseno(tmp_path, monkeypatch):            # stems_model s MARKER → stems
```

- [ ] **Step 2:** Run → FAIL (`cannot import name 'candidate_stems'`)
- [ ] **Step 3:** Implementiraj i upotrijebi u obje funkcije umjesto bloka `stems = work / "stems"; if not all(...): analyze_song(...)`.
- [ ] **Step 4:** Run cijeli `pytest` → PASS (golden testovi koriste `stems/` u tmp, pa ostaju isti)
- [ ] **Step 5: Commit** `pregled: nacrt iz traka aktivne analize`

---

### Task 5: player čita aktivnu analizu, promjena aktivne

**Files:**
- Modify: `desktop/player.py` (`player_data`), `desktop/server.py` (nova ruta)
- Test: `tests/test_player.py` (ili gdje su testovi `player_data`), `tests/test_server.py`

**Interfaces:**
- Consumes: Task 1 (`prenesi`, `stanje`, `vrati`, `postavi`).
- Produces:
  - `player_data(ref, admin, models)` za admin dodaje:
    - `"analize": [{"nivo", "datum", "model", "dodaci", "startna": bool}]`;
    - `"aktivna"`, `"osnova"`;
    - `"preuzeto": [{"sta": "note gitara" | "glavni vokal" | "stereo gitare", "iz": nivo}]`. Grupe: `note_gitare.json` → note gitara; `stems_model/vocals_lead.wav` i `vocals_back.wav` → glavni vokal; `stems_model/guitar_a.wav` i `guitar_b.wav` → stereo gitare; ostale putanje se ne javljaju.
  - Korisnik dobija `analize: []`, `aktivna: None`, `osnova: None`, `preuzeto: []`.
  - Prije čitanja admin zove `prenesi(ref.work_dir, ima_nacrt=<gt postoji>, model)`.
  - Nacrt iz `ground_truth` se koristi samo kad je `osnova is None or aktivna == osnova`; inače akordi iz `analysis.json` (`chords_source = "analiza"`).
  - Kad je `note gitara` u `preuzeto`, a aktivni `analysis.json` nema `gitare`, slojevi `gitare`, `lead` i `ritam` se uzmu iz `analize/<iz>/analysis.json`.
  - `POST /api/songs/{id}/aktivna` `{"nivo": str}` → `player_data(...)`:
    - 400 za nivo van `NIVOI_SVI`;
    - 404 kad ta analiza nije sačuvana;
    - 409 „Sačekaj da posao na pjesmi završi“ kad `jobs.for_song(id)` ima stanje `ceka` ili `radi`;
    - 403 u korisničkoj verziji.

- [ ] **Step 1: Testovi**

```python
def test_player_aktivna_nije_osnova_pokazuje_analizu(tmp_path):  # gt postoji, osnova "duboka", aktivna "brza" → chords_source == "analiza"
def test_player_aktivna_je_osnova_pokazuje_nacrt(tmp_path):      # → chords_source == "ground_truth"
def test_player_preuzeto_i_lead_iz_druge(tmp_path):              # Brza aktivna, Duboka ima gitare → preuzeto [{"sta": "note gitara", "iz": "duboka"}], lead nije prazan
def test_player_prenese_staru_pjesmu(tmp_path):                  # samo work/ bez analize/ → analize ima jednu, prenesena
def test_player_pjesma_bez_analize(tmp_path):                    # nema ničega → analize == [], aktivna None, ne pada
def test_aktivna_ruta_vraca_kopiju(client):                      # 200, aktivna == "brza", analysis.json je Brzin
def test_aktivna_ruta_409_dok_radi_posao(client):                # posao "rijeci" u stanju radi → 409, fajlovi nepromijenjeni
def test_aktivna_ruta_404_i_400(client):
def test_aktivna_ruta_korisnik_403(client_korisnik):
```

- [ ] **Step 2:** Run → FAIL
- [ ] **Step 3:** Implementacija.
- [ ] **Step 4:** Run cijeli `pytest` → PASS
- [ ] **Step 5: Commit** `player: aktivna analiza i promjena aktivne`

---

### Task 6: editor, startna analiza i zamjena uz upozorenje

**Files:**
- Modify: `desktop/review.py` (GET podaci, nova ruta), `desktop/server.py` ako ruta treba `jobs`
- Test: `tests/test_review.py` (ili postojeći testovi review rute), `tests/test_server.py`

**Interfaces:**
- Consumes: Task 1, Task 3 (`Kuke` postavi osnovu poslije pripreme), Task 4.
- Produces:
  - GET `/api/songs/{id}/review` (i 409 odgovor „priprema“) za admin dodaje `analize`, `aktivna`, `osnova` (isti oblik kao u playeru).
  - `POST /api/songs/{id}/osnova` `{"nivo": str}` → `{"posao": job dict | None, "aktivna", "osnova"}`. Greške kao `aktivna`: 400 / 404 / 409 / 403.
    - Bez nacrta (`ground_truth/<pjesma>.json` ne postoji): `vrati(nivo)`, `postavi(aktivna=nivo, osnova=nivo)`, `posao: None`.
    - S nacrtom:
      1. `archive_file` za `ground_truth/<pjesma>.json` i `akordi.txt`, pa obriši gt i `pregled_kandidat.json`;
      2. kad gt ima `"source": "model"` i postoji `tekst.txt`, `akordi.txt` dobija sadržaj `tekst.txt` (nacrt sa samo tekstom; vremena riječi ostaju);
      3. `vrati(nivo)`, `postavi(aktivna=nivo, osnova=nivo)`;
      4. `jobs.submit("priprema", ref)`.

- [ ] **Step 1: Testovi**

```python
def test_osnova_bez_nacrta_samo_postavi(client, tmp_path):       # posao None, osnova == "brza", gt ne postoji
def test_osnova_zamjena_tekst_nacrt(client, tmp_path):           # gt source "tekst": gt u .arhiva, akordi.txt isti, posao kind == "priprema"
def test_osnova_zamjena_model_nacrt(client, tmp_path):           # gt source "model": akordi.txt == tekst.txt, stari u .arhiva
def test_osnova_409_dok_radi_posao(client):
def test_review_ima_analize(client):                             # GET review: analize, aktivna, osnova
```

- [ ] **Step 2:** Run → FAIL
- [ ] **Step 3:** Implementacija.
- [ ] **Step 4:** Run cijeli `pytest` → PASS
- [ ] **Step 5: Commit** `editor: startna analiza i zamjena nacrta`

---

### Task 7: frontend, tipovi, api i logika izbora

**Files:**
- Modify: `app/src/lib/types.ts`, `app/src/lib/api.ts`, `app/src/lib/library/nivoi.ts`
- Create: `app/src/lib/player/analize.ts`
- Test: `app/src/lib/library/nivoi.test.ts`, `app/src/lib/player/analize.test.ts`

**Interfaces:**
- Produces:
  - `type Nivo = "brza" | "srednja" | "duboka" | "korisnicka"`.
  - `interface AnalizaInfo { nivo: Nivo; datum: string; model: string; dodaci: string[]; startna: boolean }`.
  - `PlayerData` i `ReviewData` dobijaju `analize?: AnalizaInfo[]; aktivna?: Nivo | null; osnova?: Nivo | null`; `PlayerData` i `preuzeto?: { sta: string; iz: Nivo }[]`.
  - `api.setAktivna(id: string, nivo: Nivo): Promise<PlayerData>`; `api.setOsnova(id: string, nivo: Nivo): Promise<{ posao: Job | null; aktivna: Nivo; osnova: Nivo }>`.
  - `NIVOI` u `nivoi.ts` dobija četvrtu stavku `{ id: "korisnicka", naziv: "Korisnička", opis: <tooltip iz Global Constraints> }`.
  - `analize.ts`:
    - `naziv(n: Nivo): string`, `lokativ(n: Nivo): string` (Dubokoj…), `genitiv(n: Nivo): string` (Duboke…);
    - `opisAnalize(a: AnalizaInfo, aktivna: Nivo | null): string`. Startna: „tvoji akordi“, plus „ · zadana“ kad je startna aktivna. Ostale: „11.12. · model v4“, uz „ · + glavni vokal“ / „ · + SW klavir“ / „ · + note gitara“ / „ · + becruily“ po `dodaci`.
    - `mozeUrediti(aktivna: Nivo | null, osnova: Nivo | null): boolean`: true kad je `osnova` null ili jednaka aktivnoj.
    - `porukaPreuzeto(aktivna: Nivo, preuzeto): string | null`, npr. „Brza nema note gitara ni glavni vokal: uzeti su iz Duboke.“ Kad je preuzeto iz više analiza, svaka dobija svoju rečenicu.
    - `sljedeci(i: number, d: number, n: number): number`: kruženje strelicama.
    - `upozorenje(stara: Nivo, nova: Nivo): string` (tekst iz Global Constraints).

- [ ] **Step 1: Testovi** (vitest), npr.:

```ts
expect(lokativ("duboka")).toBe("Dubokoj"); expect(genitiv("korisnicka")).toBe("Korisničke");
expect(opisAnalize({ nivo: "duboka", datum: "2026-12-11T10:00:00", model: "v4", dodaci: [], startna: true }, "duboka")).toBe("tvoji akordi · zadana");
expect(opisAnalize({ nivo: "brza", datum: "2026-12-11T10:00:00", model: "v4", dodaci: ["vokali"], startna: false }, "duboka")).toBe("11.12. · model v4 · + glavni vokal");
expect(mozeUrediti("brza", "duboka")).toBe(false); expect(mozeUrediti("brza", null)).toBe(true);
expect(porukaPreuzeto("brza", [{ sta: "note gitara", iz: "duboka" }, { sta: "glavni vokal", iz: "duboka" }])).toBe("Brza nema note gitara ni glavni vokal: uzeti su iz Duboke.");
expect(porukaPreuzeto("brza", [])).toBeNull();
expect(sljedeci(0, -1, 3)).toBe(2);
expect(NIVOI.map((n) => n.id)).toEqual(["brza", "srednja", "duboka", "korisnicka"]);
```

- [ ] **Step 2:** `npx vitest run` → FAIL
- [ ] **Step 3:** Implementacija.
- [ ] **Step 4:** `npx vitest run` → PASS; `npm run check` → 0
- [ ] **Step 5: Commit** `app: tipovi i logika aktivne analize`

---

### Task 8: `AnalizaIzbor.svelte` i player

**Files:**
- Create: `app/src/components/AnalizaIzbor.svelte`
- Modify: `app/src/screens/Player.svelte`, `app/src/components/NivoPrekidac.svelte` i meni „Analiziraj“ u `SongCard.svelte` (ako ne čitaju `NIVOI` dinamički)

**Interfaces:**
- Consumes: Task 7.
- Produces: `<AnalizaIzbor analize={AnalizaInfo[]} aktivna={Nivo|null} disabled={boolean} onchange={(n: Nivo) => void} />`.
  - Natpis „Analiza“ (stil `dt` u zaglavlju playera), ispod dugme s imenom i `expand_more` (`aria-haspopup="listbox"`, `aria-expanded`).
  - Lista `role="listbox"`: opcije `role="option"` visine najmanje 44 px; izabrana ima narandžastu tačku (`radio_button_checked`), ispod imena `opisAnalize`.
  - Tastatura: strelice (`sljedeci`), Enter bira, Esc zatvara. Klik van zatvara.
  - S jednom analizom: samo ime, bez dugmeta.
  - `disabled`: dugme onemogućeno, `title="Sačekaj da analiza završi"`.

Player:
- `AnalizaIzbor` je u `<dl>` iza Štimanja, samo kad je `data.analize?.length`.
- `onchange` zove `api.setAktivna` i zamijeni `data`; trake se ponovo učitaju kao poslije završenog posla.
- „Uredi akorde i tekst“ samo kad je `mozeUrediti(data.aktivna, data.osnova)`. Inače prigušen `<span>` s ikonom `lock`: „Akordi se uređuju na <lokativ(osnova)>“.
- Ispod zaglavlja jedan prigušen red `porukaPreuzeto(...)`, kad nije null.
- `disabled` dok pjesma ima posao koji čeka ili radi.

- [ ] **Step 1:** `npm run check` i `npx vitest run` prije izmjene → zeleno (polazna tačka)
- [ ] **Step 2:** Implementacija.
- [ ] **Step 3:** `npm run check` → 0 grešaka i upozorenja; `npx vitest run` → PASS; `npm run build` → OK
- [ ] **Step 4:** Ručna provjera u pravom programu (skill `run` ili `python -m desktop --port 47833 --no-browser` s `GUITARLAB_DATA` na scratch kopiji jedne pjesme s dvije analize, nikad Elvisov pravi `work/`):
  - promjena Duboka → Brza mijenja akorde i pokaže katanac;
  - tastatura radi.
  - Screenshot u ledger.
- [ ] **Step 5: Commit** `player: polje Analiza i katanac za akorde`

---

### Task 9: editor, polje Analiza; dokumentacija

**Files:**
- Modify: `app/src/screens/Editor.svelte`, `CLAUDE.md` (stavka „Nivoi analize (admin)“ u tački 9), memorija `analiza-tri-nivoa.md` na kraju

**Interfaces:**
- Consumes: Task 6, Task 7, Task 8.

Editor:
- `AnalizaIzbor` u traci `.modes`, lijevo od `.seg` pogleda, kad `data.analize?.length > 1`. Izabrana je `osnova` (ili `aktivna` kad osnove nema).
- U panelu „Pripremi pregled“ isti izbor iznad dugmeta.
- Promjena kad nacrt postoji: `confirm(upozorenje(stara, nova))`.
  - Na potvrdu `api.setOsnova`, pa isti tok kao danas poslije `startJob("priprema")` (prati posao, pa `store.load()`).
  - Na odustajanje izbor ostaje.
- Bez nacrta: `api.setOsnova` bez upozorenja.

CLAUDE.md: kratak dodatak uz „Nivoi analize (admin)“:
- četvrti nivo Korisnička;
- sačuvane analize u `work/<pjesma>/analize/`;
- polje Analiza u playeru i editoru;
- startna analiza i katanac;
- nacrt iz traka aktivne analize.

- [ ] **Step 1:** Implementacija.
- [ ] **Step 2:** `npm run check` → 0; `npx vitest run` → PASS; `npm run build` → OK; cijeli `pytest` → PASS
- [ ] **Step 3:** Ručna provjera kao u Task 8: promjena startne s nacrtom pita, a Otkaži ne mijenja ništa.
- [ ] **Step 4: Commit** `editor: polje Analiza (startna tačka); CLAUDE.md`

---

### Task 10: Dodaj tekst, backend (prijedlog u playeru, posao `tekst`)

Spec: `docs/superpowers/specs/2026-12-11-dodaj-tekst-design.md`. Ne zavisi od Task 1–9 osim kuke iz Task 3 (posao `tekst` postavlja startnu kao i `priprema`).

**Files:**
- Modify: `desktop/player.py` (`song_prijedlog`, `player_data`, `dodaci`), `desktop/jobs.py` (`commands_for`), `desktop/analize.py` (`Kuke.kraj`)
- Test: `tests/test_player.py`, `tests/test_jobs.py`, `tests/test_analize.py`

**Interfaces:**
- Consumes: `KANDIDAT` (`desktop/priprema.py`), `lyrics_only_chart` (`desktop/jobs.py`), `read_chart`, `chart_lines`, `has_chord_rows`, `word_times`.
- Produces:
  - `song_prijedlog(ref: SongRef) -> dict | None` u `desktop/player.py`. Vraća podatke kandidata (`chords`, `lines`, `sections`, `transpose`), kao `review_data` za kandidat, samo kad:
    - nema `ground_truth/<pjesma>.json`;
    - postoje `work/<pjesma>/pregled_kandidat.json` i `akordi.txt` s redovima akorada (priprema ih je stavila iznad riječi);
    - `chart_lines` daje bar jedan stih.
    
    Inače, i kod svake greške čitanja, vraća `None`.
  - `player_data`: nacrt → inače `song_prijedlog` → inače analiza. Za prijedlog `chords_source = "prijedlog"`; `words` i `words_notice` kao za nacrt. Akord dobija `flag` iz kandidata, a `confirmed` je `False`.
  - `dodaci(...)["tekst"]`: `True` kad je admin, trake su gotove, nema `ground_truth` i `akordi.txt` ne postoji ili je samo tekst (`lyrics_only_chart`), a `player_data` nema stihova.
  - Prijedlog prati pravilo startne iz Task 5: kao nacrt, prikazuje se samo kad je `osnova is None or aktivna == osnova`.
  - `KINDS` dobija `"tekst"` (admin).
  - Posao `tekst` u `commands_for`: isti koraci kao `_priprema` (`rijeci` → `priprema`, s `trake` kad nema vokala). Kad `akordi.txt` nije samo tekst: `ValueError("Pjesma nema zalijepljen tekst bez akorada")`. Korisnički `make_commands` ga nema.
  - `Kuke.kraj` (Task 3): posao `tekst` gotov postavlja `osnova` kao `priprema`.

- [ ] **Step 1: Testovi**

```python
def test_player_prijedlog_kad_nema_nacrta(tmp_path):     # kandidat + akordi.txt s akordima, bez gt → chords_source "prijedlog", lines nisu prazni, chords iz kandidata
def test_player_nacrt_ima_prednost(tmp_path):             # i gt i kandidat → chords_source "ground_truth"
def test_player_prijedlog_samo_tekst_bez_pripreme(tmp_path):  # akordi.txt samo tekst, kandidat ne postoji → chords_source "analiza", lines None
def test_player_prijedlog_pokvaren_kandidat(tmp_path):    # kandidat "{" → ne pada, chords_source "analiza"
def test_dodaci_tekst(tmp_path):                          # bez akordi.txt → True; s gt → False; s prijedlogom → False; trake nisu gotove → False
def test_commands_tekst(tmp_path):                        # akordi.txt samo tekst → [n for n, _ in steps] == ["rijeci", "priprema"]
def test_commands_tekst_odbija_akorde(tmp_path):          # akordi.txt s akordima → ValueError
def test_player_prijedlog_samo_na_startnoj(tmp_path):    # prijedlog postoji, osnova "duboka", aktivna "brza" → chords_source "analiza"
def test_kuke_tekst_postavi_osnovu(tmp_path):             # kind "tekst" gotov, osnova None, aktivna "brza" → osnova "brza"
```

- [ ] **Step 2:** Run `... -m pytest tests/test_player.py tests/test_jobs.py tests/test_analize.py -q` → novi testovi FAIL
- [ ] **Step 3:** Implementacija.
- [ ] **Step 4:** Run cijeli `pytest` → PASS
- [ ] **Step 5: Commit** `tekst: prijedlog u playeru i posao Dodaj tekst`

---

### Task 11: Dodaj tekst, frontend (dugme, prozor, faze, obavještenje); dokumentacija

**Files:**
- Create: `app/src/components/DodajTekst.svelte`
- Modify: `app/src/lib/types.ts`, `app/src/lib/library/view.ts`, `app/src/screens/Player.svelte`, `app/src/components/SongCard.svelte`, `app/src/components/LyricsWindow.svelte`, `CLAUDE.md`
- Test: `app/src/lib/library/view.test.ts`

**Interfaces:**
- Consumes: Task 10. Postojeći `api.reviewPost(id, "tekst", { text })` i `api.startJob(id, "tekst")`.
- Produces:
  - Tipovi: `Job["kind"]` dobija `"tekst"`; `dodaci.tekst?: boolean`; `chords_source` dobija `"prijedlog"`.
  - `<DodajTekst id={string} onclose={() => void} onstarted={(job: Job) => void} />`: modalni prozor (`role="dialog"`, `aria-modal`, fokus na polju, Esc i Otkaži zatvaraju). „Poravnaj s vokalom“ je onemogućeno dok je polje prazno. Redom zove `reviewPost(id, "tekst", { text })`, pa `startJob(id, "tekst")`. Greška servera (npr. 409) ostaje u prozoru kao poruka, polje se ne briše.
  - `view.ts`: naziv faze po vrsti posla. Za posao `tekst`: `rijeci` → „Vremena riječi“, `priprema` → „Akordi iznad riječi“. Ostale vrste kao danas.

UI:
- Player: dugme „Dodaj tekst“ u redu `.dodaci` kad je `data.dodaci.tekst`. Uslov za prikaz reda `.dodaci` uključuje i `tekst`. Po završetku posla player se osvježi kao poslije ostalih dodataka.
- SongCard: za `song.akordi === "nema"` (admin) dugme „Dodaj tekst“ otvara `DodajTekst` umjesto linka „Zalijepi tekst“ u editor. Posao se prati kao i ostali (`onjob` tok biblioteke osvježava kartice).
- LyricsWindow: kad je `data.chords_source === "prijedlog"`, iznad stihova je `.notice` s tekstom obavještenja i linkom „Pregledaj u editoru“ (`href({ name: "editor", id })`), bez „U redu“. Nema ga u Fokusu.

- [ ] **Step 1: Test** (vitest)

```ts
const v = fazeView(job({ kind: "tekst", step: "rijeci", phases: [faza("rijeci", "radi", 60), faza("priprema", "ceka", 10)] }), 1010);
expect(v.faze.map((f) => f.naziv)).toEqual(["Vremena riječi", "Akordi iznad riječi"]);
expect(fazeView(job({ kind: "priprema", phases: [faza("priprema", "radi", 10)] }), 1010).faze[0].naziv).toBe("Priprema pregleda");
```

- [ ] **Step 2:** `npx vitest run` → FAIL
- [ ] **Step 3:** Implementacija (view.ts, tipovi, `DodajTekst.svelte`, Player, SongCard, LyricsWindow).
- [ ] **Step 4:** `npx vitest run` → PASS; `npm run check` → 0; `npm run build` → OK
- [ ] **Step 5:** Ručna provjera na scratch kopiji jedne pjesme bez teksta (nikad Elvisov pravi `work/` ni `training/`):
  - Dodaj tekst → faze na kartici;
  - po završetku tekst teče u playeru, s obavještenjem;
  - „Pregledaj u editoru“ → Spremi nacrt → obavještenje nestaje.
  
  Screenshot u ledger.
- [ ] **Step 6:** CLAUDE.md, u stavci „Tekst u pogledu Uz pjesmu“ (tačka 9): „Dodaj tekst“ u playeru i na kartici (admin); tekst teče iz prijedloga dok se ne spremi nacrt; korisnička verzija kasnije.
- [ ] **Step 7: Commit** `tekst: Dodaj tekst u playeru i na kartici; CLAUDE.md`
