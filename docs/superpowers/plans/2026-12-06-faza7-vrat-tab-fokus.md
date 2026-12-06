# Faza 7: vrat gitare, tab i fokus mod — plan implementacije

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Player u programu dobija vrat gitare (sloj Akordi, Melodija ili Bas), tab koji teče i fokus mod, iz podataka koje analiza već računa.

**Architecture:** `desktop/player.py` šalje note melodije i basa i udarce uz postojeće akorde. Sva logika bez prikaza (tonovi akorda, oznake na vratu, prozor nota, stupci taba, doba u taktu, pamćenje izbora) je u čistim TypeScript modulima u `app/src/lib/player/`, testiranim vitestom. Svelte komponente (`Fretboard`, `Tab`, `LayerSwitch`, `Fokus`) samo crtaju SVG i zovu te funkcije; `Player.svelte` drži stanje (sloj, sakriven vrat, fokus) i isti `Transport`, pa fokus ne prekida zvuk.

**Tech Stack:** Python 3.11 + FastAPI (pytest), Svelte 5 + TypeScript + Vite (vitest, svelte-check).

**Spec:** `docs/superpowers/specs/2026-12-06-faza7-vrat-tab-fokus-design.md`

## Global Constraints
- Grana `faza7-vrat-fokus`; ne pushati i ne spajati bez Elvisovog pitanja.
- Svelte 5 runes, TypeScript; dijagrami, vrat i tab su SVG, ikone Material Symbols Rounded (`<span class="icon">`).
- Boje: podloga #121819, paneli #1B2527, okviri #2F4044, tekst #F2EADB, prigušeno #A3AFAB, melodija #FF8A3D, bas #4FC3D9, drvo #3A2318; nazivi akorada fontom `var(--f-head)` (Big Shoulders).
- Žica 0 = niska E (isto u `analysis.json` i u `Shape.frets`); vrat crta nisku E dolje, visoku e gore; pragovi 0–15, oznake 3, 5, 7, 9, 12 (dvostruka), 15.
- Nazivi tonova: C C# D D# E F F# G G# A A# B (B, ne H).
- Pristupačnost: `<button>` kontrole, `aria-pressed` na prekidaču slojeva, `role="img"` + `aria-label` na SVG-u vrata i taba, mete ≥ 44 px.
- Audio, trake i tekst pjesme se ne commitaju; provjera u pregledniku samo na kopiji u scratchpadu.
- Testovi: `.venv/Scripts/python.exe -m pytest -q` (sve), `npm --prefix app test`, `npm --prefix app run check` (0 grešaka i upozorenja), `npm --prefix app run build`.
- Commit poruke na bosanskom, završavaju sa `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus
1. Pjesma s provjerenim nacrtom, ali bez `analysis.json`: slojevi Melodija i Bas kažu da nema analize, vrat Akordi radi, ništa ne pukne (test u Task 1 i Task 2 `layerEmpty`).
2. Premotavanje unazad i skok petlje A–B: vrat, tab i „sada / sljedeće“ su čiste funkcije vremena; tab stranica se preračuna i kad vrijeme ode unazad (test u Task 4).
3. Neobične oznake akorada: `D/F#`, `H`, `Bb`, `Asus4`, `Bdim`, `N`, `X`, smeće: bez izuzetka, razumni tonovi ili prazno (test u Task 2).
4. Fokus dok se trake još učitavaju: dugme Fokus je onemogućeno dok `ready` nije true (provjera u Task 8).
5. Razmaknica u fokusu ne smije pauzirati dva puta, Esc u polju za unos ili van fokusa ne radi ništa (provjera u Task 8 i Task 9).

---

### Task 1: Podaci za player — note, bas, udarci

**Files:**
- Modify: `desktop/player.py` (`player_data`)
- Modify: `app/src/lib/types.ts` (`PlayerData`, novi `Note`, `Layer`)
- Test: `tests/desktop/test_songs.py`

**Interfaces:**
- Produces (JSON `/api/songs/{id}/player`): `notes: Note[]`, `bass: Note[]`, `beats: number[]`, `analiza: bool`.
- Produces (TS): `export interface Note { s: number; e: number; p: number; str: number; fret: number }`, `export type Layer = "akordi" | "melodija" | "bas"`, `PlayerData` + `notes`, `bass`, `beats`, `analiza`.

- [ ] **Step 1: Write the failing tests** (u `tests/desktop/test_songs.py`, stil kao `test_player_without_chart_uses_analysis`)

```python
def test_player_sends_notes_bass_beats(lib):
    c, s, _ = lib
    ref = resolve(s, f"batch2:{QUEEN}")
    ref.work_dir.mkdir(parents=True)
    (ref.work_dir / "analysis.json").write_text(json.dumps({"chords": [{"c": "D", "s": 0.0, "e": 2.0}],
        "beats": [0.5, 1.0, 1.5],
        "notes": [{"s": 0.1, "e": 0.4, "p": 62, "str": 3, "fret": 7, "gp": 62}, {"s": 0.5, "e": 0.6, "p": 30}],
        "bass": [{"s": 0.0, "e": 0.5, "p": 38, "str": 1, "fret": 5, "gp": 50}]}), encoding="utf-8")
    d = c.get(url(f"batch2:{QUEEN}", "player")).json()
    assert d["notes"] == [{"s": 0.1, "e": 0.4, "p": 62, "str": 3, "fret": 7}]  # nota bez žice/praga ispada
    assert d["bass"] == [{"s": 0.0, "e": 0.5, "p": 38, "str": 1, "fret": 5}]
    assert d["beats"] == [0.5, 1.0, 1.5] and d["analiza"] is True

def test_player_draft_without_analysis_has_empty_layers(lib):
    # isti nacrt kao test_player_with_draft, bez analysis.json
    ...
    assert d["notes"] == [] and d["bass"] == [] and d["beats"] == [] and d["analiza"] is False

def test_player_beats_prefer_draft_grid(lib):
    # nacrt s "beat_grid": [0.0, 0.5] i analysis.json s "beats": [9.0]
    ...
    assert d["beats"] == [0.0, 0.5]  # isti izvor kao objava (desktop/objava.song_source)
```

- [ ] **Step 2: Run, expect FAIL** — `.venv/Scripts/python.exe -m pytest tests/desktop/test_songs.py -q` → KeyError `notes`.
- [ ] **Step 3: Implement** u `player_data`: pročitaj `analysis.json` jednom (postojeći `_from_analysis` neka koristi isti pročitani rječnik), `notes`/`bass` = stavke koje imaju `str` i `fret`, samo ključevi `s, e, p, str, fret` (float/int); `beats` = `draft["beat_grid"]` ako ga nacrt ima i nije prazan, inače `an["beats"]`, inače `[]`; `analiza` = da li je `analysis.json` pročitan. Dopuni `PlayerData` u `types.ts`.
- [ ] **Step 4: Run, expect PASS** — isti pytest; pa `npm --prefix app run check`.
- [ ] **Step 5: Commit** — `git add desktop/player.py app/src/lib/types.ts tests/desktop/test_songs.py && git commit -m "player: note melodije i basa i udarci iz analize"`

---

### Task 2: Vrat — tonovi akorda, oznake, prozor nota, opisi

**Files:**
- Modify: `app/src/lib/player/shapes.ts` (izvezi parser)
- Create: `app/src/lib/player/neck.ts`
- Test: `app/src/lib/player/neck.test.ts`

**Interfaces:**
- Consumes: `shapeFor`, `Shape` iz `shapes.ts`; `Note`, `Layer`, `PlayerData` iz Task 1.
- Produces:
  - `export function parseChord(label: string): { root: number; name: string; quality: string } | null` (u `shapes.ts`, postojeći `parse` preimenovan i izvezen)
  - `export function chordTones(label: string): { root: number; tones: number[] } | null`
  - `export interface Mark { str: number; fret: number; kind: "hvat" | "obris" | "x"; root: boolean }`
  - `export function neckMarks(label: string, maxFret = 15): Mark[]`
  - `export function noteWindow(notes: Note[], t: number, n = 2): { now: Note | null; next: Note[] }`
  - `export function noteName(p: number): string`
  - `export function chordHint(label: string): string`
  - `export function noteHint(n: Note): string`
  - `export function neckAria(layer: Layer, chord: string | null, win: { now: Note | null; next: Note[] }): string`
  - `export function layerEmpty(layer: Layer, data: PlayerData): string | null`

Vrste u `chordTones`: `""` [0,4,7], `m` [0,3,7], `7` [0,4,7,10], `m7` [0,3,7,10], `maj7` [0,4,7,11]; ostale: ako vrsta počinje s `m` a ne s `maj` → [0,3,7], inače [0,4,7]. Dio iza `/` se ignoriše. `N`, `X` i neparsirano → null.

`neckMarks`: hvat iz `shapeFor` daje `kind: "hvat"` (svirani prag) ili `"x"` (null, prag 0); `root` kad je ton korijen. Svaki drugi (žica, prag 0..maxFret) čiji je ton u `tones`, a nije pozicija hvata, je `"obris"`. Bez hvata: samo obrisi. Otvorene žice: E A D G B e = 4, 9, 2, 7, 11, 4.

- [ ] **Step 1: Write the failing tests**

```ts
test("chordTones", () => {
  expect(chordTones("Bm")).toEqual({ root: 11, tones: [11, 2, 6] });
  expect(chordTones("E7")?.tones).toEqual([4, 8, 11, 2]);
  expect(chordTones("H")?.root).toBe(11);
  expect(chordTones("Bb")?.root).toBe(10);
  expect(chordTones("D/F#")?.tones).toEqual([2, 6, 9]);
  expect(chordTones("Asus4")?.tones).toEqual([9, 1, 4]);   // nepoznata vrsta → dur
  expect(chordTones("Bdim")?.tones).toEqual([11, 3, 6]);   // nepoznata vrsta koja ne počinje s „m“ → dur trozvuk
  for (const l of ["N", "X", "", "zz"]) expect(chordTones(l)).toBeNull();
});
```
Napomena za `Bdim`: dim nije ni u bazi hvatova ni u tonovima; pravilo iz Interfaces daje dur trozvuk, test to fiksira (bez izuzetka). Pravi dim/sus tonovi su za kasnije.

```ts
test("neckMarks: Bm barre, korijen na A žici, obrisi D i F#", () => {
  const m = neckMarks("Bm");
  expect(m.filter((x) => x.kind === "hvat").map((x) => [x.str, x.fret])).toEqual([[1, 2], [2, 4], [3, 4], [4, 3], [5, 2]]);
  expect(m.find((x) => x.kind === "x")).toEqual({ str: 0, fret: 0, kind: "x", root: false });
  expect(m.find((x) => x.str === 1 && x.fret === 2)?.root).toBe(true);
  expect(m.some((x) => x.kind === "obris" && x.str === 0 && x.fret === 7)).toBe(true); // B na E žici
  expect(m.every((x) => x.fret <= 15)).toBe(true);
});
test("neckMarks: bez hvata samo obrisi, N prazno", () => {
  expect(neckMarks("Bdim").length).toBeGreaterThan(0);
  expect(neckMarks("N")).toEqual([]);
});
test("noteWindow: sada i sljedeće dvije, pauza", () => {
  const n = [{ s: 0, e: 1, p: 60, str: 2, fret: 10 }, { s: 1.5, e: 2, p: 62, str: 3, fret: 7 }, { s: 3, e: 4, p: 64, str: 3, fret: 9 }, { s: 5, e: 6, p: 65, str: 4, fret: 6 }];
  expect(noteWindow(n, 0.5)).toEqual({ now: n[0], next: [n[1], n[2]] });
  expect(noteWindow(n, 1.2)).toEqual({ now: null, next: [n[1], n[2]] });
  expect(noteWindow(n, 9)).toEqual({ now: null, next: [] });
});
test("opisi", () => {
  expect(noteName(66)).toBe("F#");
  expect(chordHint("Bm")).toBe("barre na 2. pragu");
  expect(chordHint("Am")).toBe("otvoreni hvat");
  expect(chordHint("Bdim")).toBe("");
  expect(noteHint({ s: 0, e: 1, p: 66, str: 4, fret: 7 })).toBe("B žica, 7. prag");
  expect(noteHint({ s: 0, e: 1, p: 40, str: 0, fret: 0 })).toBe("prazna E žica");
  expect(neckAria("akordi", "Bm", { now: null, next: [] })).toBe("Vrat gitare, akordi: hvat Bm, barre na 2. pragu, ostali tonovi B, D i F# označeni obrisom");
  expect(neckAria("melodija", null, { now: { s: 0, e: 1, p: 66, str: 4, fret: 7 }, next: [{ s: 1, e: 2, p: 69, str: 4, fret: 10 }] }))
    .toBe("Vrat gitare, melodija: sada F# na 7. pragu B žice, slijedi A");
  expect(neckAria("bas", null, { now: null, next: [] })).toBe("Vrat gitare, bas: nema tona");
});
test("layerEmpty", () => {
  // data s notes: [] i analiza true → "Analiza nema melodiju za ovu pjesmu."; analiza false → "Pjesma još nije analizirana."
  // bas analogno ("Analiza nema bas za ovu pjesmu."); akordi → null; melodija s notama → null
});
```
(`neckAria` za više sljedećih: „slijede A i C#“; za jedan „slijedi A“.)

- [ ] **Step 2: Run, expect FAIL** — `npm --prefix app test -- neck` → modul ne postoji.
- [ ] **Step 3: Implement** `neck.ts` i izvoz `parseChord` u `shapes.ts` (postojeći testovi `shapes.test.ts` moraju ostati zeleni).
- [ ] **Step 4: Run, expect PASS** — `npm --prefix app test`.
- [ ] **Step 5: Commit** — `git commit -m "player: tonovi akorda i oznake na vratu"`

---

### Task 3: Doba u taktu

**Files:**
- Create: `app/src/lib/player/beats.ts`
- Test: `app/src/lib/player/beats.test.ts`

**Interfaces:**
- Produces:
  - `export function beatIndex(beats: number[], t: number): number` — indeks zadnjeg udarca ≤ t (tolerancija 0,02 s), −1 prije prvog
  - `export function downbeatPhase(beats: number[], changes: number[]): number` — 0..3
  - `export function beatInBar(beats: number[], phase: number, t: number): number | null` — 1..4
  - `export function beatsUntil(beats: number[], t: number, target: number): number | null` — broj udaraca u (t, target + 0,05]; null bez udaraca
  - `export function dobe(n: number): string` — „1 dobu“, „2 dobe“, „5 doba“, „21 dobu“, „12 doba“

`downbeatPhase`: za svaku promjenu najbliži udarac (binarna pretraga), brojač po `indeks % 4`; najveći brojač, izjednačeno → manji ostatak; bez udaraca ili promjena → 0.

- [ ] **Step 1: Write the failing tests**

```ts
const beats = Array.from({ length: 16 }, (_, i) => i * 0.5); // 0, 0.5, … 7.5
test("downbeatPhase: promjene na indeksima 1, 5, 9 → faza 1", () => {
  expect(downbeatPhase(beats, [0.5, 2.5, 4.52])).toBe(1);
  expect(downbeatPhase(beats, [])).toBe(0);
  expect(downbeatPhase([], [1])).toBe(0);
  expect(downbeatPhase(beats, [0, 0.5])).toBe(0); // izjednačeno → manji
});
test("beatInBar", () => {
  expect(beatInBar(beats, 1, 0.5)).toBe(1);
  expect(beatInBar(beats, 1, 1.6)).toBe(3);
  expect(beatInBar(beats, 1, 0.2)).toBe(4);  // indeks 0 je zadnja doba prethodnog takta
  expect(beatInBar(beats, 0, -1)).toBeNull();
});
test("beatsUntil i dobe", () => {
  expect(beatsUntil(beats, 1.1, 2.0)).toBe(2);   // 1.5 i 2.0
  expect(beatsUntil([], 0, 1)).toBeNull();
  expect([1, 2, 4, 5, 11, 12, 21, 22].map(dobe)).toEqual(["1 dobu", "2 dobe", "4 dobe", "5 doba", "11 doba", "12 doba", "21 dobu", "22 dobe"]);
});
```

- [ ] **Step 2: Run, expect FAIL** — `npm --prefix app test -- beats`.
- [ ] **Step 3: Implement** `beats.ts`.
- [ ] **Step 4: Run, expect PASS**.
- [ ] **Step 5: Commit** — `git commit -m "player: doba u taktu iz udaraca i promjena akorada"`

---

### Task 4: Tab — stupci i stranice

**Files:**
- Create: `app/src/lib/player/tab.ts`
- Test: `app/src/lib/player/tab.test.ts`

**Interfaces:**
- Consumes: `shapeFor` (Task 2 ne mijenja potpis), `Chord`, `Note`, `Layer`.
- Produces:
  - `export interface TabItem { t: number; str: number; text: string }`
  - `export interface TabLabel { t: number; text: string; flag: boolean }`
  - `export function tabItems(layer: Layer, src: { chords: Chord[]; notes: Note[]; bass: Note[]; beats: number[] }, t0: number, t1: number): { items: TabItem[]; labels: TabLabel[] }` — `chords` su već `playable`
  - `export const ZOOMS = [4, 8, 16] as const`
  - `export function tabPage(t: number, win: number): { t0: number; t1: number }` — stranica `[k·win − win, k·win + 2·win)` za `k = floor(t / win)`; komponenta preračunava stavke samo kad se `k` ili sloj promijeni

Akordi: stupci na udarcima u `[c.s, c.e)`, svaki drugi počevši od prvog udarca u akordu; akord bez udarca u sebi (ili bez udaraca uopšte) → jedan stupac na `c.s`; stupac daje po jednu stavku za svaku žicu s pragom ≠ null iz `shapeFor(c.c)`; akord bez hvata nema stupaca. Melodija/Bas: stavka na `n.s` za note sa `s` u `[t0, t1)`. Oznake: akordi sa `s` u `[t0, t1)`, `text` = oznaka, `flag` = `c.flag`; iste oznake idu u svim slojevima.

- [ ] **Step 1: Write the failing tests**

```ts
const chords = [{ c: "Am", s: 0, e: 2, sec: 0, flag: false, confirmed: true }, { c: "E", s: 2, e: 3, sec: 0, flag: true, confirmed: true }];
const beats = [0, 0.5, 1, 1.5, 2, 2.5];
test("akordi: stupac na svaku drugu dobu, hvat Am", () => {
  const { items, labels } = tabItems("akordi", { chords, notes: [], bass: [], beats }, 0, 3);
  expect([...new Set(items.map((i) => i.t))]).toEqual([0, 1, 2]);
  expect(items.filter((i) => i.t === 0).map((i) => [i.str, i.text])).toEqual([[1, "0"], [2, "2"], [3, "2"], [4, "1"], [5, "0"]]);
  expect(labels).toEqual([{ t: 0, text: "Am", flag: false }, { t: 2, text: "E", flag: true }]);
});
test("akordi bez udaraca: jedan stupac po akordu", () => {
  expect([...new Set(tabItems("akordi", { chords, notes: [], bass: [], beats: [] }, 0, 3).items.map((i) => i.t))]).toEqual([0, 2]);
});
test("bas: prag na početku note, samo u prozoru", () => {
  const bass = [{ s: 0.1, e: 0.4, p: 45, str: 1, fret: 0 }, { s: 5, e: 6, p: 47, str: 1, fret: 2 }];
  expect(tabItems("bas", { chords, notes: [], bass, beats }, 0, 3).items).toEqual([{ t: 0.1, str: 1, text: "0" }]);
});
test("tabPage i unazad", () => {
  expect(tabPage(9, 8)).toEqual({ t0: 0, t1: 24 });
  expect(tabPage(7.9, 8)).toEqual({ t0: -8, t1: 16 });
});
```

- [ ] **Step 2: Run, expect FAIL** — `npm --prefix app test -- tab`.
- [ ] **Step 3: Implement** `tab.ts`.
- [ ] **Step 4: Run, expect PASS**.
- [ ] **Step 5: Commit** — `git commit -m "player: stupci taba za akorde, melodiju i bas"`

---

### Task 5: Pamćenje sloja i vrata

**Files:**
- Create: `app/src/lib/player/view.ts`
- Test: `app/src/lib/player/view.test.ts`

**Interfaces:**
- Produces: `export interface NeckView { layer: Layer; hidden: boolean }`, `export function loadView(storage: Storage = localStorage): NeckView`, `export function saveView(v: NeckView, storage: Storage = localStorage): void`; ključ `guitarlab.vrat`; zadano `{ layer: "akordi", hidden: false }`.

- [ ] **Step 1: Write the failing tests** — sačuvaj pa učitaj vraća isto; pokvaren JSON, nepoznat sloj ili prazno → zadano (koristi isti lažni `Storage` kao `mixer` testovi, ako postoji, inače `Map`-omotač u testu).
- [ ] **Step 2: Run, expect FAIL**.
- [ ] **Step 3: Implement** `view.ts`.
- [ ] **Step 4: Run, expect PASS**.
- [ ] **Step 5: Commit** — `git commit -m "player: pamćenje sloja i sakrivenog vrata"`

---

### Task 6: Vrat gitare u playeru

**Files:**
- Create: `app/src/components/Fretboard.svelte`, `app/src/components/LayerSwitch.svelte`
- Modify: `app/src/screens/Player.svelte`

**Interfaces:**
- Consumes: `neckMarks`, `noteWindow`, `noteName`, `neckAria`, `layerEmpty` (Task 2); `loadView`, `saveView` (Task 5).
- Produces:
  - `LayerSwitch` props `{ layer: Layer; onchange: (l: Layer) => void; big?: boolean }` — tri `<button aria-pressed>` Akordi / Melodija / Bas, `role="group" aria-label="Šta prikazati na vratu i u tabu"`.
  - `Fretboard` props `{ layer: Layer; chord: string | null; win: { now: Note | null; next: Note[] } }` — SVG `viewBox="0 0 1000 230"`, `role="img"`, `aria-label={neckAria(...)}`.

Crtanje (prema platnu `Main`): nazivi žica x=12, y od 31 (e) do 201 (E) korak 34; pragovi skalirani kao na pravoj gitari (`x(f) = nut + L·(1 − 2^(−f/12)) / (1 − 2^(−15/12))`), prag 0 lijevo od sedla; oznake na 3, 5, 7, 9, 15 i dvostruka na 12; brojevi pragova 1, 3, 5, 7, 9, 12, 15 ispod. Akordi: `hvat` puni krem krug, `root` kvadrat, `obris` krug bez ispune, `x` znak × kod sedla. Melodija/Bas: `now` puni krug u boji sloja s `noteName`, `next[i]` obris u boji sloja s brojem `i + 1`. Ispod: jedna rečenica legende kao na platnu.

Player: stanje `view = loadView()`; `$effect` sprema na promjenu. Poslije teksta (`Lyrics`), prije `SongFlow`: red s `LayerSwitch` i dugmetom „Sakrij vrat“/„Prikaži vrat“ (ikona `visibility_off`/`visibility`), pa `Fretboard` ako nije sakriven; ako `layerEmpty(...)` vrati tekst, umjesto vrata ide panel s tim tekstom i dugmetom „Analiziraj“ kad je `!data.analiza` (postojeći `job("analiza")`). `chord` = `nn.now?.c ?? null`; `win` = `noteWindow(layer === "bas" ? data.bass : data.notes, time)`.

- [ ] **Step 1:** `npm --prefix app run check` prije izmjena (zeleno, baza).
- [ ] **Step 2: Implement** komponente i izmjenu playera.
- [ ] **Step 3: Run** — `npm --prefix app run check` → 0 grešaka i upozorenja; `npm --prefix app test` → zeleno; `npm --prefix app run build` → uspjeh.
- [ ] **Step 4: Commit** — `git commit -m "player: vrat gitare sa slojevima akordi, melodija i bas"`

---

### Task 7: Tab u playeru

**Files:**
- Create: `app/src/components/Tab.svelte`
- Modify: `app/src/screens/Player.svelte`

**Interfaces:**
- Consumes: `tabItems`, `tabPage`, `ZOOMS` (Task 4).
- Produces: `Tab` props `{ layer: Layer; chords: Chord[]; notes: Note[]; bass: Note[]; beats: number[]; time: number; onseek: (t: number) => void; height?: number }`.

SVG širine 1000, 6 linija (e gore, E dolje), oznake akorada iznad linija (`?` iza nesigurnih), trenutna pozicija okomita linija na x = 250. Stavke za `tabPage(time, win)` računa `$derived` koji zavisi samo od `k = floor(time / win)`, sloja i podataka; pomak je jedna `<g transform="translate(...)">` po vremenu (x = 250 + (t − time) · 1000 / win). Brojevi pragova na podlozi panela (da linija ne prolazi kroz broj). Dugmad „Približi“ / „Udalji“ (ikone `zoom_in`/`zoom_out`, `aria-label`) mijenjaju `win` kroz `ZOOMS` (zadano 8). Klik na SVG premota na `time + (x − 250) · win / 1000`. `aria-label`: „Tab koji teče, <sloj>“.

U playeru ide odmah ispod vrata; vidljiv i kad je vrat sakriven.

- [ ] **Step 1: Implement**.
- [ ] **Step 2: Run** — check, test, build kao u Task 6.
- [ ] **Step 3: Commit** — `git commit -m "player: tab koji teče, prati izabrani sloj"`

---

### Task 8: Fokus mod

**Files:**
- Create: `app/src/components/Fokus.svelte`
- Modify: `app/src/components/Transport.svelte` (dugme Fokus), `app/src/components/Lyrics.svelte` (prop `focus`), `app/src/screens/Player.svelte`

**Interfaces:**
- Consumes: `chordHint`, `noteHint`, `noteName`, `noteWindow` (Task 2); `downbeatPhase`, `beatInBar`, `beatsUntil`, `dobe` (Task 3); `Tab` (Task 7); `LayerSwitch` (Task 6).
- Produces:
  - `Transport` nova opcionalna prop `onfocus?: () => void`; kad postoji, poslije Play ide `<button>` s ikonom `fullscreen` i tekstom „Fokus“, `disabled` kao Play.
  - `Lyrics` nova prop `focus?: boolean` — bez naslova „Tekst“, veći slova.
  - `Fokus` props `{ data: PlayerData; chords: Chord[]; layer: Layer; onlayer: (l: Layer) => void; time: number; duration: number; playing: boolean; rate: number; loopA: number | null; loopB: number | null; phase: number; active: TokenRef | null; ontoggle: () => void; onstop: () => void; onseek: (t: number) => void }`.

Player: `focus = $state(false)`; `phase = $derived(downbeatPhase(data.beats, chords.map((c) => c.s)))`; `TransportBar onfocus={() => (focus = true)}`. `onkey`: kad je fokus otvoren i `e.key === "Escape"` (ne u input/select/textarea) → `stop()`: ako svira `tr.pause()`, `playing = false`, `time = tr.time()`, `focus = false`. Razmaknica ostaje postojeći jedini rukovalac (`toggle`), Fokus ne dodaje svoj. Kad je `focus`, Player renderuje `Fokus` (fiksni sloj `position: fixed; inset: 0; z-index` iznad svega, podloga #121819) — puni player ostaje u DOM-u, `Transport` i zvuk se ne diraju.

Sadržaj `Fokus` (prema platnu `Fokus`): gore naziv, „<tonalitet>, <tempo> BPM“, `LayerSwitch big`, „Petlja m:ss–m:ss, brzina N%“ (petlja samo kad je postavljena). Sredina: kartica **Sada** (akordi: `nn.now.c` + `chordHint`; melodija/bas: `noteName(win.now.p)` + `noteHint`, ili „–“), kartica **Sljedeće** (akordi: oznaka + „za “ + `dobe(beatsUntil(...))`, bez udaraca `za X s`; note: naziv + `noteHint`), „Doba X od 4“ (`beatInBar`, sakriveno kad je null). Pa `Tab` (veći), pa `Lyrics focus` ako ima teksta. Dolje: pauza/nastavi (`ontoggle`), stop (`onstop`, ikona `stop`), vrijeme, i natpis „Razmaknica: pauza, Esc: stop“ (kad je pauzirano: „Pauzirano“). Fokus se pri otvaranju fokusira na dugme pauze (`autofocus` preko `$effect`).

- [ ] **Step 1: Implement**.
- [ ] **Step 2: Run** — check, test, build.
- [ ] **Step 3: Commit** — `git commit -m "player: fokus mod s dobom u taktu, tabom i tekstom"`

---

### Task 9: Provjera u programu, dokumentacija

**Files:**
- Modify: `README.md` (odjeljak programa: vrat, tab, fokus), `CLAUDE.md` (Sljedeći korak 7: „urađeno 2026-12-0X na grani `faza7-vrat-fokus`“)

- [ ] **Step 1:** Cijeli paket: `.venv/Scripts/python.exe -m pytest -q`, `npm --prefix app test`, `npm --prefix app run check`, `npm --prefix app run build` — sve zeleno.
- [ ] **Step 2:** Pokreni `guitarlab-kopija` (`.claude/launch.json`, biblioteka kopija u scratchpadu; ako u njoj nema Bajage s `analysis.json` i trakama, kopiraj `training/Bajaga…` i `work/Bajaga…` u nju — samo u scratchpad). U ugrađenom pregledniku otvori Bajagu i provjeri:
  - sloj Akordi: hvat na vratu isti kao dijagram kartice „Sada“; Melodija i Bas pokazuju note dok svira; „Sakrij vrat“ ostavlja prekidač i tab;
  - tab teče, Približi/Udalji rade, klik premota; premotavanje unazad osvježi tab;
  - Fokus: dugme onemogućeno dok se trake učitavaju; u fokusu svira dalje bez prekida, razmaknica pauzira jednom, Esc vraća na puni player na istoj poziciji, petlja i brzina ostaju;
  - pjesma bez `analysis.json` (u kopiji): Melodija kaže „Pjesma još nije analizirana.“ s dugmetom Analiziraj;
  - konzola bez grešaka; snimak ekrana playera i fokusa za Elvisa.
- [ ] **Step 3:** Dopuni README i CLAUDE.md.
- [ ] **Step 4: Commit** — `git commit -m "faza 7: dokumentacija vrata, taba i fokus moda"`
