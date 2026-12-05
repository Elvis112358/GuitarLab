# Faza 2: provjereni akordi s vremenima, plan implementacije

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Cilj:** Iz `training/<pjesma>/` (mp3 + `akordi.txt`) napraviti `ground_truth/<pjesma>.json` s vremenom svakog akorda. Vremena daje automatsko poravnanje, a Elvis ih pregleda i potvrdi na lokalnoj stranici, s kucanjem kao rezervom.

**Arhitektura:** `engine/chart.py` čita tekst s akordima. `engine/align.py` poravna redoslijed akorada s chromom po udarcima: lijevo-desni HMM, 12 transpozicija, oznake nesigurnosti i upozorenja. `tools/groundtruth.py` pravi kandidata i sprema ground truth (s arhivom). `tools/pregled.py` je lokalni stdlib HTTP server sa stranicom `tools/pregled.html` za slušanje, pomjeranje, kucanje i potvrdu. `eval.py` mjeri samo pregledane pjesme.

**Tehnologija:** Python 3.11, numpy, librosa, mir_eval, stdlib `http.server`; stranica je čisti HTML/JS, bez frameworka.

**Spec:** `docs/superpowers/specs/2026-12-05-faza2-ground-truth-design.md`

## Globalna ograničenja
- Bez novih zavisnosti (nema PyTorcha, nema web frameworka).
- `training/` ide u `.gitignore`. U `ground_truth/*.json` nikad ne ide tekst pjesme; ground truth se commita.
- Poravnanje mijenja samo vremena; oznake akorada dolaze iz `akordi.txt` (eventualno transponovane cijelom pjesmom).
- Područja van teksta su `X` (ne mjeri se); `N` samo iz `N.C.`.
- Nepoznat akord u `akordi.txt` je uvijek greška s redom i kolonom; ništa se tiho ne preskače.
- `reviewed: true` samo preko „Potvrdi“, kad nijedan označeni akord nije ostao nepotvrđen.
- Svi tekstualni fajlovi (JSON, `akordi.txt`) se čitaju s `utf-8-sig`, pišu s `utf-8`. CLI ispis je UTF-8.
- Poruke korisniku na bosanskom; imena u kodu na engleskom.

## Fokus pregleda
1. **Red teksta koji liči na akorde** („A ja te volim“, „E da“, „Ne“): ostaje tekst. Samo red u kojem je većina tokena akord je red akorda. Ako je većina akord, a neki token nije, to je greška. Test u Tasku 2 (`test_lyric_line_with_chord_words`).
2. **Tekst u drugom tonalitetu od snimka** (kapodaster, pjesmarica transponovala): poravnanje nađe pomak, a ground truth ima oznake kakve se čuju u snimku. Test u Tasku 3 (`test_detects_transposition`).
3. **Snimak sa sviranim uvodom koji tekst ne bilježi:** taj dio je `X`, a prvi akord iz teksta počinje kad stvarno počne. Test u Tasku 3 (`test_unlisted_intro_is_x`).
4. **Naziv pjesme s našim slovima i `akordi.txt` s BOM-om (Notepad, PowerShell):** sve radi, a greške navode fajl. Testovi u Taskovima 2 i 4.
5. **Premotavanje u pregledniku:** Chrome traži audio s `Range` zaglavljem; bez odgovora 206 se ne može skočiti na akord. Test u Tasku 5 (`test_audio_supports_range`).
Dodatno: tekst s više akorada nego što snimak ima udaraca daje jasnu grešku (Task 3).

---

## Struktura fajlova
| Fajl | Odgovornost |
|---|---|
| `engine/evaluate.py` (izmjena) | prošireni rječnik, `X`, preskakanje nepregledanih, `utf-8-sig` |
| `eval.py` (izmjena) | ispis „nepregledano“ |
| `engine/chart.py` | parser `akordi.txt` |
| `engine/chords.py` (izmjena) | izdvojeni `beat_sync`, `chord_scores`, `template_for` |
| `engine/align.py` | poravnanje redoslijeda, transpozicija, oznake, upozorenja |
| `tools/__init__.py`, `tools/groundtruth.py` | kandidat, spremanje, arhiva |
| `tools/pregled.py`, `tools/pregled.html` | server i stranica za pregled |
| `.gitignore`, `README.md`, `CLAUDE.md` | `training/`, uputstvo |

---

### Task 1: Rječnik akorada, `X` i preskakanje nepregledanih u `eval.py`

**Fajlovi:** Modify `engine/evaluate.py`, `eval.py`; Test `tests/test_evaluate.py`

**Interfejsi:**
- Produces:
  - `to_mirex` dodatno: `"Bm7b5"→"B:hdim7"`, `"A7sus4"→"A:sus4(b7)"`, `"Asus"→"A:sus4"`, `"C6/9"→"C:maj6(9)"`, `"Cmaj9"→"C:maj9"`, `"Am9"→"A:min9"`, `"G11"→"G:11"`, `"G13"→"G:13"`, `"X"→"X"`, `"N.C."→"N"`.
  - `is_chord_label(token: str) -> bool` (True ako `to_mirex` uspije).
  - `read_json(path: Path) -> dict`: `utf-8-sig`; greška parsiranja → `ValueError` s putanjom.
  - `is_reviewed(gt: dict) -> bool` (`gt.get("reviewed") is True`).
  - `unreviewed_songs(gt_dir: Path) -> list[str]`; `evaluate_dir` preskače nepregledane.
  - `eval.py` ispod tabele: `Nepregledano (ne računa se): a, b`. Ako nema nijedne pregledane: greška `nema pregledanih pjesama u …`, izlaz 1.

- [ ] **Step 1: testovi koji padaju:**
  - `test_to_mirex_table` proširiti parovima iznad.
  - `test_x_not_scored`: ref `X 0–2, Bm 2–4`, est `C 0–2, Bm 2–4` → `majmin == 1.0`.
  - `test_evaluate_dir_skips_unreviewed(tmp_path)`: dvije pjesme, jedna `reviewed: true`, druga bez ključa; rezultat ima samo prvu + `PROSJEK`; `unreviewed_songs` vraća drugu.
  - `test_read_json_bom(tmp_path)`: fajl s BOM-om se čita; pokvaren JSON → `ValueError` koji sadrži naziv fajla.
- [ ] **Step 2:** `.venv/Scripts/python.exe -m pytest tests/test_evaluate.py -q` → FAIL.
- [ ] **Step 3:** implementirati (proširiti `_QUALITY`; `evaluate_dir` i `load_config` koriste `read_json`).
- [ ] **Step 4:** isti pytest → PASS; zatim cijeli `pytest -q` → PASS (postojeći `test_cli_unicode` mora dobiti `"reviewed": true` u svom ground truth).
- [ ] **Step 5: commit** `git commit -m "eval: prošireni rječnik akorada, X, samo pregledane pjesme"`

### Task 2: Parser `engine/chart.py`

**Fajlovi:** Create `engine/chart.py`, `tests/test_chart.py`

**Interfejsi:**
- Consumes: `is_chord_label`, `to_mirex` (Task 1).
- Produces:
  - `class ChartError(ValueError)`: poruka uvijek sadrži `red N` (1-based) i za akorde `kolona M`.
  - `@dataclass ChartChord: label: str; line: int; col: int; section: int; beats: float | None = None` (`beats` samo za `| … |` taktove).
  - `@dataclass ChartLine: chords: list[tuple[int, str]]; lyric: str | None` (za stranicu; kolona i oznaka).
  - `@dataclass Section: name: str; lines: list[ChartLine]`.
  - `@dataclass Chart: sections: list[Section]; chords: list[ChartChord]` (`chords` je redoslijed za poravnanje, uzastopni isti spojeni, a `beats` se tada sabiraju).
  - `parse_chart(text: str) -> Chart`; `read_chart(path: Path) -> Chart` (`utf-8-sig`; `ChartError` dobija putanju ispred poruke).
- Pravila (iz speca): `[Naziv]` počinje dio, a prije prvog je „Uvod“. Red akorda: svi tokeni su akordi (`N.C.` → `N`). Većina tokena akordi, a ne svi → `ChartError`. Red taktova: počinje i završava s `|`; svaki takt `| A B |` daje `beats = beats_per_bar / broj akorada u taktu`. `Takt: 3/4` postavlja `beats_per_bar` (zadano 4). Red teksta ispod reda akorda je `lyric` tog `ChartLine`. Ostali redovi se zanemaruju. Tekst bez ijednog akorda → `ChartError("nema nijednog akorda")`.

- [ ] **Step 1: testovi koji padaju** (`tests/test_chart.py`):
  - `test_sections_and_sequence`: tekst s `[Strofa 1]` (dva reda akorda, svaki s tekstom ispod) i `[Refren]` → imena dijelova `["Strofa 1","Refren"]`, oznake redom tačne, `line`/`col` prvog akorda tačni.
  - `test_text_before_first_header_is_uvod`.
  - `test_bars`: `| Bm | F# E |` → `Bm(4), F#(2), E(2)`; nakon `Takt: 3/4`, `| Bm |` → `Bm(3)`.
  - `test_merges_repeated_chord`: `Bm` na kraju reda i `Bm` na početku sljedećeg → jedan `Bm`; za taktove `| Bm | Bm |` → jedan `Bm` s `beats == 8`.
  - `test_lyric_line_with_chord_words`: redovi `A ja te volim`, `E da`, `Ne` su tekst, ne akordi.
  - `test_unknown_chord_errors`: `Bm  Fxx  D` → `ChartError` koji sadrži `red 1` i `Fxx`.
  - `test_nc_is_n`: `N.C.` → oznaka `N`.
  - `test_read_chart_bom_unicode(tmp_path)`: `tmp_path/"Još uvek"/akordi.txt` s BOM-om se čita.
  - `test_no_chords_errors`.
- [ ] **Step 2:** pytest → FAIL. **Step 3:** implementirati. **Step 4:** pytest → PASS.
- [ ] **Step 5: commit** `git commit -m "engine.chart: čitanje teksta s akordima"`

### Task 3: Poravnanje `engine/align.py`

**Fajlovi:** Modify `engine/chords.py`; Create `engine/align.py`, `tests/test_align.py`; Modify `tests/synth.py` (opcioni prefiks i transpozicija)

**Interfejsi:**
- Consumes: `Chart`, `ChartChord` (Task 2); `Beats`, `compute_chroma` (faza 1).
- Produces u `engine/chords.py` (`recognize_chords` ih koristi, izlaz isti kao prije):
  - `beat_sync(chroma, bass_chroma, beats: Beats, duration: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]` (C, B, times; `len(times) == C.shape[1] + 1`).
  - `template_for(label: str, p: ChordParams) -> tuple[np.ndarray, int]` (normirani šablon iz `mir_eval.chord.encode(to_mirex(label))` + `root_boost`; korijen).
  - `chord_scores(C, B, templates: np.ndarray, roots: np.ndarray, p: ChordParams) -> np.ndarray` (skor šablona + `bass_weight`).
- Produces u `engine/align.py`:
  - `transpose_label(label: str, semis: int) -> str` (korijen i bas pomjereni, povisilice kao `NAMES`, kvalitet isti; `N`/`X` ostaju).
  - `@dataclass AlignResult: chords: list[dict]` (`{"c","s","e","flag": bool, "src": int}`, `src` = indeks u `chart.chords` ili -1 za `X`); `sections: list[dict]` (`{"name","s","e"}`); `transpose: int` (−5..+6, pomak snimka u odnosu na tekst); `score_margin: float`; `warnings: list[str]`.
  - `align_chart(chart: Chart, C: np.ndarray, B: np.ndarray, times: np.ndarray, p: ChordParams) -> AlignResult`.
- Algoritam (odluke builderu: prag oznake, konstanta za `X`):
  - Stanja: `X_start`, akordi iz `chart.chords` redom, `X_end`. Prelazi samo „ostani“ ili „sljedeće“ (s `X_start` se smije preći u prvi akord; iz zadnjeg u `X_end`). Svako stanje traje bar jednu dobu, osim `X_start` i `X_end` (mogu trajati 0). Log-domen DP, O(T·K).
  - Emisija akorda: `chord_scores` za transponovanu oznaku; `N` i `X` imaju konstantni skor (npr. 20. percentil skorova akorada te pjesme).
  - 12 pomaka; bira se najbolji ukupni skor; `score_margin` = najbolji − drugi najbolji.
  - `flag`: segmenti čija je prosječna razlika (dodijeljeni − najbolji od 36 dur/mol/7 šablona) u donjih 10 % pjesme ili ispod 0.
  - Upozorenja: `"Moguće neslaganje teksta i snimka od m:ss"` (klizni prozor od 8 doba s prosjekom znatno ispod medijana pjesme); `"Instrumental u redu N: tekst kaže X doba, u snimku Y"` (razlika > 50 %).
  - Više akorada iz teksta nego doba → `ValueError("Tekst ima više akorada (K) nego snimak udaraca (T)")`.
  - Dijelovi: `s` prvog i `e` zadnjeg akorda tog dijela.

- [ ] **Step 1:** proširiti `make_stems(..., intro_seconds: float = 0.0)` (tišina u `other`/`bass`/`vocals` na početku, ali klikovi bubnjeva ostaju; tačni akordi pomjereni) i dodati `chart_text(transpose: int = 0) -> str` u `tests/synth.py` (dva dijela s progresijom `Bm F# E D`).
- [ ] **Step 2: testovi koji padaju** (`tests/test_align.py`):
  - `test_recognize_chords_unchanged(synth_stems, golden)`: nakon refaktora `recognize_chords` i dalje == golden (ponovo koristi postojeći test; ovdje samo uvoz `beat_sync` radi).
  - `test_aligns_synth`: `align_chart(parse_chart(chart_text()), …)` → oznake bez `X` == oznake iz `truth`; svaka granica unutar 0,3 s od tačne; `transpose == 0`.
  - `test_detects_transposition`: `chart_text(transpose=-2)` (tekst 2 polutona niže) → `transpose == 2`, a oznake su iste kao `truth` (Bm, F#, E, D).
  - `test_unlisted_intro_is_x`: `make_stems(intro_seconds=4)` → prvi segment je `X` i završava između 3,5 i 4,5 s.
  - `test_too_many_chords_errors`: tekst s 1000 akorada → `ValueError` koji sadrži `više akorada`.
  - `test_transpose_label`: `("Bm",2)→"C#m"`, `("E/G#",1)→"F/A"`, `("Hm7",1)→"Cm7"`, `("X",3)→"X"`.
- [ ] **Step 3:** pytest → FAIL. **Step 4:** implementirati. **Step 5:** `pytest -q` (cijeli) → PASS.
- [ ] **Step 6: commit** `git commit -m "engine.align: poravnanje teksta s akordima sa snimkom"`

### Task 4: Kandidat i spremanje `tools/groundtruth.py`

**Fajlovi:** Create `tools/__init__.py`, `tools/groundtruth.py`, `tests/test_groundtruth.py`

**Interfejsi:**
- Consumes: `read_chart` (Task 2), `align_chart`, `beat_sync` (Task 3), `analyze_song`, `load_stems`, `track_beats`, `compute_chroma` (faza 1), `read_json` (Task 1).
- Produces:
  - `@dataclass Paths: training: Path; work: Path; gt: Path` + `song_paths(song: str, p: Paths) -> tuple[Path, Path, Path]` (audio: prvi `audio.mp3`/`audio.wav`/bilo koji `.mp3`/`.wav` u `training/<pjesma>/`; `akordi.txt`; `ground_truth/<pjesma>.json`). Nedostaje audio ili `akordi.txt` → `FileNotFoundError` s putanjom.
  - `build_candidate(song: str, p: Paths, cfg: AnalysisConfig) -> dict`: `{"song", "source": "tekst", "transpose", "reviewed": False, "chords": [{"c","s","e","flag","confirmed": False}], "sections", "beat_grid", "align": {"score_margin","flagged"}, "warnings", "lines"}`. `lines` (tekst za stranicu) se nikad ne sprema. Ako `work/<pjesma>/stems` ne postoji, prvo `analyze_song`.
  - `load_draft(song: str, p: Paths) -> dict | None`: postojeći ground truth kao početno stanje za stranicu (`chords` s `flag`/`confirmed` iz `pending`).
  - `save_ground_truth(data: dict, p: Paths, *, confirm: bool) -> Path`: upisuje samo `song, source, transpose, reviewed, chords(c,s,e), sections, beat_grid, align`, i za nacrt `pending` (indeksi označenih, nepotvrđenih). `confirm=True` uz bilo koji `flag and not confirmed` → `ValueError("Ostalo je N nepotvrđenih akorada")`. Postojeći fajl se prvo kopira u `ground_truth/.arhiva/<pjesma>-<YYYYmmdd-HHMMSS>.json`.

- [ ] **Step 1: testovi koji padaju** (sintetička pjesma u `tmp_path/training/Još uvek/` s `audio.wav` = zbir traka i `akordi.txt` = `chart_text()`):
  - `test_build_candidate`: `reviewed is False`, `transpose == 0`, akordi bez `X` == `truth` oznake, `lines` nije prazan, `beat_grid` nije prazan.
  - `test_save_never_writes_lyrics`: nakon `save_ground_truth(..., confirm=False)` fajl nema ključ `lines` niti ijednu riječ iz teksta.
  - `test_confirm_requires_all_flags`: jedan akord `flag=True, confirmed=False` → `ValueError` sa „1 nepotvrđen“; kad je `confirmed=True` → `reviewed: true` u fajlu.
  - `test_archive_on_overwrite`: drugo spremanje ostavi tačno jedan fajl u `.arhiva/`.
  - `test_missing_chart_errors`: bez `akordi.txt` → `FileNotFoundError` s `akordi.txt`.
- [ ] **Step 2:** FAIL. **Step 3:** implementirati. **Step 4:** PASS (+ cijeli `pytest -q`).
- [ ] **Step 5: commit** `git commit -m "tools.groundtruth: kandidat iz poravnanja i spremanje s arhivom"`

### Task 5: Server i stranica za pregled

**Fajlovi:** Create `tools/pregled.py`, `tools/pregled.html`, `tests/test_pregled.py`

**Interfejsi:**
- Consumes: sve iz Taska 4.
- Produces:
  - `make_server(song: str, p: Paths, cfg: AnalysisConfig, port: int = 0) -> ThreadingHTTPServer` (127.0.0.1). Rute:
    - `GET /` → `pregled.html`.
    - `GET /audio` → audio fajl; podržava `Range: bytes=a-b` (206 + `Content-Range`), inače 200.
    - `GET /api/song` → `load_draft` ako postoji, inače `build_candidate` (keš u memoriji servera).
    - `POST /api/realign` → ponovo čita `akordi.txt` i poravnava; greška u tekstu → 400 `{"error": "..."}`.
    - `POST /api/save` tijelo `{"data": …, "confirm": bool}` → `save_ground_truth`; `ValueError` → 400 `{"error": …}`; uspjeh → `{"path": …, "reviewed": …}`.
  - CLI: `python -m tools.pregled "<pjesma>" [--training training] [--work work] [--gt ground_truth] [--config cfg.json] [--no-browser]`; ispiše URL i otvori ga (`webbrowser.open`).
- Stranica `tools/pregled.html` (stil kao dizajn: podloga #121819, paneli #1B2527, tekst #F2EADB, akcent #FF8A3D, cijan #4FC3D9; fontovi Big Shoulders / Instrument Sans s rezervom `system-ui`):
  - zaglavlje: naziv, `transpose` („akordi u tekstu su N polutonova niže/više od snimka“), upozorenja, brojač „Ostalo za provjeru: N“;
  - traka dijelova i traka akorada na vremenskoj osi s mrežom `beat_grid`; trenutni akord istaknut dok svira; označeni akordi s isprekidanim okvirom i „?“; ispod stih trenutnog dijela iz `lines`;
  - kontrole: play/pauza (razmaknica kad nije kucanje), brzina 50/75/100 %, klik na akord = skok i izbor;
  - izabrana granica: ←/→ jedna doba, Shift+←/→ četvrtina dobe; Enter ili dugme „Potvrdi akord“ postavlja `confirmed`; „Sljedeći označeni“ skače na idući;
  - mreža: dugmad ×2 i ÷2 (umetne polovine / izbaci svaki drugi udarac);
  - „Kucaj od ovdje“: dok je uključeno, razmaknica postavlja početak sljedećeg akorda na najbliži udarac (ili na samo vrijeme pritiska ako je udarac dalje od četvrtine dobe); Esc izlazi;
  - „Učitaj tekst ponovo“ (`/api/realign`), „Spremi nacrt“, „Potvrdi pjesmu“ (isključeno dok ima nepotvrđenih, s brojem);
  - greške servera se prikažu u traci na vrhu, ne u `alert`.

- [ ] **Step 1: testovi koji padaju** (`tests/test_pregled.py`, server u niti na portu 0, sintetička pjesma kao u Tasku 4, `urllib.request`):
  - `test_get_song`: `/api/song` → 200, JSON s `chords` i `lines`.
  - `test_audio_supports_range`: `Range: bytes=0-99` → 206, tačno 100 bajta, `Content-Range` počinje s `bytes 0-99/`.
  - `test_save_draft_then_confirm`: POST nacrta → 200 i `reviewed: false`; POST `confirm` s nepotvrđenim → 400 s „nepotvrđen“; sa svim potvrđenim → 200 i `reviewed: true`.
  - `test_realign_bad_chart`: pokvaren `akordi.txt` → 400 i `error` sadrži `red`.
  - `test_index_served`: `GET /` → 200 i `<title>` sadrži `Pregled`.
- [ ] **Step 2:** FAIL. **Step 3:** implementirati server i stranicu. **Step 4:** PASS (+ cijeli `pytest -q`).
- [ ] **Step 5: provjera stranice u pregledniku** (built-in browser): `python -m tools.pregled "<sintetička pjesma>" --no-browser --training <tmp>`, otvoriti URL. Provjeriti: konzola bez grešaka; play pomjera istaknuti akord; ← pomjera izabranu granicu za jednu dobu; kucanje postavlja granice; „Potvrdi pjesmu“ je isključeno dok ima označenih; nakon potvrde fajl ima `reviewed: true`. Screenshot.
- [ ] **Step 6: commit** `git commit -m "tools.pregled: stranica za pregled, pomjeranje i kucanje akorada"`

### Task 6: Dokumentacija i provjera na pravoj pjesmi

**Fajlovi:** Modify `.gitignore` (`training/`, `ground_truth/.arhiva/`), `README.md` (odjeljak „Provjereni akordi“: struktura `training/`, format `akordi.txt` s primjerom, `python -m tools.pregled`, `eval.py`), `CLAUDE.md` (kratko: faza 2 gotova, alati i pravila: `X`, `reviewed`, bez teksta u ground truth)

- [ ] **Step 1:** izmjene dokumentacije i `.gitignore`.
- [ ] **Step 2:** Elvis stavi pravu pjesmu u `training/Još uvek seća me sve na tebe/` (mp3 + svoj `akordi.txt`) i pokrene `.venv\Scripts\python -m tools.pregled "Još uvek seća me sve na tebe"`. Očekivano: stranica se otvori, transpozicija i upozorenja imaju smisla, a pregled i potvrda upišu `ground_truth/Još uvek seća me sve na tebe.json`. Ako `akordi.txt` još ne postoji, provjera se radi kad ga Elvis da.
- [ ] **Step 3:** `.venv\Scripts\python eval.py --gt ground_truth --pred work` → tabela s tom pjesmom.
- [ ] **Step 4: commit** `git commit -m "Dokumentacija faze 2: provjereni akordi"`

---

## Provjera na kraju faze
- `pytest -q` zeleno.
- Stranica za pregled provjerena u pregledniku na sintetičkoj pjesmi (Task 5, Step 5).
- Prava pjesma s Elvisovim `akordi.txt` prođe pregled i `eval.py` (Task 6), čim Elvis da tekst.
