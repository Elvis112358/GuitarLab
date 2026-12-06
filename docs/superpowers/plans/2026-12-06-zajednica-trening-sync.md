# Sinhronizacija zajednice i treninga: plan implementacije

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Elvisove potvrđene pjesme se objavljuju u produkciji. Javne verzije i ispravke zajednice stižu u admin program, gdje Elvis odlučuje šta ulazi u `ground_truth`.

**Architecture:**
- **Server:**
  - YouTube link postaje obavezan i provjerava se preko YouTube oEmbed. Provjera je ubačena u `create_app` kao `verify_google`.
  - Nova admin ruta `GET /api/admin/izvoz` vraća verzije i ispravke promijenjene od zadatog vremena, bez korisnika koji su isključili trening.
- **Admin program:**
  - Povlači izvoz i čuva keš u `work/zajednica/`.
  - Uvozi verziju kao `training/<pjesma>/akordi.txt` + `izvor.json`.
  - Razlike na pjesmama koje već ima nudi kao prijedloge u editoru, preko postojeće rute `review/chord`.
- **Web:** prikazuje naslov YouTube videa i ima prekidač za trening.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy + Alembic, pytest; Svelte 5 + TypeScript, vitest, svelte-check.

**Spec:** `docs/superpowers/specs/2026-12-06-zajednica-trening-sync-design.md`

## Global Constraints
- Ništa sa servera ne ulazi u `ground_truth` ni u `akordi.txt` bez Elvisovog klika. TRUSTED služi samo za poredak.
- Tekst pjesme nikad ne ide u `ground_truth`, samo u `akordi.txt`.
- Sinan („Još uvek seća me sve na tebe“) se ne objavljuje kao potvrđena pjesma i ne prikazuje se u listi „Iz zajednice“. Poredi se po normalizovanom nazivu: mala slova, bez dijakritika (kao `server.doc.song_key`).
- Korisnik s `salje_ispravke = false` ne dolazi u izvoz. Zadano je `true` i to se ne mijenja.
- YouTube: format kao `_YOUTUBE`, ID videa je 11 znakova `[A-Za-z0-9_-]`. oEmbed: `https://www.youtube.com/oembed?url=<link>&format=json`, timeout 5 s.
  - 200 → sačuvaj `title`;
  - 401/404 → 400 „Video ne postoji ili nije javan“;
  - ostalo ili mrežna greška → 503 „Provjera YouTube linka nije uspjela, pokušaj ponovo“.
- Admin rute traže `require_admin`. Testovi servera koriste lažni YouTube provjerivač i nikad ne idu na mrežu.
- Audio nikad ne ide na server. Keš izvoza (`work/zajednica/`) se ne commita, a `izvor.json` se commita bez imena i emaila korisnika.
- Poruke korisniku su na bosanskom, kao u ostatku koda. Commit poruke završavaju sa `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Testovi:
  - `.venv\Scripts\python -m pytest -q` (cijeli paket);
  - web: `npx svelte-check --tsconfig ./tsconfig.json`, `npx vitest run` i `npm run build:web` + `npm run build` u `app/`.

## Review Focus
1. **Varijante YouTube linka:** `youtu.be/ID?si=…`, `youtube.com/shorts/ID`, `m.youtube.com/watch?v=ID&t=30`, `music.youtube.com/watch?v=ID&list=…`, `youtube.com/embed/ID` daju isti `youtube_id`. Link samo na playlistu (`/playlist?list=…`) je 400. Test u Task 1.
2. **YouTube nedostupan pri objavi:** 503 i verzija NIJE napravljena (ni pjesma ni revizija u bazi). Test u Task 1.
3. **Korisnik isključi trening poslije objave:** njegove verzije i ispravke nestaju iz sljedećeg izvoza, i kad je `od` stariji od promjene. Test u Task 2.
4. **Tekst koji bi parser pročitao kao red akorada** (npr. stih „E da“ ili „A E“): pretvaranje ne smije tiho promijeniti akorde. Ili prođe kroz parser s istim nizom akorada, ili uvoz odbije uz poruku. Test u Task 6.
5. **Uvoz pjesme čiji folder već postoji:**
   - isti `version_id` u `izvor.json` → stanje „izmijenjeno“ ili „uvezeno“, nikad drugi folder;
   - folder bez `izvor.json`, ili s drugim `version_id` → novi folder `<naziv> (2)` preko `unique_folder`.

   Test u Task 7.

---

### Task 1: YouTube obavezan i provjeren (server)

**Files:**
- Create: `server/youtube.py`, `server/migracije/versions/0002_youtube_provjera.py`, `tests/server/test_youtube.py`
- Modify:
  - `server/db.py` (`Version.youtube_id`, `Version.youtube_naslov`, `Correction.youtube_id`);
  - `server/main.py` (`create_app(..., verify_youtube=youtube_verifier)`, `app.state.verify_youtube`);
  - `server/routes/common.py` (`youtube` → obavezan i provjeren);
  - `server/routes/versions.py` (create/patch, `version_json` vraća `youtube_naslov`);
  - `server/routes/ispravke.py`;
  - `tests/server/conftest.py`, `tests/server/helpers.py` i svi testovi servera koji prave verzije ili ispravke bez linka.

**Interfaces:**
- Produces:
  - `server.youtube.video_id(url: str) -> str | None`
  - `server.youtube.youtube_verifier(url: str) -> str` (vraća naslov; baca `YoutubeMissing` / `YoutubeUnavailable`)
  - `server.routes.common.checked_youtube(request, body: dict, required: bool) -> tuple[str, str, str] | None` (link, id, naslov)
  - polja `youtube_id`, `youtube_naslov` u JSON-u verzije
- Test pomoć:
  - `tests.server.conftest.fake_youtube(url) -> str`: vraća `"Naslov <id>"`; za ID `"nepostoji01"` baca `YoutubeMissing`, za `"padaservis1"` baca `YoutubeUnavailable`;
  - `helpers.YT = "https://youtu.be/dQw4w9WgXcQ"`.

- [ ] **Step 1: Napisati testove koji padaju** u `tests/server/test_youtube.py`:
  - `test_video_id_variants`: svih 5 oblika iz Review Focus 1 daju isti ID; `https://www.youtube.com/playlist?list=PL1` daje `None`.
  - `test_create_requires_youtube`: `POST /api/versions` bez `youtube` vraća 400 i poruku koja sadrži „YouTube“.
  - `test_create_saves_id_and_title`: s `?si=` linkom vraća 201; `GET /api/versions/{id}` ima `youtube_id == "dQw4w9WgXcQ"` i `youtube_naslov == "Naslov dQw4w9WgXcQ"`.
  - `test_missing_video_400`: ID `nepostoji01` vraća 400 „Video ne postoji ili nije javan“.
  - `test_unavailable_503_creates_nothing`: ID `padaservis1` vraća 503; `GET /api/songs` vraća `{"pjesme": []}`.
  - `test_patch_rechecks`: PATCH s linkom `nepostoji01` vraća 400, a stari link ostaje.
  - `test_ispravka_requires_youtube`: `POST /api/ispravke` bez linka vraća 400.
- [ ] **Step 2:** `.venv\Scripts\python -m pytest -q tests/server/test_youtube.py`. Očekivano: FAIL (nema `server.youtube`).
- [ ] **Step 3: Implementacija.**
  - `youtube_verifier` koristi `urllib.request` s timeoutom 5 s i `User-Agent: GuitarLab` (bez ličnih podataka).
  - Kolone su nullable.
  - Migracija `0002` dodaje tri kolone (`op.add_column`, `down_revision` = `0001`).
  - `create_version` provjeri link prije bilo kakvog `db.add`.
  - Conftest `client` i `settings` koriste `verify_youtube=fake_youtube`.
  - `helpers.new_version` šalje `youtube=YT` ako ga pozivalac ne da.
- [ ] **Step 4:** `.venv\Scripts\python -m pytest -q tests/server`. Očekivano: sve prolazi, uključujući `test_upgrade_head_gives_exactly_the_models`.
- [ ] **Step 5: Commit** `server: YouTube link obavezan i provjeren (oEmbed), youtube_id i naslov, migracija 0002`.

### Task 2: Admin izvoz (server)

**Files:**
- Create: `server/routes/izvoz.py`, `tests/server/test_izvoz.py`
- Modify: `server/main.py` (router)

**Interfaces:**
- Consumes: `version_json`, `current_doc` (versions.py), `require_admin` (deps.py), `Version.youtube_id/naslov` (Task 1).
- Produces: `GET /api/admin/izvoz?od=<ISO>&kursor=<str>&limit=<1..100, zadano 50>` →
  - `{"verzije": [ {...version_json bez "uloga"/"moj_glas", "doc" s tekstom, "beat_map", "song": {id, naziv, izvodjac, kljuc}, "vlasnik": {id, ime, trusted}, "ispravke": [ids]} ], "ispravke": [ {id, version_id, user: {id, ime, trusted}, akordi, otisak, otisak_verzija, model_verzija, youtube, youtube_id, status, created} ], "do": "<ISO najnovije vrijeme>", "kursor": "<str>|null"}`.
  - Redoslijed verzija: trusted vlasnik prvo, pa `glasova` silazno, pa `updated` silazno.
  - Samo `javno = true`.

- [ ] **Step 1: Testovi koji padaju:**
  - `test_izvoz_only_admin`: Ana dobija 403, Elvis (`elvis@example.com`) 200;
  - `test_izvoz_since`: verzija ažurirana prije `od` ne dolazi, poslije dolazi;
  - `test_izvoz_skips_private_and_opted_out`: privatna verzija i verzija korisnika s `PATCH /api/me {"salje_ispravke": false}` ne dolaze; to važi i za njegove ispravke i kad je `od` stariji od promjene;
  - `test_izvoz_order`: trusted (`POST /api/admin/korisnici/{uid}`) prvo, pa po glasovima;
  - `test_izvoz_paging`: `limit=1` daje `kursor`, druga stranica vraća drugu verziju, a `do` je isti na obje;
  - `test_izvoz_doc_has_lyrics`: verzija s `tekst_javno: false` i dalje vraća tekst (izvoz je samo za admina).
- [ ] **Step 2:** `.venv\Scripts\python -m pytest -q tests/server/test_izvoz.py`. Očekivano: FAIL 404.
- [ ] **Step 3: Implementacija.**
  - Kursor je pomak (offset) kao tekst, nad istim redoslijedom.
  - `do` = najveći `updated`/`created` u cijelom skupu za taj `od`, a ne samo na stranici.
  - Bez `od` vraća sve.
- [ ] **Step 4:** `.venv\Scripts\python -m pytest -q tests/server`. Očekivano: PASS.
- [ ] **Step 5: Commit** `server: admin izvoz verzija i ispravki za trening (bez opt-out korisnika)`.

### Task 3: Web: naslov videa i prekidač za trening

**Files:**
- Create: `app/src/web/screens/Nalog.svelte`
- Modify: `app/src/web/types.ts` (`youtube_id`, `youtube_naslov`), `app/src/web/screens/Verzija.svelte` (link s naslovom), `app/src/web/components/WebNav.svelte` (ime postaje link `#/nalog`), ruter weba (`#/nalog`), `app/web/public/privatnost.html` (naziv mjesta prekidača)

**Interfaces:**
- Consumes: `GET/PATCH /api/me` (`salje_ispravke`).

- [ ] **Step 1:** vitest za čistu pomoć, ako se izdvoji (npr. `youtubeLabel(v)` → naslov ili link). Inače preskočiti i ledgerovati.
- [ ] **Step 2:** `Nalog.svelte`:
  - prekidač „Moje izmjene smiju se koristiti za učenje modela“, zadano uključen;
  - `PATCH /api/me`, a pri grešci se kvačica vraća (isti obrazac kao `setFlag` u `Verzija.svelte`).
- [ ] **Step 3:** U `privatnost.html` „u postavkama naloga“ postaje „na stranici Nalog (klik na svoje ime)“.
- [ ] **Step 4:** `npx svelte-check …`, `npx vitest run`, `npm run build:web`. Očekivano: 0 grešaka. Provjera u pregledniku (`web-dev`, lokalni server s `fake`/sqlite): prekidač mijenja vrijednost, a link s naslovom se vidi.
- [ ] **Step 5: Commit** `web: naslov YouTube videa na verziji, stranica Nalog s prekidačem za trening`.

### Task 4: Program: `izvor.json` i YouTube pri objavi

**Files:**
- Create: `desktop/izvor.py`, `tests/desktop/test_izvor.py`
- Modify:
  - `desktop/objava.py` (`song_payload` dodaje `youtube` iz `izvor.json`; `publish` ga šalje u `meta`; bez linka `ObjavaError("Dodaj YouTube link snimka")`);
  - `desktop/server.py` (`GET/POST /api/songs/{id}/youtube`);
  - `app/src/components/Objavi.svelte`, `app/src/lib/api.ts`;
  - `tests/desktop/test_objava.py` (postojeći testovi dobijaju link).

**Interfaces:**
- Produces:
  - `desktop.izvor.IZVOR = "izvor.json"`
  - `read_izvor(ref) -> dict`: `{}` ako ga nema
  - `write_izvor(ref, **fields) -> dict`: spaja i piše atomski. Ključevi: `youtube`, `server`, `version_id`, `revizija`, `youtube_id`, `youtube_naslov`, `vlasnik_id`; nepoznat ključ → `ValueError`.
  - Program ruta `POST /api/songs/{id}/youtube {"youtube": str}`: provjerava samo format (lokalno, regex kao server), a server provjerava postojanje pri objavi.

- [ ] **Step 1: Testovi koji padaju:**
  - `test_izvor_roundtrip_and_unknown_key`;
  - `test_publish_without_youtube_explains` (`ObjavaError`, poruka sadrži „YouTube“);
  - `test_publish_sends_youtube` (lažni server iz `test_objava` dobija `youtube`);
  - `test_youtube_route_rejects_bad_link` (400).
- [ ] **Step 2:** `.venv\Scripts\python -m pytest -q tests/desktop/test_izvor.py tests/desktop/test_objava.py`. Očekivano: FAIL.
- [ ] **Step 3:** Implementacija. Objavi dijalog dobija obavezno polje „YouTube link snimka“, popunjeno iz `GET …/youtube`. Dugme Objavi je neaktivno bez linka. Greška servera (400/503) se prikazuje u dijalogu.
- [ ] **Step 4:** `.venv\Scripts\python -m pytest -q tests/desktop`, `npx svelte-check …`, `npx vitest run`, `npm run build`. Očekivano: PASS.
- [ ] **Step 5: Commit** `program: YouTube link snimka u izvor.json, obavezan pri objavi`.

### Task 5: Program: „Objavi potvrđene“

**Files:**
- Create: `desktop/potvrdjene.py`, `tests/desktop/test_potvrdjene.py`
- Modify: `desktop/server.py` (samo admin: `GET /api/potvrdjene`, `POST /api/potvrdjene/objavi`), `app/src/screens/Biblioteka.svelte` (dugme i izvještaj), `app/src/lib/api.ts`

**Interfaces:**
- Consumes: `publish`, `published` (objava.py), `read_izvor` (Task 4), `list_songs`, `MJERNE` (ispod).
- Produces:
  - `desktop.potvrdjene.MJERNE = frozenset({"jos uvek seca me sve na tebe"})` (normalizovan naziv)
  - `normalize_title(s) -> str`
  - `confirmed_songs(settings) -> list[SongRef]`: `ground_truth/<folder>.json` s `reviewed: true`, bez mjernih
  - `publish_confirmed(settings, oblak, web_url) -> dict`: `{"objavljeno": [..], "azurirano": [..], "bez_linka": [..], "novija_na_serveru": [..], "greske": [{pjesma, poruka}]}`; svaka s `javno=True, tekst_javno=True`
  - `pending(settings, oblak) -> dict`: `{"nove": n, "za_azuriranje": n, "bez_linka": n}`; za ažuriranje je kad je lokalni doc različit od zadnje objavljenog (heš doc-a u `objava.json`)

- [ ] **Step 1: Testovi koji padaju:**
  - `test_confirmed_skips_unreviewed_and_sinan`;
  - `test_publish_confirmed_report`, s lažnim oblakom u kom 1 pjesma prolazi, 1 nema link i 1 dobija 409;
  - `test_pending_counts_changed_doc`, gdje se poslije objave izmijeni nacrt i `za_azuriranje == 1`.
- [ ] **Step 2:** `.venv\Scripts\python -m pytest -q tests/desktop/test_potvrdjene.py`. Očekivano: FAIL.
- [ ] **Step 3: Implementacija.**
  - `_remember` u `objava.py` dodaje `doc_hash` (sha256 JSON-a doc-a sa `sort_keys`).
  - Rute postoje samo kad je `not rt.korisnik`.
  - Biblioteka pokazuje „Objavi potvrđene (N)“ i izvještaj po grupama.
- [ ] **Step 4:** `.venv\Scripts\python -m pytest -q tests/desktop` + web provjere. Očekivano: PASS.
- [ ] **Step 5: Commit** `program: objava svih potvrđenih pjesama (bez Sinana) s izvještajem`.

### Task 6: Pretvaranje doc-a u `akordi.txt`

**Files:**
- Create: `tools/docchart.py`, `tests/test_docchart.py`

**Interfaces:**
- Consumes: `engine.chart.parse_chart`, `line_kind`, `engine.evaluate.is_chord_label`.
- Produces:
  - `tools.docchart.DocChartError(ValueError)`
  - `doc_to_chart(doc: dict) -> str`
  - `doc_chord_sequence(doc) -> list[str]`: oznake redom, bez praznih taktova, susjedni isti spojeni, kao `engine.chart._merge`

**Pravila:**
- Svaki dio počinje sa `[naziv]`.
- **Instrumentalni dio** (ili dio bez ijednog teksta): redovi `| A | B C |` po 4 takta.
- **Pjevani dio:** taktovi se grupišu u redove dok tekst reda ne pređe 40 znakova ili 4 takta.
  - Red teksta: tekstovi taktova spojeni jednim razmakom. Takt bez teksta dobija razmake širine `max(4, dužina akorada + 1)`.
  - Red akorada: prvi akord takta stoji iznad početka teksta takta. Ostali akordi su raspoređeni jednako po širini takta, uz bar jedan razmak između akorada; ako nema mjesta, takt se proširi razmacima u redu teksta.
- **Provjera na kraju:** `parse_chart(text)` mora dati `[c.label for c in chart.chords] == doc_chord_sequence(doc)`, a svaki red teksta mora imati `line_kind == "lyric"`. Inače `DocChartError("Red N: …")`.
- Nepoznat akord (`not is_chord_label`) → `DocChartError` s oznakom.

- [ ] **Step 1: Testovi koji padaju:**
  - `test_roundtrip_simple` (doc iz `tests/server/helpers.doc()`);
  - `test_instrumental_part_uses_bar_lines`;
  - `test_multi_chord_bar_columns`;
  - `test_bar_without_lyrics_keeps_chords`;
  - `test_ambiguous_lyric_rejected` (stih „A E“ → `DocChartError`);
  - `test_unknown_chord_rejected` („Xyz“);
  - `test_roundtrip_from_publish`: `build_doc` iz `tests/desktop/test_objava` podataka → `doc_to_chart` → isti niz.
- [ ] **Step 2:** `.venv\Scripts\python -m pytest -q tests/test_docchart.py`. Očekivano: FAIL.
- [ ] **Step 3:** Implementacija.
- [ ] **Step 4:** Isti test, pa cijeli paket. Očekivano: PASS.
- [ ] **Step 5: Commit** `tools: doc verzije sa servera → akordi.txt (provjera kroz parser)`.

### Task 7: Program: povlačenje, lista i uvoz

**Files:**
- Create: `desktop/zajednica.py`, `tests/desktop/test_zajednica.py`
- Modify: `desktop/server.py` (samo admin)

**Interfaces:**
- Consumes: `oblak.request` (GET `/api/admin/izvoz`), `doc_to_chart` (Task 6), `write_izvor`/`read_izvor` (Task 4), `MJERNE`/`normalize_title` (Task 5), `unique_folder`, `list_songs`, `published`.
- Produces:
  - `desktop.zajednica.state_dir(rt) -> Path` = `rt.data / "work" / "zajednica"`
  - `pull(oblak, dir) -> dict`: sve stranice od zadnjeg `do`; keš `verzije/<id>.json`, `ispravke/<id>.json`, `stanje.json {"<server>": {"do": ..., "odbaceno": [ids]}}`; vraća `{"nove": n, "ukupno": n}`
  - `items(settings, oblak, dir) -> list[dict]`: po verziji `{version_id, naziv, izvodjac, vlasnik: {ime, trusted}, glasova, youtube, youtube_naslov, revizija, ispravki, stanje, song_id_lokalno}`. `stanje` je `novo | izmijenjeno | uvezeno | odbaceno`; lokalna veza je `izvor.json` (uvezene) ili `objava.json` (svoje). Mjerne pjesme su izostavljene, redoslijed kao u izvozu.
  - `import_version(settings, dir, version_id) -> SongRef`: izvor `training`; `akordi.txt`, `izvor.json` (bez imena i emaila); ispravke te verzije u `work/zajednica/ispravke/` ostaju; `DocChartError` → `ValueError` s porukom.
  - `dismiss(dir, server, version_id)`
- Rute:
  - `POST /api/zajednica/povuci`
  - `GET /api/zajednica`
  - `POST /api/zajednica/{vid}/uvezi` → `{"song_id": …}`
  - `POST /api/zajednica/{vid}/odbaci`
  - Bez prijave: 409 „Poveži nalog“. Ne-admin nalog: 403 sa servera se prosljeđuje.

- [ ] **Step 1: Testovi koji padaju** (lažni oblak vraća pripremljene stranice izvoza):
  - `test_pull_pages_and_remembers_do`;
  - `test_items_states` (novo; uvezeno; izmijenjeno kad je revizija veća od `izvor.json`; svoja pjesma preko `objava.json`);
  - `test_items_hide_sinan`;
  - `test_import_writes_chart_and_izvor_without_names`;
  - `test_import_existing_folder` (Review Focus 5);
  - `test_import_bad_doc_explains`;
  - `test_dismiss_persists`.
- [ ] **Step 2:** `.venv\Scripts\python -m pytest -q tests/desktop/test_zajednica.py`. Očekivano: FAIL.
- [ ] **Step 3:** Implementacija.
- [ ] **Step 4:** `.venv\Scripts\python -m pytest -q tests/desktop`. Očekivano: PASS.
- [ ] **Step 5: Commit** `program: povlačenje izvoza zajednice, lista i uvoz u training/`.

### Task 8: Program: prijedlozi iz zajednice za lokalnu pjesmu

**Files:**
- Create: `desktop/prijedlozi.py`, `tests/desktop/test_prijedlozi.py`
- Modify: `desktop/objava.py` (`bar_chord_refs`), `desktop/server.py` (samo admin)

**Interfaces:**
- Consumes: `song_payload`, `song_draft`, `bar_starts`, `_parts` (objava.py); keš verzije iz Task 7; postojeća ruta `POST /api/songs/{id}/review/chord {k, label}`.
- Produces:
  - `desktop.objava.bar_chord_refs(chords, starts) -> list[list[int | None]]`: indeks akorda nacrta za svaku oznaku u `_chords_per_bar`; `None` za akord koji „zvuči od prije“ ili za spojeni duplikat.
  - `desktop.prijedlozi.proposals(ref, server_version) -> dict`:
    - `{"struktura_ista": bool, "prijedlozi": [{dio, takt, od_s, stari: [..], novi: [..], izmjene: [{k, label}] | null, rucno: bool}], "tekst_servera": str | null}`;
    - automatski (`izmjene`) samo kad je broj akorada u taktu isti i svaki mijenjani ima indeks;
    - inače `rucno: true`;
    - kad se broj dijelova ili taktova razlikuje: `struktura_ista: false`, prazni prijedlozi i `tekst_servera = doc_to_chart(...)` za ručno poređenje.
  - `set_base(ref, server_version)`: upisuje serversku reviziju u `izvor.json` ili `objava.json` (`revizija`), da sljedeća objava ne dobije 409.
- Rute:
  - `GET /api/songs/{id}/zajednica/prijedlozi`
  - `POST /api/songs/{id}/zajednica/osnova`

- [ ] **Step 1: Testovi koji padaju** (podaci iz `test_objava`):
  - `test_same_doc_no_proposals`;
  - `test_label_change_maps_to_k` (takt `["C","G"]` → `["C","Em"]` daje `izmjene == [{"k": idx_G, "label": "Em"}]`);
  - `test_count_change_is_manual`;
  - `test_sounding_chord_is_manual`;
  - `test_structure_mismatch_gives_text`;
  - `test_set_base_unblocks_publish` (poslije `set_base` objava šalje `osnova` = serverska revizija).
- [ ] **Step 2:** `.venv\Scripts\python -m pytest -q tests/desktop/test_prijedlozi.py`. Očekivano: FAIL.
- [ ] **Step 3:** Implementacija.
- [ ] **Step 4:** `.venv\Scripts\python -m pytest -q`. Očekivano: PASS.
- [ ] **Step 5: Commit** `program: razlike sa serverom kao prijedlozi po taktu (automatski kad je ista struktura)`.

### Task 9: Program UI: „Iz zajednice“ i panel prijedloga u editoru

**Files:**
- Create: `app/src/screens/Zajednica.svelte`, `app/src/lib/zajednica.ts`, `app/src/lib/zajednica.test.ts`, `app/src/components/editor/ZajednicaPanel.svelte`
- Modify: `app/src/lib/router.ts` (+ test), `app/src/components/Nav.svelte` (stavka samo za admina), `app/src/screens/Editor.svelte` (panel kad postoje prijedlozi), `app/src/lib/api.ts`

**Interfaces:**
- Consumes: rute iz Task 7 i 8, postojeća `review/chord`.
- Produces: `app/src/lib/zajednica.ts`:
  - `filterItems(items, f: {trusted: boolean, minGlasova: number, samoMoje: boolean, samoIspravke: boolean, stanja: string[]})`
  - `stanjeLabel(stanje) -> string`

- [ ] **Step 1: vitest koji pada:**
  - `filterItems` čuva redoslijed sa servera i primjenjuje svaki filter;
  - `stanjeLabel` za sva 4 stanja;
  - ruter prepoznaje `#/zajednica`.
- [ ] **Step 2:** `npx vitest run src/lib/zajednica.test.ts src/lib/router.test.ts`. Očekivano: FAIL.
- [ ] **Step 3: Ekran „Iz zajednice“.**
  - Dugme „Povuci“, filteri i tabela: pjesma, vlasnik s oznakom TRUSTED, glasovi, naslov videa kao link, stanje.
  - Akcije: „Uvezi“ (pa poruka „Dodaj mp3 po linku u folder…“ s putanjom), „Pregledaj izmjene“ (vodi u editor), „Odbaci“.
- [ ] **Step 4: Panel u editoru.**
  - Lista prijedloga: stari precrtan, novi istaknut.
  - Poslušaj (seek na `od_s`), Usvoji (redom `review/chord` za svaku `izmjenu`), Odbij (samo lokalno skriva).
  - Za `rucno: true` piše „Ručno u Uredi tekst i akorde“.
  - Kad je sve riješeno, dugme „Završi pregled izmjena“ zove `…/zajednica/osnova`.
  - Za `struktura_ista: false`: tekst servera u polju samo za čitanje.
- [ ] **Step 5:** `npx svelte-check …`, `npx vitest run`, `npm run build`. Provjera u pregledniku na kopiji u scratchpadu (`guitarlab-kopija`), s lokalnim serverom i lažnim izvozom. Očekivano: 0 grešaka, a uvoz i usvajanje rade.
- [ ] **Step 6: Commit** `program: ekran Iz zajednice i prijedlozi zajednice u editoru`.

### Task 10: Dokumentacija i završna provjera

**Files:**
- Modify: `README.md` (tok: objava potvrđenih, Iz zajednice, `izvor.json`), `CLAUDE.md` (Sljedeći korak: urađeno), `docs/hosting.md` (YouTube provjera ide sa servera prema youtube.com)

- [ ] **Step 1:** Dopuniti dokumentaciju.
- [ ] **Step 2:** Cijeli paket: `.venv\Scripts\python -m pytest -q`, pa u `app/`: `npx svelte-check --tsconfig ./tsconfig.json`, `npx vitest run`, `npm run build`, `npm run build:web`. Očekivano: sve prolazi.
- [ ] **Step 3: Commit** `docs: sinhronizacija zajednice i treninga`.
