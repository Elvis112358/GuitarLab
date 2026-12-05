# GuitarLab: backend, desktop aplikacija i agent za trening modela

## Kontekst
Prva verzija dizajna je gotova. Elvis želi plan za server (s prijavom preko Google naloga) i sve što dizajn traži sa serverske strane. Analiza muzike je zahtjevna, pa treba da radi na računaru korisnika, a ne na našem serveru, da hosting bude jeftin. Poslije toga dolazi agent koji uči model na 10 pjesama s provjerenim akordima i tekstom.

Odluke (2026-12-05): **FastAPI + Postgres** za server, **pywebview** za desktop, agent **sam podešava i trenira**, a Elvis prihvata ili odbija rezultat. Kod mijenja samo uz Elvisovo odobrenje.

## 0. Izmjena (Elvis, 2026-12-05, revidirano isti dan)
- **Web aplikacija (hostana)** za sve: čitanje, Zajednica, mobitel/tablet, sviranje uz svoj snimak. Google web OAuth. Analiza iz mp3 samo uz instaliran program: web stranica ga zove na 127.0.0.1, a bez njega nudi preuzimanje.
- **GuitarLab za računar** (opcionalna instalacija za korisnike): Python engine, razdvajanje traka (Demucs; becruily za gitaru kad je glavni instrument), akordi, biblioteka s trakama na disku (karaoke, backing track). Nema TypeScript enginea ni Demucsa u pregledniku.
- **Elvisova admin verzija** je isti program + pregled, trening, poređenje verzija modela i odobravanje ispravki korisnika.
- **Model se ažurira po manifestu** (`models/manifest.json`), odvojeno od ažuriranja programa.
- Ispravke korisnika idu na server kao podaci za trening: akordi, vremena i otisak zvuka (chroma + bas po okviru), uz verziju modela. TRUSTED vlasnik → odmah referenca; ostali → potencijalna referenca koju odobrava Elvis.
- YouTube link: čuva se uz verziju pjesme. Aplikacija ne preuzima zvuk i ne preporučuje konvertere; korisnik učita svoj fajl, a otisak zvuka provjeri verziju. Kasnije moguće: zvanični ugrađeni YouTube player, bez analize.
- Redoslijed: (1) program, Elvisova admin verzija; (2) korisnička verzija s instalacijom i manifestom; (3) server i web aplikacija.
- Sekcije 1–3 ispod su starija verzija (desktop za sve, pywebview, loopback OAuth); važe samo gdje se ne kose s ovom.

## 1. Kako novi korisnik dobija model
- Model nije kod na serveru, nego **fajlovi s težinama** (ONNX): `htdemucs_6s` za razdvajanje traka (oko 100–200 MB) i naš model za akorde (nekoliko MB).
- Instalacija sadrži aplikaciju i engine, ali bez težina. Pri prvom pokretanju aplikacija pročita `models/manifest.json` sa servera (naziv, verzija, URL, sha256, veličina), skine fajlove u `%APPDATA%/GuitarLab/models` i provjeri hash. Ekran: „Preuzimam modele za analizu (180 MB), jednom.“
- Fajlovi stoje na jeftinom statičkom hostingu: Cloudflare R2 (bez naplate prometa) ili GitHub Releases. Server ih ne obrađuje.
- Analiza radi na korisnikovom računaru: `onnxruntime` s DirectML (Windows grafička kartica), a ako nema kartice, na procesoru (sporije, par minuta po pjesmi).
- Kad agent napravi bolji model i Elvis ga prihvati, objavimo novu verziju u manifestu. Aplikacija je skine pri sljedećem pokretanju. Stare analize ostaju dok korisnik ne klikne „Analiziraj ponovo“.
- Posjetilac bez desktop aplikacije (web) može samo čitati akorde s tekstom iz Zajednice. Analiza u pregledniku (ONNX/WebGPU) je kasnije.

## 2. Server (FastAPI + Postgres)
Server ne prima audio niti pokreće model. Služi za naloge, akorde s tekstom, saradnju i Zajednicu.

**Google prijava u desktop aplikaciji** (OAuth 2.0 za instalirane aplikacije):
1. Aplikacija otvori sistemski preglednik na Google prijavu s PKCE i preusmjerenjem na `http://127.0.0.1:<slučajni port>`.
2. Preuzme kod, zamijeni ga za Google ID token i pošalje ga na `POST /auth/google`.
3. Server provjeri token (`google-auth`, `aud` = naš client ID), napravi ili nađe korisnika i vrati naš access token (JWT, 15 min) i refresh token (30 dana, rotira se).
4. Aplikacija čuva refresh token u Windows Credential Manageru (`keyring`).
Nalog treba samo za Zajednicu i saradnju. Analiza i vježba rade bez prijave.

**Tabele:** `users`, `songs` (naziv + izvođač, jedna kartica u Zajednici), `versions` (vlasnik, tonalitet, BPM, javno/privatno, `lyrics_public` (vlasnik bira)), `version_docs` (dokument akorda s tekstom: dijelovi, taktovi, akordi, stihovi; JSON u ChordPro stilu, svaka izmjena je nova revizija), `beat_maps` (mreža taktova i kratki „otisak“ po taktu, chroma 12 brojeva, za poravnanje tuđeg snimka; iz njega se audio ne može vratiti), `collaborators`, `proposals` (verzija, takt/dio, stari i novi akord, obrazloženje, status), `comments` (vezani za dio ili takt), `votes` (za verzije, akorde i komentare), `collections`, `collection_items`, `notifications`.

**API (glavne rute):** `/auth/*`, `/me`, `/songs` (pretraga, top lista), `/versions/{id}` (čitanje, objava, `/doc`, `/revisions`, `/revert`), `/versions/{id}/proposals` (slanje; vlasnik usvaja, odbija ili bira između sukobljenih), `/collaborators` (poziv), `/comments`, `/votes`, `/collections`, `/notifications`, `/models/manifest`.

**Pravila na serveru:** samo vlasnik usvaja; kolaboratori ne glasaju o prijedlozima; usvajanje pravi novu reviziju; izmjene se vežu za taktove i dijelove, ne za sekunde; tekst ide javno samo ako je `lyrics_public`.

**Hosting:** jedan mali VPS (Hetzner) ili Fly.io s Postgresom, oko 5–10 € mjesečno. Migracije s Alembicom.

## 3. Desktop aplikacija (pywebview)
- Prozor prikazuje postojeći web dizajn. Python strana izlaže engine preko pywebview JS API-ja: `analyze(path)`, `progress(job)`, `align_recording(path, version_id)`.
- Engine iz skripti (`engine/analyze.py`, `fretboard.py`, `separate.py`) postaje paket s funkcijama i parametrima u jednoj konfiguraciji, bez tvrdo upisanih brojeva. To treba i agentu za trening.
- Lokalna biblioteka: SQLite i fajlovi u `%APPDATA%/GuitarLab` (stemovi, analize, korisnikovi snimci). Na server ide samo dokument akorda s tekstom i `beat_map`, nikad audio.
- „Tvoj snimak“: lokalno se izračuna mreža taktova i chroma po taktu, pa se DTW-om poravna s vlasnikovim `beat_map`.
- Pakovanje: PyInstaller + Inno Setup instalacija za Windows.

## 4. Agent za trening (samo na Elvisovom računaru, skriveni ekran „Trening“)
**Podaci:** `training/<pjesma>/audio.mp3` + `akordi.txt` u formatu editora (red akorda iznad teksta, `[Dio]`, `| Bm | F# |`). Akordi iznad teksta nemaju vrijeme, pa ih:
1. vežemo za riječi poravnanjem teksta s vokalom (isto kao u playeru), a instrumentalne taktove za mrežu taktova,
2. Elvis jednom pregleda poravnanje u ekranu Uredi tekst,
3. rezultat je `ground_truth/<pjesma>.json` s vremenom svakog akorda.

**Mjerenje (`eval.py`):** `mir_eval` tačnost akorada (korijen, dur/mol, septakordi), taktovi, granice dijelova. **Uvijek na pjesmi koju model nije vidio:** uči se na 9, mjeri na 10., i tako 10 puta. Cilj „isti rezultat kao provjereni akordi“ na pjesmama iz učenja ne znači ništa, jer model može zapamtiti tih 10 pjesama. Pravi cilj je tačnost na neviđenoj pjesmi.

**Petlja agenta:**
1. Podešavanje parametara postojećeg pristupa (šabloni, bas, Viterbi prelazi, tonalitet) s Optunom.
2. Fino učenje malog neuronskog modela za akorde na CQT-u razdvojenih traka, od unaprijed naučenog modela, uz transpoziciju u svih 12 tonaliteta (10 pjesama tako postaje 120 primjera).
3. Staje kad postigne cilj (npr. ≥ 85 % dur/mol na neviđenim pjesmama) ili kad se 5 krugova zaredom ne popravi.
4. Na kraju pokaže tabelu prije/poslije po pjesmi i A/B player. Elvis prihvata: model se izvozi u ONNX i ide u manifest (dio 1).
Ako agent misli da treba promijeniti kod, piše prijedlog i čeka Elvisovo odobrenje.

## 5. Guitar Pro kao drugi izvor provjerenih podataka (dodano 2026-12-05)
Elvis ima kod sebe zbirku Guitar Pro fajlova (mješano .gp3–5 i novije), skinutu ranije, vjerovatno besplatne transkripcije korisnika. Koriste se samo interno, za učenje i mjerenje; fajlovi se ne objavljuju niti dijele. Prije komercijalne upotrebe modela provjeriti licencu. Masovno preuzimanje sa sajtova ne pravimo.

**Zašto vrijedi:** GP fajl ima mnogo više od akorada: taktove, svaku notu gitare i basa s **žicom i pragom**, solo dionice i često nazive akorada. Iz toga učimo i mjerimo akorde, note (basic-pitch) i izbor žice/praga (`engine/fretboard.py`). Tekst s akordima ostaje drugi izvor, s tekstom i akordima koje je Elvis provjerio. **Oba izvora pune isti format `ground_truth`**, a agent uči na oba.

**Kako:**
1. **Čitanje:** `engine/sources/gp.py` čita .gp3/.gp4/.gp5 preko PyGuitarPro: tempo, taktovi (s raspisanim ponavljanjima), note po traci (žica, prag, MIDI, početak i trajanje u dobama), nazivi akorada. Novije .gpx/.gp se prvo pretvore u .gp5 (Guitar Pro ili TuxGuitar, skriptom ili ručno). Skripta `tools/gp_inventar.py` prođe Elvisovu zbirku i napravi spisak: naziv, izvođač, verzija, trake, ima li nazive akorada.
2. **Uparivanje s mp3:** GP fajl nema vremena konkretnog snimka. Iz GP nota napravimo chromu po dobama, iz mp3 chromu po udarcima, pa ih poravnamo DTW-om (kao „Tvoj snimak“). Rezultat je vrijeme svakog takta, akorda i note u snimku. Loše poravnanje (visok trošak puta, druga verzija pjesme) se odbaci ili pošalje Elvisu na pregled u playeru.
3. **Akordi:** nazivi iz GP-a, a gdje ih nema, izvedu se iz nota svih traka po taktu i označe kao „izvedeno“ (mjere se odvojeno, jer su manje pouzdani).
4. **Prošireni `ground_truth`:** uz `chords` i `beats` dolaze `downbeats` i `notes` (traka gitara/bas, s, e, midi, žica, prag) te `source: "gp" | "tekst"`.
5. **Mjerenje:** `eval.py` dobija note (`mir_eval.transcription`) i tačnost pozicija (ista žica i prag), uz izvještaj po izvoru.

## Redoslijed
1. Engine kao paket + konfiguracija parametara + `eval.py` (osnova za sve ostalo).
2. Format `akordi.txt`, parser i poravnanje u `ground_truth` (Elvis daje 10 pjesama).
2b. Guitar Pro izvor: inventar zbirke, čitač, poravnanje s mp3, prošireni `ground_truth` i `eval.py` (note, pozicije). Za pjesme iz zbirke Elvis daje mp3.
3. Agent za trening na oba izvora, prvo Optuna, onda fino učenje (akordi, pa note i pozicije).
4. Desktop ljuska (pywebview), lokalna biblioteka, preuzimanje modela po manifestu.
5. Server: Google prijava, verzije i revizije, pa prijedlozi, komentari, glasovi, kolekcije, obavještenja.
6. Tvoj snimak (beat_map + DTW).
Svaka faza dobija zaseban detaljan plan prije kodiranja. CLAUDE.md dopuniti odlukama iz ovog plana.

## Provjera
- Engine: `python -m engine analyze test.mp3` daje isti `analysis.json` kao stare skripte na testnoj pjesmi.
- `eval.py` na testnoj pjesmi s ručnim `ground_truth` vraća tabelu tačnosti.
- Agent: jedan kratak krug na 3 pjesme završi i pokaže tabelu prije/poslije.
- Desktop: čista Windows mašina bez Pythona; instalacija, preuzimanje modela, analiza pjesme.
- Server: pytest za prijavu (lažni Google token), usvajanje i sukobe prijedloga, prava pristupa; ručno prijava preko Googlea iz aplikacije.
