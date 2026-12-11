# Tekst uz pjesmu 2B: tekst u pogledu „Uz pjesmu“ — plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** U editoru, pogled „Uz pjesmu“, dobija traku alata za tekst: Poravnaj s vokalom (glavni vokal iz faze 11 C), Uvezi `.lrc`, Zalijepi tekst (nacrt bez stihova), Kucaj uz pjesmu (akordi ili početak stihova) i panel „Stanje teksta“.

**Architecture:** Vremena riječi i dalje čita i piše samo `tools/rijeci.py` (`rijeci.json`), sada s poljem `izvor` po riječi. `desktop/rijeci.py` dobija vremena stihova (kucanje, `.lrc`) i usklađivanje `tekst.txt` sa stihovima nacrta. Poravnanje (`tools/poravnaj_tekst.py`, `.venv-tekst`) postaje posao „rijeci“ i uzima glavni vokal (`stems_model/vocals_lead.wav`) kad postoji. Frontend: čiste funkcije u `app/src/lib/review/` (stanje teksta, kucanje), komponente u `app/src/components/editor/`.

**Tech Stack:** Python 3.11 (FastAPI, pytest), stable-ts u `.venv-tekst`, Svelte 5 + TS (vitest, svelte-check).

**Spec:** `docs/superpowers/specs/2026-12-09-tekst-uz-pjesmu-design.md` (tačka 5b; testovi „Kucanje akorada“ i „Unos teksta“). Granice riječi i vodič (5c) su plan 2C.

## Global Constraints
- Komunikacija i tekst u programu na bosanskom; poruke greške kažu šta uraditi.
- Ne pushati i ne spajati u main; commit po zadatku s `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- U ground truth nikad ne ide tekst pjesme; `rijeci.json` nosi samo brojeve (`line`, `i`, vremena, `p`, `rucno`, `izvor`).
- Vremena riječi čita i piše samo `tools/rijeci.py` (spremi/ucitaj, arhiva, popravka).
- `izvor` po riječi: `"whisper" | "kucanje" | "lrc" | "rucno"`; riječ bez polja je `"whisper"` (stari fajlovi), a `rucno: true` je i `izvor: "rucno"`.
- Ručna vremena (`rucno: true`) preživljavaju ponovno poravnanje istog teksta (plan 2A).
- Model v4 se ne mijenja; Sinan se ne potvrđuje.
- Sve je samo admin (editor je admin); korisnička verzija nema `.venv-tekst`.
- Kucanje: privlačenje na dobu ili pola dobe iz `beat_grid`, zadano uključeno; korak `TAP_LATENCY` kao u Precizno.

## Review Focus
1. Pjesma bez `tekst.txt` (Smak) i pjesma čiji su se stihovi u `akordi.txt` promijenili poslije poravnanja: Poravnaj s vokalom mora poravnati trenutne stihove, a vremena riječi koje su ostale iste (i ručna) ne smiju nestati.
2. `.lrc` s redovima koji se ne poklapaju sa stihovima (drugi zapis, prazni redovi, metapodaci `[ar:]`, više vremena u redu): samo poklopljeni stihovi dobijaju vrijeme, a korisnik vidi koliko.
3. Kucanje akorada iza kraja pjesme, Backspace na prvom udarcu, broj palete veći od broja akorada: ništa se ne pokvari, poruka kaže šta je bilo.
4. Kucanje početka stiha ranije od kraja prethodnog stiha ili u stihu koji ima vremena iz Whispera: vremena tog stiha se zamijene, susjedni stihovi ostaju, nikad preklapanje.
5. Zalijepi tekst u nacrt koji već ima stihove: odbije se (ne briše postojeći tekst ni akorde).

---

### Task 1: `izvor` po riječi, vremena stihova i usklađivanje `tekst.txt`

**Files:** Modify `tools/rijeci.py`, `desktop/rijeci.py`, `tools/poravnaj_tekst.py` (samo `izvor` u izlazu); Test `tests/test_rijeci_arhiva.py` (ili postojeći test za `tools/rijeci.py`), `tests/desktop/test_rijeci.py`.

**Interfaces — Produces:**
- `tools/rijeci.IZVORI = ("whisper", "kucanje", "lrc", "rucno")`; `_ok` odbija `izvor` van te liste.
- `desktop/rijeci.word_times(...)` vraća po riječi `{s, e, p, izvor}` (`izvor` iz fajla; bez polja `"whisper"`, `rucno: true` → `"rucno"`).
- `desktop/rijeci.sync_lyrics(chart_dir, work_dir, lines) -> bool`: `tekst.txt` = stihovi nacrta (redovi s `lyric`, redom, nazivi dijelova kao `[Naziv]`); ako se razlikuje od postojećeg, upiše ga i prenese vremena riječi koje su ostale iste (isto spajanje kao `word_times`) u `rijeci.json` s novim `tekst_sha`; vraća da li je nešto promijenjeno.
- `desktop/rijeci.set_line_start(chart_dir, work_dir, lines, si, li, s: float | None, izvor: str)`: stih (si, li) dobija samo vrijeme prve riječi (`s`, `e` = s + (do početka sljedećeg stiha s vremenom ili s+4) / broj riječi, `p` 1.0, `izvor`), ostala vremena tog stiha se brišu (riječi se procjenjuju); `s=None` briše vremena stiha. Odbija `s` prije početka prethodnog stiha ili poslije početka sljedećeg (ValueError „Početak stiha ne može preći susjedni stih“). Prije upisa zove `sync_lyrics`.

- [ ] Testovi (RED): `izvor` nepoznat → `los_unosi`; `word_times` vraća `izvor` (stari fajl → `"whisper"`, rucno → `"rucno"`); `sync_lyrics` bez `tekst.txt` piše ga; poslije izmjene jednog stiha vremena ostalih riječi ostaju pod novim `tekst_sha`; `set_line_start` upisuje jednu riječ s `izvor: "kucanje"`, briše ostala vremena stiha, odbija prelazak susjeda, `None` briše.
- [ ] Implementacija; `poravnaj_tekst.align_song` piše `izvor: "whisper"`.
- [ ] `pytest tests/test_rijeci*.py tests/desktop/test_rijeci.py tests/test_poravnaj_tekst.py` → PASS. Commit „uz pjesmu: izvor vremena riječi i vremena stihova“.

### Task 2: Poravnaj s vokalom (posao „rijeci“, glavni vokal)

**Files:** Modify `tools/poravnaj_tekst.py`, `desktop/jobs.py`, `desktop/review.py`; Test `tests/test_poravnaj_tekst.py`, `tests/desktop/test_jobs.py`, `tests/desktop/test_review.py`.

**Interfaces:**
- `poravnaj_tekst`: ulaz je `akordi.txt` kad je samo tekst (tok 11A), inače `tekst.txt`; `--ponovo` računa i kad je fajl aktuelan; `vocal_path(work, glavni=True)` vraća `vocals_lead.wav` iz `stems_model` kad postoji, inače `vocals.wav`; izlaz `"vokal_traka": "glavni" | "cijeli"`.
- `jobs.KINDS` + `"rijeci"` (traka „teski“); `commands_for("rijeci")` = `[("rijeci", [.venv-tekst python, -m tools.poravnaj_tekst, …, --ponovo, --progress])]`; korisnička verzija: ValueError „Poravnanje teksta nije dio korisničke verzije“.
- Ruta `POST review/tekst/pripremi {data}` → `sync_lyrics`; odgovor `{"words", "words_notice", "tekst": "promijenjen" | "isti"}`. Nacrt bez stihova → 400 „Pjesma nema teksta: prvo Zalijepi tekst“.

- [ ] Testovi (RED): `vocal_path` bira glavni kad ga ima; `--ponovo` računa iako je aktuelno (lažni `align_song`); ulaz iz `tekst.txt` kad `akordi.txt` ima akorde; `commands_for("rijeci")`; ruta `tekst/pripremi` piše `tekst.txt` (Smak-slučaj) i odbija nacrt bez stihova.
- [ ] Implementacija; `pytest` za te fajlove → PASS. Commit „uz pjesmu: Poravnaj s vokalom kao posao, glavni vokal“.

### Task 3: `.lrc`

**Files:** Create `tools/lrc.py`; Modify `desktop/review.py`; Test `tests/test_lrc.py`, `tests/desktop/test_review.py`.

**Interfaces:**
- `parse_lrc(text) -> list[tuple[float, str]]`: redovi `[mm:ss.xx]tekst` (i više vremena u redu: svako vrijeme isti tekst), metapodaci (`[ar:…]`, `[ti:…]`, `[offset:±ms]` primijenjen) i prazni tekstovi se preskaču; sortirano po vremenu. Ništa ispravno → ValueError „Ovo nije .lrc: nema redova s vremenom [mm:ss]“.
- `match_lines(lrc, lyric_lines) -> list[tuple[int, float]]`: (redni broj stiha, vrijeme) po normalizovanom tekstu (`norm_word`), redom (SequenceMatcher), samo poklopljeni.
- Ruta `POST review/tekst/lrc {data, text}` → `set_line_start(..., izvor="lrc")` za poklopljene stihove (redom, preskače one koji bi prešli susjeda); odgovor `{"words", "words_notice", "lrc": {"poklopljeno": n, "stihova": m}}`.

- [ ] Testovi (RED): parse (dva vremena u redu, offset, metapodaci, nevažeće); match (drugi zapis velikim slovima i interpunkcija, višak redova); ruta upisuje `izvor: "lrc"` i vraća brojeve.
- [ ] Implementacija → PASS. Commit „uz pjesmu: uvoz .lrc“.

### Task 4: Zalijepi tekst u nacrt bez stihova

**Files:** Modify `desktop/review.py`, `tools/groundtruth.py` (funkcija za akorde nacrta iznad riječi); Test `tests/desktop/test_review.py`, `tests/test_groundtruth.py`.

**Interfaces:**
- `tools.groundtruth.place_draft_chords(song, p, data) -> str`: kao `chords_from_lyrics`, ali akordi su iz nacrta (`data["chords"]` bez X, u tonalitetu teksta: `transpose_label(c, -transpose)`), riječi iz `rijeci.json` za `tekst.txt`; vraća novi `akordi.txt` (`place_chords`), provjeren `parse_chart`.
- Ruta `POST review/tekst/zalijepi {data, text}`: nacrt mora biti bez stihova (inače 400 „Pjesma već ima tekst: riječi ispravljaš klikom, a vremena Kucaj uz pjesmu ili Poravnaj s vokalom“); piše `tekst.txt`; ako je `text` `.lrc` (parse_lrc uspije) — stihovi iz njega, vremena prvih riječi (`izvor: "lrc"`), pa odmah akordi nacrta iznad riječi i `apply_chart_text`; inače vraća `{"tekst": "ceka_poravnanje"}` (frontend pokreće posao „rijeci“, pa zove `tekst/akordi`).
- Ruta `POST review/tekst/akordi {data}` → `place_draft_chords` + `apply_chart_text` (stari `akordi.txt` u arhivu).

- [ ] Testovi (RED): odbija nacrt sa stihovima; običan tekst piše `tekst.txt` i vraća `ceka_poravnanje`; `.lrc` daje `akordi.txt` sa stihovima i akordima iznad riječi; `tekst/akordi` s lažnim `rijeci.json` stavlja akorde nacrta iznad riječi koja se pjeva.
- [ ] Implementacija → PASS. Commit „uz pjesmu: zalijepi tekst u nacrt bez stihova“.

### Task 5: Stanje teksta (podaci i panel)

**Files:** Modify `app/src/lib/types.ts` (`Word.izvor?`), `app/src/lib/player/lyrics.ts` (`TimedWord.izvor`), `app/src/lib/review/uzpjesmu.ts`, `app/src/components/editor/UzStrana.svelte`; Test `app/src/lib/review/uzpjesmu.test.ts`.

**Interfaces:**
- `lineState(line: TimedLine): "poravnato" | "provjeri" | "kucnuto" | "ceka" | null` (null za taktove): `ceka` = nijedna riječ s pravim vremenom; `kucnuto` = neka riječ `izvor` kucanje/lrc; `provjeri` = neka riječ `low`; inače `poravnato`.
- `textSummary(lines): Record<stanje, number>` i `nextToCheck(lines, from): number | null` (sljedeći stih „provjeri“ ili „ceka“ iza `from`, kružno).
- Panel „Stanje teksta“ u UzStrana: četiri broja (Poravnato, ? Provjeri, Iz kucanja, Čeka), „Sljedeći za provjeru“ (skok na stih), i koji vokal je korišten kad je poznat.

- [ ] Testovi (RED) za `lineState`, `textSummary`, `nextToCheck`.
- [ ] Implementacija; `npx vitest run`, `npm run check` → zeleno. Commit „uz pjesmu: stanje teksta“.

### Task 6: Traka alata: Poravnaj s vokalom, Uvezi .lrc, Zalijepi tekst

**Files:** Modify `app/src/lib/api.ts` (ako treba tip posla), `app/src/lib/types.ts` (`Job["kind"]` + `"rijeci"`), `app/src/components/editor/UzPjesmu.svelte` ili nova `UzAlati.svelte`, `app/src/screens/Editor.svelte`.

- [ ] Traka iznad teksta: **Poravnaj s vokalom** (`tekst/pripremi` → posao „rijeci“ s napretkom „Vremena riječi 40 %“ → ponovo učitaj nacrt; poruka „N riječi ima vrijeme, M za provjeru“), **Uvezi .lrc** (file input `.lrc,.txt` → `tekst/lrc` → poruka „Poklopljeno n od m stihova“), **Kucaj uz pjesmu** (Task 7), **Zalijepi tekst** samo kad nacrt nema stihova (polje kao u pripremi; `tekst/zalijepi`; za `ceka_poravnanje` posao „rijeci“ pa `tekst/akordi`). Svaki alat ima ⓘ (Tip).
- [ ] `npm run check`, `npx vitest run`; provjera uživo na kopiji biblioteke (Bajaga: Poravnaj ako ima `.venv-tekst`, inače samo greška posla; `.lrc` napravljen iz `rijeci.json`; Smak: Poravnaj piše `tekst.txt`). Commit „uz pjesmu: traka alata za tekst“.

### Task 7: Kucaj uz pjesmu

**Files:** Create `app/src/lib/review/kucanje.ts` + test; Create `app/src/components/editor/Kucanje.svelte`; Modify `UzPjesmu.svelte`/`Editor.svelte`.

**Interfaces (`kucanje.ts`):**
- `snapTap(grid: number[], t: number, half: boolean, on: boolean): number` — najbliža doba (ili pola dobe kad `half`), samo kad je `on`.
- `palette(chords: Chord[]): string[]` — oznake akorada pjesme redom prvog javljanja, bez X i N, najviše 7.
- `tapChord(chords, k, t): boolean` (pushBoundary + `confirmed`), `undoTap(chords, tap)` vraća staro vrijeme i potvrdu.
- `firstChordOfLine(line: TimedLine): number | null`.

UI: prekidač „Šta kucaš: Akordi | Početak stihova“ (zadano Akordi); sljedeći akord narandžasti okvir, kucnuti kvačica; razmaknica / veliko dugme „Razmaknica: F# počinje sada“; brojevi 1–7 = akord iz palete počinje sada (oznaka ide rutom `chord`, pa vrijeme); „Poravnaj na dobu“ (zadano uključeno) i „i pola dobe“; Backspace poništava zadnji udarac (vrijeme; oznaka se vraća rutom `chord`); poruka „E7 kucnut, pomjeren +0,07 s na dobu“; klik na stih = kucanje od prvog akorda tog stiha; „Završi kucanje“: svaki kucnuti akord s pravim vremenom riječi ide iznad riječi koja se tada pjeva, ako je ta riječ u istom stihu i pomak je dozvoljen (`canMoveTo` + `uz/move`), pa nazad u Uz pjesmu (Spremi nacrt kao i inače). Početak stihova: stih koji čeka je istaknut, razmaknica → `rijeci/stih` (`izvor: "kucanje"`), Backspace → `rijeci/stih` s `s: null` za zadnji.
- Ruta `POST review/rijeci/stih {data, sec, li, s}` (Task 1 `set_line_start`).

- [ ] Testovi (RED) za `snapTap`, `palette`, `tapChord`/`undoTap` (kraj pjesme, prvi udarac), `firstChordOfLine`; Python test rute `rijeci/stih`.
- [ ] Implementacija; check, vitest, pytest; uživo na kopiji (kucanje akorada, Backspace, paleta, početak stihova). Commit „uz pjesmu: kucaj uz pjesmu“.

### Task 8: Dokumentacija i završni testovi
- [ ] CLAUDE.md (stavka tekst u pogledu „Uz pjesmu“): 2B urađen, šta radi u jednoj rečenici, glavni vokal iz 11 C; 2C i plan 3 čekaju.
- [ ] Cijeli pytest, vitest, check → zeleno. Commit „docs: tekst uz pjesmu, plan 2B urađen“.
