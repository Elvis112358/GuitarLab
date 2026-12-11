# Tekst uz pjesmu, plan 2A: editor, pogled „Uz pjesmu“ — plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** U editoru akorada (admin) nov pogled „Uz pjesmu“: cijela pjesma kao u playeru, svira, a akord, riječ i takt se kliknu i isprave (oznaka, pomjeranje na drugu riječ, brisanje, dodavanje, tekst riječi, početak riječi), pa se svira dalje; iz playera „Ispravi ovdje“ otvara editor na istom mjestu, „Nazad u player“ vraća.

**Architecture:** Izmjene akorada i teksta idu kroz akordi.txt na serveru: novi čisti modul `tools/uzpjesmu.py` mijenja tekst (pomjeri, obriši, dodaj akord, preimenuj riječ) po adresi `(dio, red, akord/riječ)`, a rute u `desktop/review.py` ga zovu nad `_synced_text` i upisuju preko `apply_chart_text` (isti `akordi.txt` kao pogled Tekst). Vremena riječi idu kroz `tools/rijeci.py` (`rucno: true`). Frontend dijeli logiku s playerom (`lib/player/lyrics.ts`), a nova komponenta `UzPjesmu.svelte` je treći pogled u `Editor.svelte`.

**Tech Stack:** Python 3.11 (pytest, FastAPI), Svelte 5 + TypeScript (vitest, svelte-check).

**Spec:** `docs/superpowers/specs/2026-12-09-tekst-uz-pjesmu-design.md`, tačka 5 (i ⓘ iz 5c za ovaj pogled). Mockup: ploča „Tekst uz pjesmu: editor, pogled Uz pjesmu“ (`PjevanjeEditor.dc.html`) i „Ispravi ovdje“ na ploči `PjevanjePlayer.dc.html`. Vremena riječi: `docs/superpowers/specs/2026-12-10-rijeci-arhiva-design.md`.

## Podjela plana 2 (moja odluka, Elvis može ispraviti)

Tačke 5, 5b i 5c su tri posla koji se mogu odvojeno isporučiti i provjeriti. Ovaj plan je **2A**: pogled „Uz pjesmu“ i ispravke u njemu. Poslije njega:
- **2B — tekst u pogledu „Uz pjesmu“ (5b):** Zalijepi tekst + Poravnaj s vokalom (tok faze 11A iz pogleda), Uvezi `.lrc`, Kucaj uz pjesmu (akordi i početak stihova), Stanje teksta, polje `izvor` po riječi.
- **2C — Granice riječi i vodič (5b, 5c):** vokalna traka stiha s ivicama riječi, „Poravnaj ponovo ovaj stih“, vodič „Kako se koristi“ i dodir na ⓘ.
- **Uz 2B/2C, svaka s vlastitim specom ako treba:** editor u korisničkom programu (danas je cijeli editor admin, nad `ground_truth`; korisniku treba drugo mjesto za nacrt i slanje ispravki na server) i načini Predlaganje / Pregled prijedloga (u programu ih danas nema, postoje na webu).

## Global Constraints

- Sve izmjene akorada iz ovog pogleda daju **isti `akordi.txt` kao ista izmjena u pogledu Tekst**: tekst se mijenja na serveru nad `_synced_text(old, song, p)` i upisuje preko `apply_chart_text` (stara verzija ide u `.arhiva`, traka se spaja s `merge_chart`).
- Nova oznaka akorda se upisuje u tonalitetu teksta (`transpose_label(label, -transpose)`), kao `change_chord`.
- Vremena riječi čita i piše samo `tools/rijeci.py` (`ucitaj` / `spremi`); ručno postavljeno vrijeme nosi `rucno: true` i **ponovno poravnanje ga ne prepisuje**.
- Tekst pjesme nikad ne ide u `ground_truth` (ne mijenja se: `save_ground_truth` ostaje isti).
- Pogled je samo u admin programu (`!isUser()`), kao i cijeli editor danas.
- Boje kao u playeru: akordi krem, trenutni akord `--chord-now`, otpjevane riječi i riječ koja se pjeva narandžaste (#FF8A3D), nesiguran akord isprekidan okvir i „?“; riječ s `low` je tačkasto podvučena (samo u editoru). Paneli: pozadina `--bg`, okvir krem (#F2EADB), glavno dugme narandžasto.
- Tekstovi s platna doslovno (Task 5). ⓘ preko postojećeg `Tip.svelte`.
- Korak „ranije / kasnije“ za početak riječi: **0,05 s**. Prag `low`: postojeći `LOW_P = 0.3` u `lyrics.ts`.
- Model v4 se ne mijenja; Sinan ne ulazi u učenje ni mjerenje; platno se ne mijenja; nikad push ni spajanje u `main`; commit po zadatku s `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. Akord u ponovljenom (spojenom) dijelu ili red s više akorada iznad iste riječi: pomjeranje / brisanje ne smije tiho pomjeriti pogrešan token ni pokvariti kolone ostalih akorada u redu.
2. Ispravka teksta riječi koja promijeni dužinu riječi: akordi iznad kasnijih riječi istog reda moraju ostati iznad svojih riječi.
3. Ispravka teksta riječi u pjesmi s `tekst.txt` i `rijeci.json`: vremena svih riječi moraju ostati (novi `tekst_sha` u `rijeci.json`), a ne nestati zbog promijenjenog teksta.
4. „Ranije“ do granice prethodne riječi, ili riječ bez pravog vremena (procjena): nikad preklapanje sa susjedom, nikad tiho upisana procjena kao „pravo“ vrijeme bez `rucno`.
5. Razmaknica dok je fokus u polju oznake ili teksta riječi: kuca razmak, ne pušta pjesmu; Enter/←/→ u polju ne pomjeraju akord. (Vitest nema DOM: ovo se provjerava uživo u Task 5, korak 4.)

---

### Task 1: `tools/uzpjesmu.py` — izmjene akordi.txt po adresi u tekstu

**Files:**
- Create: `tools/uzpjesmu.py`
- Test: `tests/test_uzpjesmu.py`

**Interfaces:**
- Produces (sve funkcije primaju i vraćaju cijeli tekst `akordi.txt`; adresa je kao u `chart_lines`: `sec` = indeks dijela, `li` = indeks reda u dijelu, `ci` = indeks akorda u `lines[sec].lines[li].chords`, `word` = indeks riječi u `lyric.split()`):
  - `line_rows(text: str) -> list[list[tuple[int | None, int | None]]]` — paralelno s `parse_chart(text).sections[*].lines`: `(red akorada, red stiha)` (brojevi redova od 1; red taktova je `(red, None)`, stih bez akorada `(None, red)`)
  - `word_spans(lyric: str) -> list[tuple[int, int]]` — `[početak, kraj)` kolone riječi (razdvojene razmakom)
  - `word_at(spans, col) -> int | None` — ista pravila kao `wordAt` u `app/src/lib/player/lyrics.ts` (riječ koja sadrži kolonu, u razmaku sljedeća, iza kraja zadnja)
  - `move_chord(text, sec, li, ci, word) -> str`
  - `delete_chord(text, sec, li, ci) -> str`
  - `add_chord(text, sec, li, word, label) -> str` — `label` je već u tonalitetu teksta
  - `rename_word(text, sec, li, word, new) -> str`
  - Sve bacaju `ValueError` s porukom na bosanskom kad izmjena nije moguća (tekst se tada ne mijenja).

Pravila:
- Red akorada se ponovo složi iz tokena `(kolona, tačan tekst tokena)`, poredanih po koloni: token ide na svoju kolonu, a ako bi se preklopio s prethodnim, gura se desno (najmanje jedan razmak između tokena). Poslije slaganja svaki token mora stajati iznad iste riječi kao prije (pomjereni i novi: iznad ciljne riječi, po `word_at`); inače `ValueError("Akord ne stane iznad te riječi: susjedni akord je preširok. Izmijeni red u pogledu Tekst.")` i tekst se ne mijenja. Isto važi za `rename_word`.
- Ako red akorada ima išta osim akorada (npr. `x2`), `move_chord` i `add_chord` u njemu bacaju `ValueError("Red akorada ima i druge oznake: izmijeni ga u pogledu Tekst")`; `delete_chord` i `rename_word` ga ne diraju osim tokena koji brišu ili pomjeraju.
- `move_chord`: na početnu kolonu riječi `word`; greška kad je to stih bez teksta / red taktova, kad `word` ne postoji, ili kad iznad te riječi (po `word_at`) već stoji drugi akord: „Iznad te riječi već je akord“.
- `delete_chord`: ukloni token; prazan red akorada se briše cijeli (stih ostaje). Zadnji akord cijelog teksta: „Pjesma mora imati bar jedan akord“.
- `add_chord`: `is_chord_label(label)` inače „Nepoznat akord: '<label>'“; stih bez reda akorada dobija nov red akorada iznad stiha; iznad riječi koja već ima akord: „Iznad te riječi već je akord“.
- `rename_word`: `new` je jedna riječ bez razmaka (`new.strip()` neprazan, bez `\s`), inače „Riječ ne može biti prazna ni imati razmak“; tokeni akorada čija je kolona iza početka riječi pomjeraju se za razliku dužine (token na samoj početnoj koloni ostaje).
- Redovi s `\r` i BOM: ponašanje kao `chart_text_for_page` (kolone se ne mijenjaju zbog `\r`; BOM se zadrži ako je bio).

- [ ] **Step 1: Write the failing tests**

```python
# redovi: 1 [Strofa], 2 "Am      C" (Am kol. 0, C kol. 8), 3 „Ja te volim jako“ (Ja 0–2, te 3–5, volim 6–11, jako 12–16),
#         4 prazan, 5 „nema akorada ovdje“ (nema 0–4, akorada 5–12, ovdje 13–18), 6 [Solo], 7 „| Am | C |“
T = "[Strofa]\nAm      C\nJa te volim jako\n\nnema akorada ovdje\n[Solo]\n| Am | C |\n"
def test_line_rows(): assert line_rows(T) == [[(2, 3), (None, 5)], [(7, None)]]
def test_word_spans_i_word_at():
    sp = word_spans("Ja te  volim"); assert sp == [(0, 2), (3, 5), (7, 12)]
    assert (word_at(sp, 0), word_at(sp, 6), word_at(sp, 40)) == (0, 2, 2)
def test_move_chord(): red akorada poslije move_chord(T, 0, 0, 1, 1) je "Am C" (C iznad „te“); oznake u parse_chart iste i istim redom
def test_move_chord_na_zauzetu_rijec(): move_chord(T, 0, 0, 1, 0) → ValueError „Iznad te riječi već je akord“
def test_move_ne_stane(): "C#m7    F\nab cd ef\n": F na riječ 1 („cd“, kol. 3) bi se preklopio s C#m7 i pao iznad „ef“ → ValueError „Akord ne stane iznad te riječi…“, tekst isti
def test_delete_chord_i_prazan_red(): delete_chord(T, 0, 0, 1) → red "Am"; pa delete_chord(…, 0, 0, 0) → red akorada nestane, „Ja te volim jako“ ostane, red taktova isti
def test_delete_zadnjeg(): "Am\nla\n" → ValueError „Pjesma mora imati bar jedan akord“
def test_add_chord():
    nov red " " * 13 + "G" iznad „nema akorada ovdje“ za add_chord(T, 0, 1, 2, "G")
    red "Am Em   C" za add_chord(T, 0, 0, 1, "Em")
def test_add_nepoznat(): add_chord(T, 0, 0, 1, "H7x") → ValueError „Nepoznat akord: 'H7x'“
def test_add_na_zauzetu(): add_chord(T, 0, 0, 2, "G") → ValueError „Iznad te riječi već je akord“
def test_rename_word():
    rename_word(T, 0, 0, 0, "Mi") → „Mi te volim jako“, C ostaje na kol. 8
    rename_word(T, 0, 0, 0, "Jaaa") → C na kol. 10 (i dalje iznad „volim“)
    rename_word(T, 0, 0, 3, "jakoo") → C na kol. 8 (ispred riječi)
def test_rename_neispravno(): "" i "dvije riječi" → ValueError „Riječ ne može biti prazna ni imati razmak“
def test_red_s_drugim_oznakama(): "Am  C  x2\nla la\n" → move_chord i add_chord ValueError „Red akorada ima i druge oznake…“
def test_crlf_i_bom(): "\ufeffAm C\r\nla la\r\n": move C na riječ 1 radi, rezultat počinje s "\ufeff" i redovi završavaju s "\r\n"
```

- [ ] **Step 2:** `C:\Code\GuitarLab\.venv\Scripts\python -m pytest tests/test_uzpjesmu.py -q` → FAIL (`ModuleNotFoundError`)
- [ ] **Step 3: Implement** po pravilima. `line_rows` prati istu petlju kao `parse_chart` (`line_kind` iz `engine/chart.py`: blank, header, meter, bar, hold, chords, tekst), bez kopiranja parsiranja akorada.
- [ ] **Step 4:** isto → PASS
- [ ] **Step 5: Commit** — „uz pjesmu: izmjene akordi.txt po dijelu, redu i riječi“

### Task 2: rute akorada i riječi u pregledu; vremena riječi u podacima editora

**Files:**
- Modify: `desktop/review.py`
- Test: `tests/desktop/test_review.py`

**Interfaces:**
- Consumes: Task 1; `tools/groundtruth._synced_text`, `apply_chart_text`; `desktop/rijeci.word_times`; `tools/rijeci.poruka`.
- Produces (POST `/api/songs/{id}/review/<ruta>`, tijelo `{data, ...}`, odgovor kao ruta `chart`: novi podaci + `summary`):
  - `uz/move` `{sec, li, ci, word}`
  - `uz/delete` `{sec, li, ci}`
  - `uz/add` `{sec, li, word, label}` (label u tonalitetu snimka, kao ruta `chord`)
  - `uz/word` `{sec, li, word, text}`
  - GET i svaki odgovor koji nosi `lines` dobija i `words` (`word_times(ref.dir, ref.work_dir, lines)`) i `words_notice` (`poruka(ref.work_dir)`).
- Svi parametri su cijeli brojevi (bool odbijen) / string; greške iz Task 1 → 400 s porukom.

- [ ] **Step 1: Write the failing tests** (po uzoru na postojeće testove rute `chord` u `tests/desktop/test_review.py`)

```python
def test_uz_move_isto_kao_pogled_tekst(...): uz/move pa uporedi akordi.txt s očekivanim tekstom; odgovor ima summary["zadrzano"] == broj akorada (niz isti → vremena ista)
def test_uz_delete_vrijeme_preuzme_prethodni(...): broj akorada na traci manji za 1, prethodni akord produžen do kraja obrisanog
def test_uz_add_u_tonalitetu_teksta(...): nacrt s transpose 2: dodaj "A" → u akordi.txt piše "G"; summary["dodano"] == 1
def test_uz_word(...): riječ promijenjena u akordi.txt, odgovor ima lines s novom riječi
def test_uz_greska_400(...): uz/move na zauzetu riječ → 400, poruka „Iznad te riječi već je akord“, akordi.txt nepromijenjen
def test_uz_bool_odbijen(...): sec=True → 400
def test_review_get_ima_words(...): pjesma s tekst.txt + rijeci.json → GET ima words (paralelno s lines) i words_notice None
```

- [ ] **Step 2:** `...python -m pytest tests/desktop/test_review.py -q` → FAIL (404 / nema `words`)
- [ ] **Step 3: Implement**: četiri rute u `_routes` (svaka: `text = _synced_text(data, song, p)`, izmjena iz Task 1, `_merged(apply_chart_text(new, data, song, p, cfg))`); pomoćna `_with_words(ref, out)` za GET i odgovore s `lines`.
- [ ] **Step 4:** isto → PASS; pa cijeli `tests/desktop` → PASS
- [ ] **Step 5: Commit** — „uz pjesmu: rute za akord i riječ u pregledu, vremena riječi u podacima editora“

### Task 3: tekst i vrijeme riječi u `tekst.txt` i `rijeci.json`; `rucno` preživi poravnanje

**Files:**
- Modify: `desktop/rijeci.py`, `desktop/review.py`, `tools/poravnaj_tekst.py`
- Test: `tests/desktop/test_rijeci.py`, `tests/desktop/test_review.py`, `tests/test_poravnaj_tekst.py`

**Interfaces:**
- Consumes: `tools/rijeci.ucitaj`, `spremi`; `tools/tekst_pjesme.read_lyrics`, `lyrics_sha`; Task 2 ruta `uz/word`.
- Produces:
  - `word_key(chart_dir: Path, lines: list[dict], si: int, li: int, wi: int) -> tuple[int, int] | None` — `(line, i)` u `tekst.txt` za riječ nacrta (isto spajanje kao `word_times`); `None` kad riječ nema para
  - `set_word_time(chart_dir, work_dir, lines, si, li, wi, s: float, e: float) -> None` — upiše/zamijeni unos `{line, i, s, e, p, rucno: True}` (`p` stari ili `1.0`); `ValueError`: nema vremena riječi („Pjesma nema vremena riječi: prvo poravnaj tekst s vokalom“), riječ bez para („Ova riječ se razlikuje od teksta poravnanja“), `not 0 <= s < e`, ili preklapanje sa susjednom riječju istog stiha koja ima vrijeme (`s < prethodna.s` ili `e > sljedeća.e`): „Riječ ne može preći susjednu riječ“
  - `rename_in_lyrics(chart_dir, work_dir, lines, si, li, wi, new) -> None` — kad `tekst.txt` postoji i riječ ima par: zamijeni tu riječ u `tekst.txt` (ostatak reda isti) i, ako `rijeci.json` postoji za stari tekst, `spremi` iste unose s novim `tekst_sha`; inače ništa
  - Ruta `rijeci/rijec` `{sec, li, word, s, e}` → `{"words": ..., "words_notice": ...}` (podaci editora se ne mijenjaju, ništa nije „nespremljeno“)
  - Ruta `uz/word` (Task 2) redom: izračuna novi tekst (`rename_word`, koji i provjerava), pa `rename_in_lyrics` sa starim `data["lines"]`, pa `apply_chart_text` — da neispravna ispravka ne promijeni `tekst.txt`
  - `tools/poravnaj_tekst.main`: unosi s `rucno: True` iz starog `rijeci.json` s istim `tekst_sha` zamijene nove unose istog `(line, i)`

- [ ] **Step 1: Write the failing tests**

```python
# tests/desktop/test_rijeci.py
def test_word_key(): isti tekst → (0, 1) za (0,0,1); ispravljena riječ → None
def test_set_word_time_rucno(): s=1.2, e=1.6 → ucitaj ima {..., "s": 1.2, "e": 1.6, "rucno": True}; word_times vraća nova vremena
def test_set_word_time_preko_susjeda(): s manji od s prethodne riječi → ValueError „Riječ ne može preći susjednu riječ“
def test_set_word_time_bez_rijeci_json(): ValueError „Pjesma nema vremena riječi…“
def test_rename_in_lyrics_cuva_vremena(): poslije preimenovanja i word_times s novim lines → sva vremena ista kao prije (Review Focus 3)
# tests/desktop/test_review.py
def test_rijeci_rijec_ruta(): 200, words ima novo vrijeme; pogrešno → 400 s porukom
def test_uz_word_cuva_vremena(): poslije uz/word odgovor.words == prijašnja vremena
# tests/test_poravnaj_tekst.py
def test_main_cuva_rucno(): stari rijeci.json (isti sha, drugi model) s jednim rucno unosom; align_song lažan → upisani fajl ima taj unos nepromijenjen, ostale nove
```

- [ ] **Step 2:** `...python -m pytest tests/desktop/test_rijeci.py tests/desktop/test_review.py tests/test_poravnaj_tekst.py -q` → FAIL
- [ ] **Step 3: Implement** (izvuci spajanje stihova iz `word_times` u zajedničku pomoćnu funkciju koja vraća `{(si, li, wi): (line, i)}`; `word_times` i `word_key` je koriste).
- [ ] **Step 4:** isto → PASS; cijeli pytest u pozadini → PASS
- [ ] **Step 5: Commit** — „uz pjesmu: tekst i početak riječi u tekst.txt i rijeci.json; ručna vremena preživljavaju poravnanje“

### Task 4: zajednička logika na frontendu i rute s vremenom

**Files:**
- Modify: `app/src/lib/player/lyrics.ts`, `app/src/lib/types.ts`, `app/src/lib/router.ts`, `app/src/lib/api.ts`
- Create: `app/src/lib/review/uzpjesmu.ts`
- Test: `app/src/lib/player/lyrics.test.ts`, `app/src/lib/router.test.ts`, `app/src/lib/review/uzpjesmu.test.ts`

**Interfaces:**
- Consumes: Task 2–3 (oblik odgovora).
- Produces:
  - `type LyricsData = Pick<PlayerData, "chords" | "lines" | "words">`; `tokenMap`, `timedLines`, `playingChord` primaju `LyricsData` (PlayerData i ReviewData oba odgovaraju)
  - `ReviewData` dobija `words?` i `words_notice?` (isti tipovi kao PlayerData)
  - Route: `{ name: "player"; id; t?: number }` i `{ name: "editor"; id; t?: number; pogled?: "uz" }`; hash `#/pjesma/<id>?t=12.3` i `#/pjesma/<id>/uredi?t=12.3&pogled=uz`; `t` je konačan broj ≥ 0 zaokružen na 0,1 s, inače se izostavi
  - u `uzpjesmu.ts`:
    - `chordOptions(label: string): string[]` — oznaka pa korijen, korijen+`m`, korijen+`7`, bez duplikata (npr. `E7` → `["E7", "E", "Em"]`; `F#m` → `["F#m", "F#", "F#7"]`)
    - `neighborWord(line: TimedLine, word: number, dir: -1 | 1): number | null` — sljedeća riječ u smjeru iznad koje nema akorda
    - `nudgeStart(line: TimedLine, word: number, dir: -1 | 1, step = 0.05): { s: number; e: number } | null` — novi početak, `null` kad bi prešao početak prethodne riječi ili kraj vlastite
    - `chordAbove(line: TimedLine, word: number): number | null` — indeks u `line.chords`
  - `api.ts`: ništa novo (koristi `reviewPost`)

- [ ] **Step 1: Write the failing tests** — `chordOptions("E7")`, `chordOptions("F#m")`, `chordOptions("Bb")`; `neighborWord` preskače riječ s akordom i vraća `null` na kraju; `nudgeStart` ±0,05 i `null` na granici; `parseHash("#/pjesma/a%3Ab/uredi?t=12.34&pogled=uz")` → `{name:"editor", id:"a:b", t:12.3, pogled:"uz"}`; `href` obrnuto; `?t=abc` → bez `t`; postojeći testovi rutera i `timedLines` i dalje prolaze.
- [ ] **Step 2:** `npx vitest run` (u `app/`) → FAIL
- [ ] **Step 3: Implement**
- [ ] **Step 4:** `npx vitest run` i `npm run check` → PASS, 0/0
- [ ] **Step 5: Commit** — „uz pjesmu: zajednička logika teksta za player i editor, rute s vremenom“

### Task 5: komponenta `UzPjesmu.svelte` i treći pogled u editoru

**Files:**
- Create: `app/src/components/editor/UzPjesmu.svelte`
- Modify: `app/src/screens/Editor.svelte`, `app/src/App.svelte` (prosljeđuje `t` i `pogled`)

**Interfaces:**
- Consumes: Task 2–4; `ReviewStore` (`data`, `post`, `apply`, `touch`, `realIndex`, `say`); `lib/review/timeline.setBoundary`; `Tip.svelte`; `lib/player/poruka.ts` i `api.closeWordsNotice`.
- Produces: `UzPjesmu` props `{ store: ReviewStore; time: number; playing: boolean; onseek: (t: number) => void; onplay: () => void; onpause: () => void }`; `Editor` props `{ id: string; t?: number; pogled?: "uz" }`.

Ponašanje (spec 5, platno `PjevanjeEditor.dc.html`):
- **Pogledi:** prekidač „Uz pjesmu | Tekst | Precizno“ (tim redom); `pogled: "uz"` ili bez parametra otvara „Uz pjesmu“ (moja odluka: novi pogled je zadani), `t` postavi reprodukciju poslije učitavanja zvuka. ⓘ „Pogled Uz pjesmu“.
- **Cijela pjesma** (ne prozor): redovi iz `timedLines(store.data)`, trenutni stih istaknut (`currentLine`), dok svira prati se (`scrollIntoView({block: "center"})`, bez glatkog skrola pod reduced motion); uz svaki red dugme „Sviraj od ovog stiha“ (`onseek(seekTarget(l))` pa `onplay()`).
- **Akord** (dugme iznad riječi): klik pauzira i otvara panel ispod stiha (`role="dialog"`, `aria-label="Akord iznad riječi"`): naslov „Akord iznad „<riječ>““ + mjesto (`lineLabel`), ⓘ „Akord“; polje „Oznaka akorda“; „Prijedlozi analize:“ = `chordOptions`; za `flag` napomena „Analiza nije sigurna: <a> ili <b>?“ (prva dva prijedloga); dugmad Poslušaj (`onseek(max(0, s−1))`, `onplay`), Na riječ lijevo / Na riječ desno (`neighborWord` → `uz/move`), Obriši (`uz/delete`), Zatvori, „Potvrdi i sviraj dalje“ (ako je oznaka promijenjena: ruta `chord` s `k = store.realIndex(i)`; zatim `confirmed = true`, `store.touch()`, `onseek(seekTarget(red))`, `onplay()`); tekst ispod: „Akord se može i povući mišem na drugu riječ. Strelice ← → pomjeraju označeni akord, Enter potvrđuje.“ Prečice kad je panel otvoren, a fokus nije u polju: ←/→, Enter, Esc (zatvori).
- **Povlačenje:** akord je `draggable`; ispuštanje na riječ istog stiha → `uz/move` na tu riječ.
- **Poslije pomjeranja ili dodavanja:** ako ciljna riječ ima pravo vrijeme (`!est`), početak tog akorda na traci postaje početak riječi (`setBoundary`; ako ne može, ostaje i `store.say` objasni), akord `confirmed`, `store.touch()`.
- **„+“** iznad riječi bez akorda (vidljiv na hover i fokus) i „Dodaj akord iznad“ u panelu riječi otvaraju panel akorda za novi akord (prazno polje); Potvrdi → `uz/add`.
- **Riječ:** klik pauzira i otvara panel (`aria-label="Riječ"`): „Riječ „<riječ>““ + mjesto, ⓘ „Riječ“; za `low`: „Poravnanje ove riječi nije sigurno (razvučen slog ili prateći vokal). Poslušaj i pomjeri početak ako boja kasni ili žuri.“; polje „Tekst riječi“; „Počinje“ ranije / kasnije (`nudgeStart` → ruta `rijeci/rijec`; `null` → poruka „Riječ ne može preći susjednu riječ.“); Poslušaj riječ; Dodaj akord iznad; Zatvori; Potvrdi (ako je tekst promijenjen → `uz/word`). Bez vremena riječi u pjesmi „ranije / kasnije“ su onemogućeni uz napomenu „Vremena riječi nema: poravnaj tekst s vokalom.“
- **Takt** u instrumentalnom redu: klik otvara panel akorda bez pomjeranja/brisanja (samo oznaka, prijedlozi, Poslušaj, Zatvori, Potvrdi i sviraj dalje).
- **Bočni paneli:** „Nesigurni akordi <broj>“ (prvi `flag && !confirmed`: „<a> ili <b>?“, mjesto i riječ; Poslušaj / Pokaži u tekstu (skrol do reda i otvori panel) / Potvrdi), prazno: „Svi akordi su provjereni.“; „Riječi za provjeru <broj>“ (`low && !est`) s tekstom s platna; „Kako“ (četiri rečenice s platna); stanje: „Nespremljene izmjene“ + dugme „Spremi nacrt“ (postojeći `save(false)`) ili „Spremljeno“ (moja odluka: editor zadržava izričito spremanje nacrta kao pogled Precizno; `akordi.txt` i vremena riječi se ionako upisuju odmah).
- **Poruka o vraćenim vremenima riječi** (`words_notice`) iznad teksta, isti izgled i „U redu“ kao u playeru.
- **Tipke u `Editor.svelte`:** razmaknica pušta/pauzira u pogledu „Uz pjesmu“ samo kad fokus nije u polju za unos (Review Focus 5); kucanje (`tapping`) ostaje samo u Precizno.
- **Nazad u player:** link „Nazad u player na <mm:ss>“ (`href({name:"player", id, t: time})`), isti `guard.leave` za nespremljene izmjene.

- [ ] **Step 1:** `npm run check` i `npx vitest run` zeleni prije izmjena (polazna tačka).
- [ ] **Step 2: Implement** komponentu i spoji je u `Editor.svelte` i `App.svelte`.
- [ ] **Step 3:** `npx vitest run` i `npm run check` → PASS, 0 grešaka i 0 upozorenja.
- [ ] **Step 4: Provjera uživo** (ugrađeni preglednik, kopija biblioteke u scratchpadu, nikad pravi `training/` i `work/`): na Bajagi promijeni oznaku, pomjeri akord tipkom i povlačenjem, obriši i dodaj akord, ispravi tekst riječi (vremena ostaju), pomjeri početak riječi ranije/kasnije (`rucno` u `rijeci.json`), takt u instrumentalu; poslije svake izmjene pogled Tekst pokazuje isti `akordi.txt`; razmaknica u polju kuca razmak; konzola bez grešaka; Smak (bez `rijeci.json`): ranije/kasnije onemogućeni s napomenom.
- [ ] **Step 5: Commit** — „uz pjesmu: pogled Uz pjesmu u editoru“

### Task 6: „Ispravi ovdje“ u playeru

**Files:**
- Modify: `app/src/components/LyricsWindow.svelte`, `app/src/screens/Player.svelte`, `app/src/App.svelte`

**Interfaces:**
- Consumes: Task 4 (`href` s `t` i `pogled`), Task 5 (`Editor` čita `t`, `pogled`).
- Produces: `LyricsWindow` prop `onfix?: () => void` (dugme se prikaže samo kad je dat i `mode !== "fokus"`); `Player` props `{ id: string; t?: number }`.

- [ ] **Step 1: Implement:** u zaglavlju prozora teksta, poslije „Prati pjesmu“ i njegovog ⓘ: dugme „Ispravi ovdje“ (ikona `edit`) i ⓘ „Ispravi ovdje“ s tekstom s platna: „Otvara editor na ovom stihu i vremenu. Kad ispraviš akord ili riječ, „Nazad u player“ vraća tačno ovdje.“ `Player` daje `onfix` samo kad `data.akordi !== "nema" && !isUser()`; klik pauzira i ide na `href({name: "editor", id, t: time, pogled: "uz"})`. Player s `t` poslije učitavanja traka postavi reprodukciju na `t` (bez puštanja).
- [ ] **Step 2:** `npx vitest run`, `npm run check` → PASS, 0/0.
- [ ] **Step 3: Provjera uživo:** player na 1:05 → „Ispravi ovdje“ → editor u pogledu „Uz pjesmu“ na 1:05, trenutni stih vidljiv → ispravka → „Nazad u player na 1:05“ → player na istom mjestu; u korisničkom programu dugmeta nema.
- [ ] **Step 4: Commit** — „uz pjesmu: Ispravi ovdje iz playera i nazad na isto vrijeme“

### Task 7: dokumentacija i završni testovi

**Files:**
- Modify: `CLAUDE.md` (stavka „Tekst u pogledu „Uz pjesmu““ u tački 9)

- [ ] **Step 1:** U istu stavku: plan 2A urađen (datum, grana), šta radi pogled „Uz pjesmu“ u jednoj rečenici, i da 2B (tekst: zalijepi, `.lrc`, kucanje), 2C (granice riječi, vodič) i editor za korisnika / Predlaganje čekaju.
- [ ] **Step 2:** cijeli pytest (u pozadini), `npx vitest run`, `npm run check` → sve zeleno.
- [ ] **Step 3: Commit** — „docs: tekst uz pjesmu, plan 2A urađen“
