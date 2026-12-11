# Tekst uz pjesmu, plan 1: podaci, player i Fokus

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tekst u playeru i Fokusu teče uz pjesmu: trenutni stih, riječ koja se pjeva i akord koji svira su istaknuti, s vremenima riječi iz `rijeci.json` ili procjenom kad ih nema.

**Architecture:** Python (`desktop/rijeci.py`) spaja `work/<pjesma>/rijeci.json` sa stihovima nacrta i šalje `words` paralelno s `lines`. Sva logika vremena (procjena, trenutni stih i riječ, prozor) je čista TS u `app/src/lib/player/lyrics.ts` i testira se vitestom. Jedna komponenta `LyricsWindow.svelte` crta prozor u playeru i u Fokusu; `Tip.svelte` je ⓘ objašnjenje.

**Tech Stack:** Python 3.11 + pytest; Svelte 5 + TypeScript + vitest + svelte-check (`--fail-on-warnings`).

**Spec:** `docs/superpowers/specs/2026-12-09-tekst-uz-pjesmu-design.md` (tačke 1–4 i ⓘ „Prati pjesmu“ iz 5c). Plan 2 (editor, pogled „Uz pjesmu“) i plan 3 (server, web, tablet, mobitel) nisu ovdje.

## Global Constraints

- Model v4 se ne mijenja; ovaj plan ne dira `engine/`.
- Tekst pjesme nikad ne ide u `ground_truth`; `words` nosi samo brojeve (`s`, `e`, `p`).
- Audio nikad ne ide na server; plan ne dira `server/`.
- Boje: otpjevane riječi i riječ koja se pjeva narandžaste `var(--accent)` (#FF8A3D), riječ koja se pjeva je narandžasta pločica s tamnim slovima; buduće riječi krem `var(--text)`. Akordi krem, font `var(--f-head)` (Big Shoulders); trenutni akord je pločica u boji nove varijable `--chord-now` (zadano `var(--text)`, krem), jedna varijabla za player i Fokus. Cijan samo za bas.
- Stilovi stihova: trenutni stih na podlozi panela s okvirom; prošli oko 45 % prozirnosti; sljedeći puni, pa sve blijeđi.
- Nesiguran akord: isprekidani okvir i „?“, neutralna boja (kao `.q` u `Player.svelte`).
- Prozor: `aria-live="off"`; uz `prefers-reduced-motion: reduce` skrol bez animacije.
- Prag `low`: `p < 0.3`.
- Svaki commit završava s `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Testovi: `C:\Code\GuitarLab\.venv\Scripts\python -m pytest` iz korijena worktreeja; u `app/`: `npx vitest run` i `npm run check`.

## Review Focus

1. `tekst.txt` je promijenjen poslije poravnanja (`tekst_sha` u `rijeci.json` se ne slaže): nijedna riječ ne smije dobiti vrijeme tuđeg stiha; cijelo polje `words` je `None`, a prikaz procjenjuje (test u zadatku 1).
2. `data.words` nije paralelan s `data.lines` (kraći, `null` dio, stari podaci): ništa ne puca, nedostajuće se tretira kao „bez vremena“ (test u zadatku 3).
3. Akord nad kasnijom riječi počinje prije pravog vremena ranije riječi (model i Whisper se ne slažu): vremena riječi u stihu ne idu unazad, sidro koje bi išlo unazad se preskače (test u zadatku 3).
4. Stih ima akorde, ali nijedan nije vezan za `data.chords` (akordi izbrisani s trake): stih je `whole`, bez `NaN` (test u zadatku 3).
5. Skok unazad (klik na stih, A–B petlja): trenutni stih i riječ se računaju samo iz vremena, bez stanja (test u zadatku 4).

---

### Task 1: Spajanje `rijeci.json` sa stihovima (`desktop/rijeci.py`)

**Files:**
- Modify: `tools/tekst_pjesme.py` (nova javna `norm_word`), `tools/poravnaj_tekst.py` (`_norm` → `norm_word`)
- Create: `desktop/rijeci.py`
- Test: `tests/desktop/test_rijeci.py`

**Interfaces:**
- Produces: `tools.tekst_pjesme.norm_word(s: str) -> str` (mala slova, samo `\w`; isto što je bio `_norm`).
- Produces: `desktop.rijeci.word_times(chart_dir: Path, work_dir: Path, lines: list[dict] | None) -> list[list[list[dict | None] | None]] | None`. Ulaz `lines` je `player_data["lines"]` (`[{"name", "lines": [{"chords", "lyric"}]}]`). Izlaz je paralelan: po dijelu lista, po redu `None` za `lyric is None`, inače lista dužine `len(lyric.split())` s `{"s", "e", "p"}` (floatovi iz `rijeci.json`) ili `None`.

- [ ] **Step 1: Napiši testove koji padaju** u `tests/desktop/test_rijeci.py`. Pomoćnik piše `chart_dir/tekst.txt` (`tools.groundtruth.TEKST`) i `work_dir/rijeci.json` s `tekst_sha = lyrics_sha(read_lyrics(tekst))` i `words` za svaku riječ (`s = 10*line + i`, `e = s + 0.5`, `p = 0.9`). Tekst: `"[Strofa]\nJa te volim\njako jako\n[Refren]\nOj ti\n"`.
  - `test_isti_tekst`: `lines` = isti stihovi (Strofa: 2 reda, Refren: 1) → `[[[w(0,0), w(0,1), w(0,2)], [w(1,0), w(1,1)]], [[w(2,0), w(2,1)]]]`, gdje je `w(l,i) = {"s": 10*l+i, "e": 10*l+i+0.5, "p": 0.9}`.
  - `test_interpunkcija_i_velika_slova`: stih `"Ja, te VOLIM!"` dobija ista tri vremena kao `"Ja te volim"`.
  - `test_ispravljena_rijec`: `"Ja te volimo"` → `[w(0,0), w(0,1), None]`; ostali stihovi nepromijenjeni.
  - `test_dodan_stih`: novi red `"nova linija"` između 1. i 2. stiha → `[None, None]`, a `"jako jako"` i `"Oj ti"` zadržavaju svoja vremena.
  - `test_obrisan_stih`: bez `"jako jako"` → `"Oj ti"` i dalje dobija `w(2,0), w(2,1)`.
  - `test_instrumentalni_redovi`: red `{"chords": [[0, "D"], [2, "A"]], "lyric": None}` na početku Strofe → `None` na tom mjestu, stihovi poslije njega upareni kao u `test_isti_tekst`; red s `lyric: ""` → `[]`.
  - `test_bez_podataka`: bez `tekst.txt` → `None`; bez `rijeci.json` → `None`; neispravan JSON → `None`; `lines=None` → `None`.
  - `test_drugi_tekst_sha`: `rijeci.json` s drugim `tekst_sha` → `None` (Review Focus 1).

- [ ] **Step 2: Pokreni da padnu.** `C:\Code\GuitarLab\.venv\Scripts\python -m pytest tests/desktop/test_rijeci.py -v` → FAIL (`ModuleNotFoundError: desktop.rijeci`).

- [ ] **Step 3: Implementiraj.** `norm_word` u `tools/tekst_pjesme.py` (stdlib `re`), `tools/poravnaj_tekst.py` je koristi umjesto `_norm`. `word_times`:
  - stihovi `read_lyrics(...).lines`; `rijeci.json` `words` po `(line, i)`; `tekst_sha` mora biti `lyrics_sha` trenutnog teksta;
  - ravna lista stihova iz `lines` (preskoči `lyric is None`), normalizovan stih = `" ".join(norm_word(w) for w in split)`, matcher `difflib.SequenceMatcher(None, a, b, autojunk=False)` nad listama stihova;
  - parovi stihova: blokovi `equal`, i `replace` iste dužine 1 na 1; za svaki par isti matcher nad normalizovanim riječima, vrijeme dobijaju samo riječi iz `equal` blokova;
  - sve greške čitanja (`OSError`, `ValueError`, `KeyError`, `TypeError`) daju `None`.

- [ ] **Step 4: Pokreni testove.** Isti pytest → PASS; i `tests/test_poravnaj_tekst.py` (ako postoji: `ls tests | grep -i tekst`) → PASS.

- [ ] **Step 5: Commit.** `git add tools/tekst_pjesme.py tools/poravnaj_tekst.py desktop/rijeci.py tests/desktop/test_rijeci.py` i `git commit -m "tekst uz pjesmu: vremena riječi iz rijeci.json uz stihove nacrta"`.

### Task 2: `words` u podacima playera

**Files:**
- Modify: `desktop/player.py` (`player_data`)
- Test: `tests/desktop/test_songs.py`

**Interfaces:**
- Consumes: `word_times` iz zadatka 1.
- Produces: `player_data(...)["words"]` uvijek postoji: rezultat `word_times(ref.dir, ref.work_dir, out["lines"])` (`None` kad nema nacrta, teksta ili vremena).

- [ ] **Step 1: Test koji pada** `test_player_words_from_rijeci` u `tests/desktop/test_songs.py`: isti `gt` kao `test_player_with_draft`; `training/SMAK/tekst.txt = "la la\n"`; `resolve(s, f"training:{SMAK}").work_dir / "rijeci.json"` s `tekst_sha` tog teksta i riječima `(0,0, 0.1–0.3, p 0.9)`, `(0,1, 0.5–0.8, p 0.2)`. Assert: `d["words"] == [[[{"s": 0.1, "e": 0.3, "p": 0.9}, {"s": 0.5, "e": 0.8, "p": 0.2}]]]`. Drugi assert u `test_player_with_draft`: `d["words"] is None`; u `test_player_nothing`: `d["words"] is None`.
- [ ] **Step 2: Pokreni da padne.** `...python -m pytest tests/desktop/test_songs.py -v -k "words or with_draft or nothing"` → FAIL (`KeyError: 'words'`).
- [ ] **Step 3: Implementiraj** jedan red u `player_data` poslije `out.update(...)` za nacrt: `out["words"] = word_times(ref.dir, ref.work_dir, out["lines"])`.
- [ ] **Step 4: Pokreni cijeli Python paket testova.** `...python -m pytest -q` → PASS.
- [ ] **Step 5: Commit** `"tekst uz pjesmu: player šalje vremena riječi"`.

### Task 3: Vremenska linija stihova u TS (`timedLines`)

**Files:**
- Modify: `app/src/lib/types.ts`, `app/src/lib/player/lyrics.ts`
- Test: `app/src/lib/player/lyrics.test.ts`

**Interfaces:**
- Consumes: `tokenMap(data)` (ostaje) za vezu reda i akorda.
- Produces (u `types.ts`): `export interface Word { s: number; e: number; p: number }`; `PlayerData.words?: ((Word | null)[] | null)[][] | null`.
- Produces (u `lyrics.ts`):
  ```ts
  export interface TimedWord { text: string; s: number; e: number; low: boolean; est: boolean }
  export interface TimedChord { label: string; chord: number | null; word: number | null; flag: boolean }
  export interface TimedLine {
    sec: number; li: number; name: string; first: boolean; // first: prvi red dijela (natpis dijela iznad)
    bars: boolean;            // instrumentalni red (lyric null ili prazan): akordi kao taktovi
    words: TimedWord[]; chords: TimedChord[];
    s: number; e: number; whole: boolean;
  }
  export function timedLines(data: PlayerData): TimedLine[];
  export function playingChord(data: PlayerData, t: number): number; // indeks u data.chords koji svira, inače −1
  ```
  `TimedChord.chord` je indeks u `data.chords` (iz obrnutog `tokenMap`), `null` kad akord teksta nije vezan; `word` je riječ ispod kolone akorda (riječ koja sadrži kolonu; kolona u razmaku → sljedeća riječ; iza kraja → zadnja riječ; `null` u `bars` redu); `flag` je `data.chords[chord].flag`. `activeToken` i `segments` se brišu u zadatku 6, ne ovdje.

Algoritam procjene (spec tačka 2 i odluke za plan 1):
- sidro riječi je njeno pravo `s` (`data.words`); riječ bez vremena kao sidro uzima `s` vezanog akorda iznad nje; sidro manje od prethodnog sidra u stihu se preskače;
- riječi između dva sidra (indeksi `ia < ib`, vremena `ta`, `tb`): `s = ta + (tb − ta)·(k − ia)/(ib − ia)`;
- prije prvog sidra (`n = ia` riječi): ravnomjerno u `[max(krajPrethodnog, ta − 0.4·n), ta)`, `krajPrethodnog` je `e` prethodnog reda (0 za prvi);
- poslije zadnjeg sidra: ravnomjerno do `kraj = min(s prvog sidra sljedećeg reda, e zadnjeg vezanog akorda reda)` (kad jednog od njih nema, drugi; kad nema ni jednog, `ta + 0.4·preostalih`); riječ s pravim vremenom zadržava svoj `e`, procijenjenoj je `e` = `s` sljedeće riječi ili `kraj`;
- `est` = riječ nema pravo vrijeme; `low` = pravo vrijeme s `p < 0.3`;
- red bez ijednog sidra (i `bars` red bez vezanih akorada) je `whole`: `s` = `e` prethodnog reda (0 za prvi), `e` = `s` sljedećeg reda koji nije `whole` (ili `s + 4` kad ga nema); njegove riječi dobijaju `s`/`e` reda i `est: true`;
- `bars` red s vezanim akordima: `s` = početak prvog, `e` = kraj zadnjeg vezanog akorda;
- red s riječima: `s` = `s` prve riječi, `e` = `e` zadnje.

- [ ] **Step 1: Testovi koji padaju** u `lyrics.test.ts` (`describe("timedLines")`), uz pomoćnik `data(lines, chords, words?)`:
  - `riječi između dva akorda`: `"Ja te volim jako"`, akordi `[[0,"Am"],[12,"C"]]`, Am 10–14, C 14–18 → `s` riječi `[10, 11.333, 12.667, 14]` (`toBeCloseTo`, 3), zadnja `e` 18, `est` sve `true`, red `s` 10, `e` 18.
  - `poslije zadnjeg akorda do kraja akorda`: `"Ja te volim"`, `[[0,"Am"]]`, Am 10–14 → `[10, 11.333, 12.667]`, zadnja `e` 14.
  - `prvi stih pjesme, riječ prije akorda`: `"Oj ti"`, `[[3,"G"]]`, G 2–4 → `"Oj".s` 1.6, `"ti".s` 2; red `s` 1.6.
  - `stih bez akorada je whole`: redovi `"a b"` (A 0–2), `"bez akorda"` (bez akorda), `"c"` (C 5–7) → drugi red `whole`, `s` 2, `e` 5.
  - `djelimična prava vremena`: `"a b c"`, akord D 0.8–3 nad `a`, `words` `[{1,1.4,.9}, null, {2,2.5,.1}]` → `a` `s` 1 `e` 1.4 `est` false; `b` `s` 1.5 `est` true; `c` `low` true.
  - `instrumentalni red`: `lyric: null`, `[[0,"Bm"],[3,"F#"]]`, 20–22, 22–24 → `bars` true, `s` 20, `e` 24, `chords.map(c => c.chord)` = indeksi tih akorada, `words` `[]`; red s `lyric: ""` je također `bars`.
  - `akord nad riječi`: `"Ja te"`, `[[2,"A"],[9,"B"]]` → `word` 1 i 1.
  - `first i naziv dijela`: `first` true samo za prvi red dijela, `name` iz dijela.
  - `words nije paralelan` (Review Focus 2): `words: [null]` za dva dijela, i `words: [[[{...}]]]` kraći od reda → bez izuzetka, nedostajuće riječi `est`.
  - `sidro unazad se preskače` (Review Focus 3): `"a b c"`, `words` `[{5,5.4,.9}, null, null]`, akord nad `b` počinje u 3 → `b.s >= 5`, vremena neopadajuća.
  - `nevezani akordi` (Review Focus 4): red s akordima teksta, ali `data.chords` drugog dijela → `whole`, sva vremena konačna (`Number.isFinite`).
  - `playingChord`: indeks akorda koji svira, −1 prije prvog i poslije zadnjeg.
- [ ] **Step 2: Pokreni da padnu.** U `app/`: `npx vitest run src/lib/player/lyrics.test.ts` → FAIL (`timedLines is not a function`).
- [ ] **Step 3: Implementiraj** tipove i `timedLines`/`playingChord` po algoritmu iznad.
- [ ] **Step 4: Pokreni.** `npx vitest run` → PASS; `npm run check` → 0 grešaka i upozorenja.
- [ ] **Step 5: Commit** `"tekst uz pjesmu: vremena stihova i riječi u playeru, procjena bez rijeci.json"`.

### Task 4: Trenutni stih i riječ, prozor

**Files:**
- Modify: `app/src/lib/player/lyrics.ts`
- Test: `app/src/lib/player/lyrics.test.ts`

**Interfaces:**
- Consumes: `TimedLine` iz zadatka 3.
- Produces:
  ```ts
  export const LEAD = 0.4; // s: sljedeći stih postaje trenutni ovoliko prije početka
  export type WindowMode = "vrat" | "bez_vrata" | "fokus";
  export function windowSize(mode: WindowMode): { before: number; after: number }; // 2/4, 3/7, 1/4
  export function currentLine(lines: TimedLine[], t: number): number;   // zadnji red sa s − LEAD <= t; −1 prije prvog
  export function currentWord(line: TimedLine, t: number): number;      // zadnja riječ sa s <= t; −1 prije prve i za whole
  export function seekTarget(line: TimedLine): number;                  // max(0, line.s − 1)
  export function lineLabel(lines: TimedLine[], i: number): string;     // "Strofa 1, stih 2 od 4"; "" za −1
  export function followTop(tops: number[], cur: number, before: number): number; // tops[max(0, cur − before)], 0 za cur −1 ili prazno
  ```
- [ ] **Step 1: Testovi koji padaju:** redovi `s` 10 i 20 (prvi `e` 14): `currentLine` za `t` 9.5 → −1, 9.7 → 0, 19 (pauza) → 0, 19.6 → 1, pa nazad 12 → 0 (Review Focus 5); `currentWord` prije prve riječi −1, između riječi zadnja započeta, poslije kraja reda zadnja, za `whole` −1; `windowSize` za sva tri načina; `seekTarget` `{s: 0.5}` → 0, `{s: 10}` → 9; `lineLabel` za drugi red dijela od četiri; `followTop([0,40,80,120], 3, 2)` → 40, `(…, 1, 2)` → 0, `(…, -1, 2)` → 0.
- [ ] **Step 2: Pokreni da padnu.** `npx vitest run src/lib/player/lyrics.test.ts` → FAIL.
- [ ] **Step 3: Implementiraj** funkcije iznad.
- [ ] **Step 4: Pokreni** `npx vitest run` i `npm run check` → PASS.
- [ ] **Step 5: Commit** `"tekst uz pjesmu: trenutni stih i riječ, veličina prozora, skok na stih"`.

### Task 5: Komponente `Tip.svelte` i `LyricsWindow.svelte`

**Files:**
- Create: `app/src/components/Tip.svelte`, `app/src/components/LyricsWindow.svelte`
- Modify: `app/src/theme.css` (`--chord-now: var(--text);`)

**Interfaces:**
- Consumes: `timedLines`, `playingChord`, `currentLine`, `currentWord`, `windowSize`, `seekTarget`, `lineLabel`, `followTop`, `WindowMode`.
- Produces:
  - `Tip.svelte` props `{ label: string; text: string }`: dugme s ikonom `info` (Material Symbols, prigušeno), `aria-label="Kako se koristi: {label}"`, `aria-describedby` na karticu (`role="tooltip"`, id iz `$props.id()`); kartica se otvara na `mouseenter`/`focusin`, zatvara na `mouseleave`/`focusout` i `Escape`; krem kartica (`var(--text)` podloga, `var(--bg)` tekst), strelica prema dugmetu, naslov = `label`, pa `text`.
  - `LyricsWindow.svelte` props `{ data: PlayerData; time: number; mode: WindowMode; onseek: (t: number) => void }`.
- Ponašanje `LyricsWindow` (spec tačka 3 i 4):
  - zaglavlje (samo kad `mode !== "fokus"`): natpis `Tekst · {lineLabel}`, desno „Prati pjesmu“ s `<Tip label="Prati pjesmu" text=…>` dok praćenje radi, a dugme „Vrati na trenutni stih“ kad je ugašeno. Tekst objašnjenja uzmi s platna (ekran Player u redu „Tekst uz pjesmu“, čitanje preko `read_artifact`, platno se ne mijenja); ako ga tamo nema: „Prozor sam drži stih koji se pjeva. Kad sam skroluješ, praćenje stane, a „Vrati na trenutni stih“ ga vraća.“
  - skrol kontejner (`tabindex="0"`, `aria-label="Tekst pjesme"`, `aria-live="off"`) visine `before + 1 + after` redova; svi redovi su u DOM-u; praćenje postavlja `scrollTop = followTop(offsetTop redova, cur, before)` (`behavior: "smooth"`, a `"auto"` uz `prefers-reduced-motion: reduce`);
  - `wheel`, `touchstart` i `keydown` na kontejneru gase praćenje; programski skrol ga ne gasi;
  - svaki red je `<button>` koji poziva `onseek(seekTarget(line))` i vraća praćenje;
  - red: natpis dijela verzalom iznad reda s `first`; akordi iznad riječi (`word`), riječi s klasama `sung` (indeks < `currentWord`), `now` (= `currentWord`, pločica), buduće; akord `chord === playingChord` je pločica `--chord-now`; `flag` akord ima isprekidani okvir i „?“; `bars` red je `| Bm | F# |` sa svijetlim taktom koji svira; `whole` trenutni red je istaknut cijeli;
  - klase reda: `cur` (podloga panela, okvir), `past` (opacity .45), budući redovi sve blijeđi (`opacity` 1, .85, .7, … ne ispod .4);
  - veličine: `vrat` riječ 24 px / akord 18 px; `bez_vrata` 28 / 20; `fokus` trenutni stih 46 px, ostali 32 px, akordi 28 px.
- [ ] **Step 1:** Napravi `Tip.svelte` i dodaj `--chord-now` u `theme.css`.
- [ ] **Step 2:** Napravi `LyricsWindow.svelte` po ponašanju iznad (logika samo iz `lyrics.ts`, u komponenti nema računanja vremena).
- [ ] **Step 3: Provjera.** U `app/`: `npm run check` → 0 grešaka i 0 upozorenja; `npx vitest run` → PASS.
- [ ] **Step 4: Commit** `"tekst uz pjesmu: prozor teksta i objašnjenje ⓘ"`.

### Task 6: Player i Fokus koriste prozor; stari prikaz se briše

**Files:**
- Modify: `app/src/screens/Player.svelte`, `app/src/components/Fokus.svelte`, `app/src/lib/player/lyrics.ts`, `app/src/lib/player/lyrics.test.ts`
- Delete: `app/src/components/Lyrics.svelte`

**Interfaces:**
- Consumes: `LyricsWindow` iz zadatka 5.
- Produces: `Fokus` više nema prop `active` (i ne uvozi `TokenRef`).

- [ ] **Step 1:** `Player.svelte`: `<LyricsWindow {data} {time} mode={view.hidden ? "bez_vrata" : "vrat"} onseek={seek} />` umjesto `<Lyrics>`; ukloni `tokens`, `active` i uvoz `activeToken`; dugme u zaglavlju „Uredi akorde“ → „Uredi akorde i tekst“ (i dalje samo `!isUser()`); `Fokus` bez `{active}`.
- [ ] **Step 2:** `Fokus.svelte`: `<LyricsWindow {data} {time} mode="fokus" {onseek} />` umjesto `<Lyrics … focus />`; ukloni prop `active`.
- [ ] **Step 3:** Obriši `Lyrics.svelte`, a iz `lyrics.ts` funkcije koje više niko ne koristi (`activeToken`, `segments`, `Segment`; provjeri `grep -rn "activeToken\|segments(" app/src`) i njihove testove.
- [ ] **Step 4: Provjera.** `npx vitest run` i `npm run check` → PASS, 0 upozorenja; `...python -m pytest -q` → PASS.
- [ ] **Step 5: Commit** `"tekst uz pjesmu: prozor teksta u playeru i Fokusu, dugme Uredi akorde i tekst"`.

### Task 7: Provjera uživo i dokumentacija

**Files:**
- Modify: `CLAUDE.md` (stavka „Tekst u pogledu Uz pjesmu“ u tački 9: plan 1 urađen na grani `tekst-uz-pjesmu-1`), `docs/projekt.json` (stavka tekst uz pjesmu, ako postoji: stanje „plan 1 urađen“)

- [ ] **Step 1: Biblioteka za provjeru** u scratchpadu (ne u `C:\Code\GuitarLab\training` ni `work`): kopija Bajage s pravim `akordi.txt`, `ground_truth` JSON-om, `analysis.json` i trakama, plus `tekst.txt` i `rijeci.json` iz ranije e2e probe faze 11A; druga pjesma bez `rijeci.json` (npr. Smak). Program pokreni na toj biblioteci (`python -m desktop` uz podešavanja koja pokazuju na scratchpad; port koji ne smeta Elvisovom programu).
- [ ] **Step 2: Bajaga u ugrađenom pregledniku:** Play → riječi se boje, trenutni stih prati, akord svijetli; sakrij vrat → 3/7 redova; točkić gasi praćenje, „Vrati na trenutni stih“ ga vraća; klik na stih skače 1 s prije; ⓘ se otvara na hover i Tab; Fokus prikazuje 1/4 krupno; konzola bez grešaka. Screenshot.
- [ ] **Step 3: Pjesma bez `rijeci.json`:** tekst teče procjenom, stih bez akorada svijetli cijeli, instrumentalni red pali takt.
- [ ] **Step 4:** Ažuriraj `CLAUDE.md` i `docs/projekt.json`; commit `"docs: tekst uz pjesmu, plan 1 urađen"`.
