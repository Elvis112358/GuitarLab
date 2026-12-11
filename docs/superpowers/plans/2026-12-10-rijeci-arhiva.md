# Vremena riječi: arhiva i vraćanje zadnje dobre verzije — plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Loš `rijeci.json` (cijeli fajl ili pojedine riječi) više ne poništava vremena pjesme: program sam vrati zadnju dobru verziju iz arhive, sačuva oštećeni fajl i pokaže poruku u prozoru teksta.

**Architecture:** Nov modul `tools/rijeci.py` (samo standardna biblioteka) je jedino mjesto koje čita i piše `work/<pjesma>/rijeci.json`: provjera unosa, sigurno pisanje, arhiva `work/<pjesma>/.arhiva/rijeci/`, popravka pri čitanju i poruka u `poruka.json`. Poravnanje, „Pripremi pregled“ i player čitaju/pišu preko njega; player šalje poruku kao `words_notice`, a `LyricsWindow.svelte` je prikazuje s „U redu“.

**Tech Stack:** Python 3.11 (pytest), FastAPI (`desktop/server.py`), Svelte 5 + TypeScript (vitest, svelte-check).

**Spec:** `docs/superpowers/specs/2026-12-10-rijeci-arhiva-design.md` (mockup: ploča `PorukaRijeci.dc.html` na platnu, red „Tekst u pogledu Uz pjesmu“).

## Global Constraints

- `tools/rijeci.py` koristi samo standardnu biblioteku (radi i u `.venv-tekst`) i ne uvozi ništa iz `desktop/`.
- Niko osim `tools/rijeci.py` ne čita ni ne piše `rijeci.json` direktno.
- Arhiva: `work/<pjesma>/.arhiva/rijeci/`; dobre verzije `rijeci-GGGGMMDD-HHMMSS.json`, čuva se zadnjih **5**; oštećeni `ostecen-GGGGMMDD-HHMMSS.json` se **nikad** ne brišu automatski.
- Ispravna riječ: `line`, `i` cijeli brojevi ≥ 0; `s`, `e` konačni brojevi, `0 ≤ s ≤ e`; `p` broj u [0, 1]; opciono `rucno` je bool; `bool` se ne prihvata kao broj; par `(line, i)` se ne ponavlja (drugi i svaki sljedeći je neispravan).
- Fajl oštećen u cjelini: nije čitljiv JSON, nije objekat, `tekst_sha` nije tekst ili `words` nije lista.
- Vraća se samo arhivska verzija s istim `tekst_sha`; `tekst_sha` različit od trenutnog teksta nije oštećenje (bez popravke i bez poruke).
- Neispravni podaci se nikad ne pišu (`spremi` odbije s greškom).
- Tekstovi poruka doslovno sa platna (vidi Task 4). Neutralne boje (#1B2527, #2F4044, krem tekst, prigušena ikona); nikad narandžasto. U Fokusu se poruka ne prikazuje.
- Poruka u editoru (pogled „Uz pjesmu“) dolazi s planom 2: tog pogleda još nema, a `LyricsWindow` s `notice` je spreman za njega.
- Model v4 se ne mijenja; Sinan ne ulazi u učenje ni mjerenje; nikad push ni spajanje u `main`; commit po zadatku s `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. Dva spremanja u istoj sekundi: ime arhive se ne smije pregaziti (drugo dobija sufiks `-2`, `-3`…).
2. JSON s `NaN`/`Infinity` (Python `json.loads` ih prima) i `true` umjesto broja: riječ je neispravna, ne „ispravna nula/jedinica“.
3. Arhiva se ne može pisati (folder zaključan, disk pun): player ne smije pasti; `word_times` vrati `None` kao danas.
4. Poruka zatvorena s „U redu“ ne vraća se pri ponovnom otvaranju iste pjesme (nova popravka smije napraviti novu).
5. Poravnanje pokrenuto preko oštećenog `rijeci.json`: oštećeni fajl mora završiti u arhivi kao `ostecen-…`, ne pregažen.

---

### Task 1: `tools/rijeci.py` — provjera, sigurno pisanje i arhiva

**Files:**
- Create: `tools/rijeci.py`
- Test: `tests/test_rijeci_arhiva.py`

**Interfaces:**
- Produces:
  - `RIJECI = "rijeci.json"`, `ARHIVA = Path(".arhiva") / "rijeci"`, `ZADRZI = 5`
  - `class NeispravnaVremena(ValueError)`
  - `los_unosi(words: list) -> list[int]` — indeksi neispravnih riječi (uključujući ponovljen `(line, i)`)
  - `struktura_ok(data: object) -> bool`
  - `spremi(work_dir: Path, data: dict, now: datetime | None = None) -> Path` — vraća putanju `rijeci.json`
  - interno `_stamp(now) -> str` (`GGGGMMDD-HHMMSS`), `_novo_ime(dir, prefix, now) -> Path` (sufiks `-2`… kad ime postoji), `_pisi(path, data)` (tmp + `os.replace` s ponavljanjem kao `desktop/preuzimanje.replace_file`, ali vlastita kopija jer `tools` ne uvozi `desktop`)

- [ ] **Step 1: Write the failing tests**

```python
NOW = datetime(2026, 12, 10, 18, 40, 0)
def good(n=2): return {"tekst_sha": "abc", "model": "medium", "words": [{"line": 0, "i": k, "s": k, "e": k + .5, "p": .9} for k in range(n)]}

def test_los_unosi():  # svaka vrsta greške je jedan indeks
    ws = [ok, {"line": -1,...}, {"line": True,...}, {..."s": float("nan")}, {..."s": 2, "e": 1}, {..."p": 1.5}, {..."rucno": "da"}, ok_dup_of_0, {"i": 0}]
    assert los_unosi(ws) == [1, 2, 3, 4, 5, 6, 7, 8]
def test_struktura_ok(): good() True; "x", [], {"words": []}, {"tekst_sha": 1, "words": []}, {"tekst_sha": "a", "words": {}} False
def test_spremi_pise_i_ne_arhivira_prvi_put(tmp_path): spremi → rijeci.json == good(); (tmp_path/ARHIVA) ne postoji ili je prazna
def test_spremi_arhivira_prethodnu(tmp_path): spremi(good(1), NOW); spremi(good(2), NOW+1min) → arhiva ima tačno rijeci-20261210-184000.json sa good(1)
def test_spremi_bez_duplikata_arhive(tmp_path): isti sadržaj spremljen 3 puta → jedna arhivska verzija
def test_spremi_zadrzi_pet(tmp_path): 7 različitih spremanja → 5 rijeci-*.json u arhivi, najstarije obrisane
def test_spremi_ista_sekunda(tmp_path): 3 različita spremanja s istim now → imena rijeci-…000.json, …000-2.json (nijedno pregaženo)
def test_spremi_odbije_neispravno(tmp_path): stari fajl ostaje bajt po bajt, pytest.raises(NeispravnaVremena)
def test_spremi_preko_ostecenog(tmp_path): rijeci.json = "{pola" → spremi(good()) → ostecen-20261210-184000.json == "{pola", rijeci.json == good(), nema rijeci-* u arhivi
def test_spremi_prekinut(tmp_path, monkeypatch): os.replace baci OSError → stari rijeci.json netaknut, nema .tmp ostatka? (tmp smije ostati; rijeci.json mora biti stari)
```

- [ ] **Step 2: Run to verify they fail**

Run: `.venv\Scripts\python -m pytest tests/test_rijeci_arhiva.py -q`
Expected: FAIL (`ModuleNotFoundError: tools.rijeci`)

- [ ] **Step 3: Implement** `los_unosi`, `struktura_ok`, `spremi` i pomoćne funkcije u `tools/rijeci.py` po Global Constraints. Uporedi „isti kao najnovija arhivska“ po bajtovima. Kad je trenutni fajl neispravan (struktura ili ijedan loš unos), `spremi` ga premjesti u `ostecen-…` umjesto u arhivu dobrih. Piše se s `ensure_ascii=False`.

- [ ] **Step 4: Run to verify they pass** — isto; Expected: PASS

- [ ] **Step 5: Commit** `git add tools/rijeci.py tests/test_rijeci_arhiva.py` — „vremena riječi: provjera unosa, sigurno pisanje i arhiva“

### Task 2: čitanje s popravkom i poruka

**Files:**
- Modify: `tools/rijeci.py`
- Test: `tests/test_rijeci_arhiva.py`

**Interfaces:**
- Consumes: Task 1 (`los_unosi`, `struktura_ok`, `_pisi`, `_novo_ime`, `ARHIVA`).
- Produces:
  - `ucitaj(work_dir: Path, tekst_sha: str, now: datetime | None = None) -> dict | None` — ispravni podaci (poslije popravke) ili `None` kad vremena nema
  - `poruka(work_dir: Path) -> dict | None` — `{"vrsta": "fajl" | "rijeci" | "nema", "verzija": "2026-12-10T18:40:00" | None, "vraceno": int, "procjena": int}`
  - `zatvori_poruku(work_dir: Path) -> None` — briše `ARHIVA/poruka.json`, tiho ako ga nema
  - `PORUKA = "poruka.json"`

Pravila (spec, „Čitanje i popravka“):
- nema `rijeci.json` → `None`, ništa se ne piše;
- ispravan, ili `tekst_sha` ≠ traženi (a struktura ispravna) → podaci kakvi jesu, bez popravke i poruke;
- **fajl** (struktura neispravna): `ostecen-…`; najnovija arhivska verzija ispravne strukture, bez loših unosa i s istim `tekst_sha` ide na mjesto `rijeci.json`; poruka `{"vrsta": "fajl", "verzija": <iz imena arhive>, "vraceno": 0, "procjena": 0}`;
- **rijeci** (struktura ispravna, ista `tekst_sha`, ima loših unosa): `ostecen-…` (cijeli fajl); svaki loš unos zamijeni unos s istim `(line, i)` iz najnovije odgovarajuće arhive ako tamo postoji, inače se izbaci; popravljen fajl preko `_pisi` (bez arhiviranja); poruka `{"vrsta": "rijeci", "verzija": <arhiva ili None>, "vraceno": k, "procjena": m}`; loš unos bez čitljivog `(line, i)` se broji u `procjena`;
- **nema** (fajl oštećen, odgovarajuće arhive nema): `rijeci.json` premješten u `ostecen-…`; `None`; poruka `{"vrsta": "nema", "verzija": None, "vraceno": 0, "procjena": 0}`;
- nova poruka zamijeni staru.

- [ ] **Step 1: Write the failing tests**

```python
def test_ucitaj_ispravan_bez_poruke(tmp_path): == good(); poruka(tmp_path) is None
def test_ucitaj_nema_fajla(tmp_path): is None; arhiva ne postoji
def test_ucitaj_drugi_tekst_bez_popravke(tmp_path): sha "drugi" + loš unos → vraća podatke kakvi jesu, nema ostecen-*, poruka None
def test_ucitaj_ostecen_fajl_vraca_arhivu(tmp_path): spremi(A, NOW); spremi(B, NOW+1h) (A ide u arhivu); rijeci.json="{pola" →
    ucitaj(tmp_path, "abc", NOW+2h) == A; rijeci.json == A; ostecen-20261210-204000.json == "{pola";
    poruka == {"vrsta":"fajl","verzija":"2026-12-10T18:40:00","vraceno":0,"procjena":0}
def test_ucitaj_preskace_arhivu_drugog_teksta(tmp_path): najnovija arhiva ima sha "drugi", starija "abc" → vraća stariju
def test_ucitaj_lose_rijeci(tmp_path): arhiva A (riječi 0,1,2); trenutni: riječ 1 s "s": NaN, riječ 3 (nema u A) s "p": 2 →
    rezultat ima 0,2 iz trenutnog, 1 iz A, bez 3; poruka {"vrsta":"rijeci","verzija":…,"vraceno":1,"procjena":1}; ostecen-* postoji
def test_ucitaj_lose_rijeci_bez_arhive(tmp_path): → loše izbačene; {"vrsta":"rijeci","verzija":None,"vraceno":0,"procjena":n}
def test_ucitaj_nema_dobre_verzije(tmp_path): "{pola", bez arhive → None; rijeci.json ne postoji; ostecen-* == "{pola"; vrsta "nema"
def test_popravka_jednom(tmp_path): poslije popravke drugi ucitaj ne pravi novi ostecen-* i ne mijenja poruku
def test_zatvori_poruku(tmp_path): poslije zatvori_poruku → poruka None; drugi ucitaj (fajl sada ispravan) ne vraća poruku; zatvori bez poruke ne baca
def test_ucitaj_arhiva_ne_moze_pisati(tmp_path, monkeypatch): _novo_ime/_pisi baci OSError → ucitaj baci OSError (pozivaoci ga hvataju, Task 3)
```

- [ ] **Step 2: Run to verify they fail** — `.venv\Scripts\python -m pytest tests/test_rijeci_arhiva.py -q`; Expected: FAIL (`ImportError: cannot import name 'ucitaj'`)
- [ ] **Step 3: Implement** `ucitaj`, `poruka`, `zatvori_poruku`. `verzija` je vrijeme iz imena arhive (`rijeci-GGGGMMDD-HHMMSS[-n].json`) kao ISO bez zone.
- [ ] **Step 4: Run to verify they pass** — Expected: PASS
- [ ] **Step 5: Commit** — „vremena riječi: popravka pri čitanju i poruka“

### Task 3: poravnanje, „Pripremi pregled“ i player preko modula; ruta za „U redu“

**Files:**
- Modify: `tools/poravnaj_tekst.py` (`is_current`, `main`), `tools/groundtruth.py:152-171` (`chords_from_lyrics`, `RIJECI` uvezi iz `tools.rijeci`), `desktop/rijeci.py` (`word_times`), `desktop/player.py:92-105`, `desktop/server.py` (ruta pored `/player`)
- Test: `tests/test_poravnaj_tekst.py`, `tests/test_groundtruth.py` ili `tests/desktop/test_rijeci.py`, `tests/desktop/test_songs.py`

**Interfaces:**
- Consumes: Task 1–2 (`spremi`, `ucitaj`, `poruka`, `zatvori_poruku`, `los_unosi`, `struktura_ok`).
- Produces:
  - `player_data(...)["words_notice"]`: `dict | None` (oblik iz Task 2), `None` bez nacrta
  - `POST /api/songs/{song_id}/rijeci/poruka/zatvori` (tijelo `{}`) → `{"ok": true}`; i u korisničkom i u admin programu

Ponašanje:
- `is_current`: tekući samo kad `struktura_ok`, nema loših unosa, isti `tekst_sha` i `model` (bez popravke, bez poruke).
- `main`: `spremi(out.parent, data)` umjesto `write_text`; `NeispravnaVremena` → `Greška: …`, izlaz 1.
- `chords_from_lyrics`: `ucitaj(work, lyrics_sha(lyrics))`; `None` → isti `FileNotFoundError` kao danas; drugi `tekst_sha` → isti `ValueError` kao danas.
- `word_times`: podaci iz `ucitaj(work_dir, lyrics_sha(lyr))`; `OSError` i dalje → `None`.
- `player_data`: poslije `word_times` → `out["words_notice"] = poruka(ref.work_dir)`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_poravnaj_tekst.py
def test_is_current_ne_prihvata_lose_rijeci(tmp_path): isti sha i model, jedna riječ s "e" < "s" → is_current False
def test_main_cuva_osteceni_fajl(tmp_path, monkeypatch): rijeci.json="{pola"; align_song monkeypatchan da vrati ispravne podatke; vocal_path monkeypatchan → main == 0; ostecen-* == "{pola"; rijeci.json ispravan
def test_main_odbije_neispravan_izlaz(tmp_path, monkeypatch): align_song vrati riječ s NaN → main == 1, "Greška" u stderr, stari rijeci.json netaknut
# tests/desktop/test_rijeci.py
def test_losa_rijec_ne_rusi_ostale(tmp_path): make(); jedna riječ "s": "x" → word_times == SAME osim te riječi (None)
def test_osteceni_fajl_vraca_arhivu(tmp_path): spremi dobru, pa novu; pokvari rijeci.json → word_times == vremena iz arhive
# tests/desktop/test_songs.py
def test_player_words_notice_i_zatvori(lib): nacrt + rijeci.json s jednom lošom riječi → d["words_notice"]["vrsta"] == "rijeci";
    POST …/rijeci/poruka/zatvori → 200 {"ok": True}; ponovni GET player → words_notice is None
def test_player_words_notice_none(lib): postojeći test_player_words_from_rijeci dobija assert d["words_notice"] is None
```

Za `chords_from_lyrics`: test da oštećen fajl bez arhive daje `FileNotFoundError` s „Nema vremena riječi“ (bez Whispera i modela: poziv pukne prije analize traka).

- [ ] **Step 2: Run to verify they fail** — `.venv\Scripts\python -m pytest tests/test_poravnaj_tekst.py tests/test_groundtruth.py tests/desktop/test_rijeci.py tests/desktop/test_songs.py -q`; Expected: FAIL (nove provjere; ruta 404/405)
- [ ] **Step 3: Implement** po „Ponašanje“. Ruta po uzoru na `/api/songs/{song_id}/youtube` (`song(song_id)` daje 404 za nepoznatu pjesmu).
- [ ] **Step 4: Run** — isto, pa cijeli `.venv\Scripts\python -m pytest -q`; Expected: PASS, bez novih padova
- [ ] **Step 5: Commit** — „vremena riječi: poravnanje, pregled i player čitaju preko arhive; ruta za zatvaranje poruke“

### Task 4: poruka u prozoru teksta

**Files:**
- Modify: `app/src/lib/types.ts` (`WordsNotice`, `PlayerData.words_notice?`), `app/src/lib/api.ts` (`closeWordsNotice`), `app/src/components/LyricsWindow.svelte`, `app/src/screens/Player.svelte`
- Create: `app/src/lib/player/poruka.ts`, `app/src/lib/player/poruka.test.ts`

**Interfaces:**
- Consumes: Task 3 (`words_notice`, ruta).
- Produces:
  - `interface WordsNotice { vrsta: "fajl" | "rijeci" | "nema"; verzija: string | null; vraceno: number; procjena: number }`
  - `noticeText(n: WordsNotice): string`, `noticeIcon(n: WordsNotice): "history" | "info"` u `lib/player/poruka.ts`
  - `closeWordsNotice(id: string): Promise<{ ok: boolean }>` u `api.ts`
  - `LyricsWindow` props: dodaju se `notice?: WordsNotice | null` i `onnoticeclose?: () => void`

Tekstovi (datum `D.M. u HH:MM` iz `verzija`, parsiran regexom bez vremenske zone, npr. „10.12. u 18:40“):
- `fajl`: „Vremena riječi su bila oštećena, pa je vraćena verzija od {datum}. Oštećeni fajl je sačuvan u arhivi pjesme.“
- `rijeci`: „Za {n} riječi vremena nisu bila ispravna: {k} je vraćena iz verzije od {datum}, a {m} se procjenjuje iz akorada. Oštećeni fajl je sačuvan u arhivi pjesme.“ — n = k + m; dio s „vraćena“ otpada kad k = 0, dio s „procjenjuje“ kad m = 0 (tada bez „, a“); n = 1 → „Za 1 riječ vrijeme nije bilo ispravno:“; glagol po broju: 1, 21, 31… „je vraćena / se procjenjuje“, 2–4 (osim 12–14) „su vraćene / se procjenjuju“, ostalo „je vraćeno / se procjenjuje“.
- `nema`: „Vremena riječi su oštećena, a starija verzija ne postoji, pa se tekst procjenjuje iz akorada. Oštećeni fajl je sačuvan u arhivi pjesme.“
- Ikona: `fajl` i `rijeci` → `history`, `nema` → `info`.

- [ ] **Step 1: Write the failing tests** (`poruka.test.ts`)

```ts
const v = "2026-12-10T18:40:00";
it("fajl", () => expect(noticeText({ vrsta: "fajl", verzija: v, vraceno: 0, procjena: 0 })).toBe("Vremena riječi su bila oštećena, pa je vraćena verzija od 10.12. u 18:40. Oštećeni fajl je sačuvan u arhivi pjesme."));
it("rijeci 1+1", () => expect(noticeText({ vrsta: "rijeci", verzija: v, vraceno: 1, procjena: 1 })).toBe("Za 2 riječi vremena nisu bila ispravna: 1 je vraćena iz verzije od 10.12. u 18:40, a 1 se procjenjuje iz akorada. Oštećeni fajl je sačuvan u arhivi pjesme."));
it("rijeci samo procjena", () => expect(noticeText({ vrsta: "rijeci", verzija: null, vraceno: 0, procjena: 3 })).toBe("Za 3 riječi vremena nisu bila ispravna: 3 se procjenjuju iz akorada. Oštećeni fajl je sačuvan u arhivi pjesme."));
it("rijeci jedna vraćena", () => expect(noticeText({ vrsta: "rijeci", verzija: v, vraceno: 1, procjena: 0 })).toBe("Za 1 riječ vrijeme nije bilo ispravno: 1 je vraćena iz verzije od 10.12. u 18:40. Oštećeni fajl je sačuvan u arhivi pjesme."));
it("brojevi 5 i 12", () => { /* 5 → „je vraćeno“, 12 → „je vraćeno“, 22 → „su vraćene“ */ });
it("nema", …); it("datum bez nule: 2026-01-05T09:05:00 → 5.1. u 09:05", …); it("ikona", …);
```

- [ ] **Step 2: Run** — `npx vitest run src/lib/player/poruka.test.ts` (u `app/`); Expected: FAIL (modul ne postoji)
- [ ] **Step 3: Implement** `poruka.ts`; zatim prikaz: u `LyricsWindow` ispod reda s „Prati pjesmu“, samo kad `mode !== "fokus"` i `notice`: `role="status"`, ikona (aria-hidden), tekst, dugme „U redu“ (min. visina 40 px) koje zove `onnoticeclose`; stil sa ploče `PorukaRijeci.dc.html` (panel #1B2527 / okvir #2F4044 preko postojećih CSS varijabli teme, krem tekst, prigušena ikona). `Player.svelte`: lokalno `noticeOpen` (iz `data.words_notice`), „U redu“ odmah sakrije poruku i pozove `api.closeWordsNotice(data.id)` (greška se samo upiše u `console.warn`; poruka se tada pojavi pri sljedećem otvaranju). Fokus ne dobija poruku.
- [ ] **Step 4: Run** — `npx vitest run` i `npm run check` (u `app/`); Expected: svi testovi PASS, 0 grešaka i 0 upozorenja
- [ ] **Step 5: Provjera uživo** (ugrađeni preglednik, kopija biblioteke u scratchpadu kao u planu 1): Bajaga s pokvarenom jednom riječi → poruka „Za 1 riječ …“, tekst teče, „U redu“ je skloni, ponovno otvaranje je ne vraća; polovičan `rijeci.json` s arhivom → poruka „fajl“ i sva vremena; bez arhive → poruka „nema“ i procjena. Konzola bez grešaka. Tvoji `training/` i `work/` se ne diraju.
- [ ] **Step 6: Commit** — „vremena riječi: poruka u prozoru teksta s U redu“

### Task 5: dokumentacija

**Files:**
- Modify: `CLAUDE.md` (stavka „Tekst u pogledu Uz pjesmu“ u tački 9)

- [ ] **Step 1:** Dopiši u istu stavku jednu rečenicu: vremena riječi čita i piše samo `tools/rijeci.py` (arhiva `work/<pjesma>/.arhiva/rijeci/`, zadnjih 5 dobrih verzija, oštećeni se čuvaju, poruka u prozoru teksta; spec `docs/superpowers/specs/2026-12-10-rijeci-arhiva-design.md`).
- [ ] **Step 2:** Završni testovi: `.venv\Scripts\python -m pytest -q`, `npx vitest run`, `npm run check`; Expected: sve zeleno.
- [ ] **Step 3: Commit** — „docs: vremena riječi s arhivom“
