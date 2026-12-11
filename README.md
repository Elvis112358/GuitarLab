# GuitarLab

Softver za gitariste: učitaš pjesmu (mp3/wav), a dobiješ razdvojene trake (gitara, bas, vokal…), akorde s dijagramima hvatova, tonove na vratu gitare uživo i tabulaturu melodije i basa.

## Kako radi

```
mp3 ──► 1. razdvajanje ──► 2. analiza ──────────────► 3. gitara ─────► 4. prikaz
        HT-Demucs 6s       akordi, tonalitet, tempo     pozicije na       vrat gitare,
        (gitara, bas,      melodija vokala              vratu, tab        dijagrami akorada,
        vokal, ...)        bas linija                   (min. putovanje)  tab, player
```

| Korak | Sada (prototip) | Cilj |
|---|---|---|
| Razdvajanje | `engine/separate_dsp.py`: obrada signala (HPSS, sredina/strane, opsezi) | `demucs-onnx` s modelom `htdemucs_6s` (zasebna gitarska traka) |
| Akordi | chroma + šabloni + Viterbi (`engine/analyze.py`) | `madmom` CNN/CRF prepoznavanje akorada, šabloni kao rezerva |
| Tempo/takt | `librosa.beat` | `madmom` DBN beat/downbeat tracker (prepoznaje i prvi udarac u taktu) |
| Melodija / note | `librosa.pyin` na vokalu (monofono) | `basic-pitch` (polifono, audio → MIDI) na gitarskoj i vokalnoj traci |
| Tab | DP izbor žice/praga s minimalnim pomjeranjem ruke (`engine/fretboard.py`) | isto + pravila za hvatove, izvoz u Guitar Pro (`PyGuitarPro`) / MusicXML |
| Prikaz | `web/viewer.html` (canvas, bez biblioteka) | web aplikacija; tab renderovanje preko `alphaTab` |

## Paketi

- **demucs-onnx**: HT-Demucs preko ONNX-a, samo numpy + onnxruntime (bez PyTorcha); podržava `htdemucs_6s` s gitarom i klavirom. Modeli se skidaju s Hugging Face. Gitarska traka u 6s modelu je eksperimentalna („okay“ kvaliteta), klavir je slabiji.
- **basic-pitch** (Spotify): audio → MIDI, polifono, s pitch bendovima. Najbolje radi na jednom instrumentu, zato ide na razdvojenu gitaru. Podržava Python 3.7–3.11.
- **madmom**: beat, downbeat, tempo, tonalitet i prepoznavanje akorada (CNN/deep chroma).
- **librosa**, **soundfile**, **numpy/scipy**: osnovna obrada.
- **PyGuitarPro**: izvoz u .gp5.

Zbog `basic-pitch` i `madmom` koristi **Python 3.11**.

## Pokretanje

Treba Python 3.11 (npr. `uv venv --python 3.11 .venv`).

```bash
uv pip install --python .venv/Scripts/python.exe -r requirements-dev.txt   # osnovno + pytest
.venv\Scripts\python -m engine analyze pjesma.mp3 --work work/pjesma   # -> work/pjesma/analysis.json
.venv\Scripts\python build_viewer.py work/pjesma/analysis.json out/index.html
.venv\Scripts\python -m pytest                                          # testovi
```

Otvori `out/index.html`, klikni „Učitaj mp3“ i sviraj. Već razdvojene trake: `python -m engine analyze-stems work/pjesma/stems`. Parametri analize su u `engine/config.py`; izmjene se daju kao JSON preko `--config cfg.json` (npr. `{"chords": {"bass_weight": 0.4}}`).

### Program za računar (admin verzija)

Jedan program za sve pjesme: biblioteka, razdvajanje traka i analiza u pozadini, player s mikserom (karaoke, backing track) i pregled akorada. Treba `.venv` s `requirements-dev.txt` (FastAPI, uvicorn), `.venv-sep` za razdvajanje traka i Node.js za frontend.

- **Windows, instalacija „GuitarLab Admin“** (preporučeno): `python -m tools.paket --admin --server-url https://guitarlab-production.up.railway.app --web-url https://guitarlab-6en.pages.dev` pravi `build/GuitarLab-Admin-<verzija>-setup.exe` (2 MB: `admin.json` i ikona). Prečica pokreće kod i `.venv` iz repoa u vlastitom prozoru, bez konzole, na portu **47801**, pa radi istovremeno s instaliranom korisničkom verzijom (47800). Pri startu izgradi frontend ako je kod noviji; kad je na GitHubu noviji `main`, traka nudi „Povuci najnoviji kod“ (`git pull --ff-only` samo kad je repo čist i na `main`, pa restart). Log: `%LOCALAPPDATA%\GuitarLab\logs\guitarlab-admin.log`. Ako uv napravi `.venv\Scripts\pythonw.exe` kao konzolni, `tools.paket --admin` ga zamijeni pravim (inače bi prečica otvarala konzolu). „O programu“ (verzija u navigaciji) pokazuje verziju, commit i izmjene.
- **Windows iz terminala:** `GuitarLab.cmd` u korijenu repoa (isti program, uz prozor konzole s logom; `GuitarLab.cmd --preglednik` ga otvara u pregledniku na `http://127.0.0.1:47801/`).
- **Mac:** `GuitarLab.command` (isto, s `.venv/bin/python`).
- Oba pokretača vežu program za produkciju (server `https://guitarlab-production.up.railway.app`, web `https://guitarlab-6en.pages.dev`), osim ako su `GUITARLAB_SERVER` / `GUITARLAB_WEB` već postavljeni (npr. za lokalni test servera).
- Ručno: `.venv\Scripts\python -m desktop [--port 47801] [--settings guitarlab.json] [--preglednik] [--no-browser] [--admin-json …]`. Bez `--preglednik` program se otvara u vlastitom prozoru (pywebview); `--no-browser` je samo server. Ako program već radi, njegov prozor dođe naprijed. Ovako, bez `GUITARLAB_SERVER` i `GUITARLAB_WEB`, nalog i objava se ne prikazuju.

**Player za sviranje** (faza 7, isto u admin i korisničkoj verziji):
- **Vrat gitare** (0–15. prag, do 17. kad analiza stavi melodiju više) s jednim slojem: **Akordi** (hvat kao na kartici „Sada“, korijen kao kvadrat, ostali tonovi akorda kao obrisi), **Melodija** ili **Bas** (note koje sada zvuče kao puni krug, sljedeće dvije s brojem). Note, žica i prag dolaze iz `analysis.json` (`notes`, `bass`: `p` stvarni ton, `gp` ton na gitari); bez analize sloj to kaže i nudi Analiziraj. Vrat se može sakriti; izbor sloja i vrata se pamti.
- **Tab koji teče** prati isti sloj: akordi kao stupci brojeva na svaku drugu dobu, note kao pragovi; Približi/Udalji (4, 8, 16 s), klik premota.
- **Fokus** (dugme pored Play): sada / sljedeće (za akorde „za N doba“), doba u taktu, tab i tekst preko cijelog prozora; zvuk, petlja i brzina se ne prekidaju. Razmaknica je pauza, Esc ili stop vraća na puni player na istom mjestu. Prva doba u taktu se procjenjuje iz promjena akorada (4/4).
- Slojevi su nabrojani samo u `app/src/lib/player/layers.ts`; novi sloj (npr. polifona gitara) je jedna stavka tamo. Šta treba za bolju melodiju i bas: `docs/trening-modela/README.md`.

Frontend je u `app/` (Svelte; razvoj i licence u `app/README.md`). Izvori pjesama su u `guitarlab.json` (ne commita se; primjer `guitarlab.example.json`): `training/`, `training/batch2/` i „Moje pjesme“ u `Dokumenti/GuitarLab`, gdje idu pjesme dodane prevlačenjem. Server sluša samo 127.0.0.1 i prima zahtjeve samo sa svoje stranice.

### Korisnička verzija (instalacija)

Isti program, za korisnike: instalira se bez Pythona i Node.js, sam skine modele i javi novu verziju. Nema pregleda akorada ni ground trutha; becruily se ne skida (nema licencu za korisnike), pa gitaru daje Demucs. Iz repozitorija se proba s `python -m desktop --korisnik` (podaci u `%LOCALAPPDATA%\GuitarLab`, ili u folderu iz `GUITARLAB_DATA`).

- **Modeli** (`desktop/modeli.py`): program čita `manifest.json` (verzija modela, parametri akorada `engine/verzije/vN.json`, fajlovi s URL-om, sha256 i veličinom), skine šta fali u `<podaci>/models` i provjeri sha256; prekinuto preuzimanje se nastavlja. Folder za objavu: `python -m tools.objavi_modele --base-url https://<hosting>/modeli/<verzija> --model <verzija>` (piše `out/objava-modela/`; sadržaj se postavi na hosting tako da je svaki fajl na `<base-url>/<naziv>`).
- **Nova verzija programa** (`desktop/azuriranje.py`): program najviše jednom dnevno pročita `program.json`; korisnik klikne Preuzmi, pa „Instaliraj i zatvori program“ (Inno Setup tiho preko stare verzije, pa ponovo pokrene program).
- **Verzije** (`tools/verzija.py`): `python -m tools.verzija patch|minor --novo "…" [--novo "…"]` digne `desktop/__version__` i upiše izmjene u `desktop/izmjene.json` (vidi „O programu“).
- **Pakovanje** (`tools/paket.py`): `python -m tools.paket [--manifest-url <url manifesta>] [--program-url <url program.json>] [--izdanja-url <url foldera s instalacijom>]` (zadani URL-ovi su izdanje `kanal` na GitHubu) pravi `build/GuitarLab/` (samostalni Python 3.11 iz `uv`-a s paketima iz `requirements-korisnik.txt`, kod, `app/dist`, `korisnik.json`) i, uz Inno Setup 6, `build/GuitarLab-<verzija>-setup.exe` (+ `build/program.json`). Prečica pokreće `python\pythonw.exe -E -s -m desktop` (vlastiti prozor, bez konzole, log u `%LOCALAPPDATA%\GuitarLab\logs\guitarlab.log`); nova verzija se instalira preko stare (isti AppId). Objava: `python -m tools.objavi_program` (vidi `docs/hosting.md`, „Objava programa“). Mac: isti alat pravi `GuitarLab.app` i `.dmg` (neprovjereno, bez potpisa).
- **Hosting: GitHub Releases** (javni repozitorij `<vlasnik>/<repo>`):
  - izdanje `kanal`: `manifest.json` i `program.json`, pa su `--manifest-url https://github.com/<vlasnik>/<repo>/releases/download/kanal/manifest.json` i `--program-url …/kanal/program.json` stalni;
  - izdanje `modeli-<verzija>`: fajlovi iz `out/objava-modela/` (`--base-url https://github.com/<vlasnik>/<repo>/releases/download/modeli-<verzija>`);
  - izdanje `v<verzija>`: instalacija (`--izdanja-url https://github.com/<vlasnik>/<repo>/releases/download/v<verzija>`).
  Pri objavi se u izdanju `kanal` zamijene `manifest.json` ili `program.json` (staro izdanje modela ostaje, pa program koji ga je već skinuo radi i dalje).
- ffmpeg nije u instalaciji (2026-12-11): mp3 čita libsndfile, trake piše soundfile; `tools.paket` izbaci i zaglavlja PyTorcha i pakete koje program ne učitava (`PRUNE`).

### Server (faza 6a)

Hostani dio za naloge, verzije akorada s tekstom, saradnju i Zajednicu (`server/`, FastAPI + SQLAlchemy + Alembic). Ne prima audio i ne pokreće model. Paketi: `pip install -r requirements-server.txt`.

- Pokretanje: `python -m server` (primijeni migracije pa sluša lokalno na 127.0.0.1:8000; na hostingu adresu i port daju `GUITARLAB_HOST` i `PORT`); `python -m server migriraj` samo migrira bazu. Podešavanja iz okruženja: `GUITARLAB_DB` ili `DATABASE_URL` (Postgres; `postgresql://…` ide preko psycopg; zadano SQLite), `GUITARLAB_SECRET` (≥ 32 znaka), `GOOGLE_CLIENT_ID`, `WEB_ORIGIN` (CORS), `GUITARLAB_ADMINS` (emailovi admina).
- Rute (`server/routes/`): prijava Google ID tokenom → access JWT (15 min) i refresh token (30 dana, rotira se; ponovna upotreba poništi sve tokene), `/api/me`; verzije s revizijama (`/api/versions`, `/doc`, `/revisions`, `/revert`) i Zajednica (`/api/songs`: jedna kartica po pjesmi, verzije po glasovima); kolaboratori i prijedlozi po taktu (usvaja samo vlasnik, zastario prijedlog je 409); glasovi, komentari, kolekcije, obavještenja; ispravke za trening (`/api/ispravke`: akordi i vremena + otisak zvuka chroma/bas, TRUSTED odmah referenca) i admin pregled (`/api/admin/ispravke`, `/api/admin/korisnici/<id>`). Tuđe privatno je 404.
- **YouTube link** je obavezan za novu verziju, njenu izmjenu i ispravku. Server izvuče ID videa (`youtu.be`, `watch?v=`, `shorts`, `embed`, `live`, `music.youtube.com`) i provjeri preko YouTube oEmbed (bez ključa) da video postoji i javan je; čuva `youtube_id` i naslov videa. Nepostojeći video je 400, a kad YouTube ne odgovori, 503 i ništa se ne upisuje.
- **Admin izvoz** (`GET /api/admin/izvoz?od=…&kursor=…&limit=…`): javne verzije (trenutni doc s tekstom, `beat_map`, YouTube) i ispravke s otiskom, osim korisnika koji su isključili korištenje za trening. Redoslijed je redom izmjena, a `kursor` je ključ zadnje poslate stavke: program ga čuva i sljedeći put nastavlja od njega, pa se verzija izmijenjena usred povlačenja ne preskoči. Zadnja stranica (`vise: false`) nosi `aktivne` (verzije s glasovima i TRUSTED, ispravke): program po njoj briše iz keša ono što je korisnik isključio ili sakrio i sam slaže poredak (TRUSTED, glasovi, novije). Keš je odvojen po serveru.
- Nova migracija poslije izmjene `server/db.py`: `alembic -c server/alembic.ini revision --autogenerate -m "opis"` (baza iz `GUITARLAB_DB`).
- Testovi: `python -m pytest tests/server` (SQLite u memoriji, lažna Google provjera).
- **Hosting:** Railway (server + Postgres, `Dockerfile`) i Cloudflare Pages (web); korak po korak u [docs/hosting.md](docs/hosting.md). GitHub Actions (`.github/workflows/testovi.yml`) pokreće testove servera i weba na svakom pushu.

### Program ↔ server (faza 6b)

- **Adrese:** `server_url` i `web_url` u `korisnik.json` (`tools.paket --server-url … --web-url …`) ili `GUITARLAB_SERVER` / `GUITARLAB_WEB` (admin). Bez njih nalog i objava se ne prikazuju.
- **Nalog:** „Poveži nalog“ otvori web stranicu `<web_url>/#/povezi-program?port=<port>` (web aplikacija, faza 6c). Web od servera dobije zaseban refresh token za program (`POST /api/auth/program`) i preda ga programu (`POST http://127.0.0.1:<port>/api/nalog`). Program ga odmah zamijeni i čuva samo u `<podaci>/nalog.json`. Web smije zvati samo `GET /api/ping`, `GET /api/nalog` i `POST /api/nalog`, i to samo s porijekla `web_url` (CORS + Private Network Access).
- **Objava** (dugme Objavi u playeru): akordi po taktovima (4 dobe, 4/4) iz nacrta pregleda (dijelovi i tekst) ili iz analize, plus `beat_map` s počecima taktova. Audio i trake se ne šalju. Prva objava pravi verziju, sljedeća novu reviziju. Ako je na serveru novija revizija, objava se zaustavi (409). Stanje je u `objava.json` u folderu pjesme. Objava traži YouTube link snimka (polje u dijalogu Objavi, čuva se u `training/<pjesma>/izvor.json`, koji se commituje kao `akordi.txt`).

### Sinhronizacija zajednice i treninga (samo admin)

Lokalni program je izvor istine za Elvisove pjesme; server je ogledalo. Sve što dođe sa servera je samo potencijalna referenca: u `ground_truth` ulazi tek kad Elvis pjesmu pregleda i potvrdi, kao i ostale. TRUSTED korisnici su zasad samo prvi na listi.

- **Objavi potvrđene** (Biblioteka): sve pjesme s `reviewed: true` u `ground_truth` idu na server preko Elvisovog naloga, javno i s tekstom. Mjerna pjesma (Sinan) se nikad ne objavljuje. Nepromijenjen dokument ne pravi novu reviziju (`doc_hash` u `objava.json`). Izvještaj: objavljeno, nova revizija, bez YouTube linka, novija na serveru (nije pregaženo), greške, bez izmjena.
- **Iz zajednice** (`desktop/zajednica.py`): „Povuci“ čita admin izvoz od zadnjeg `do` u keš `work/zajednica/` (ne commita se). Lista: pjesma, vlasnik (TRUSTED), glasovi, naslov videa, stanje **novo / izmijenjeno / uvezeno / odbačeno**, s filterima. „Uvezi“ pravi `training/<Izvođač - Naziv>/akordi.txt` (`tools/docchart.py`: doc → format editora, provjereno kroz `engine/chart.py`; stih koji bi se pročitao kao akordi odbije uvoz) i `izvor.json` (server, verzija, revizija, YouTube; bez imena i emaila). Postojeći folder bez te veze dobije `… (2)`. Mp3 po YouTube linku Elvis doda sam; aplikacija ne preuzima zvuk.
- **Izmijenjeno** (svoja ili uvezena pjesma, revizija na serveru veća od lokalne): „Pregledaj izmjene“ otvara editor s panelom „Iz zajednice“ (`desktop/prijedlozi.py`). Svaki različit takt je prijedlog (stari precrtan, novi istaknut) s Poslušaj / Usvoji / Odbij. Usvoji radi isto što i dupli klik na akord (upis u `akordi.txt`, stara verzija u `.arhiva/`), ali samo kad se zna koji je to akord na traci (pjesma ima nacrt, isti broj akorada u taktu, akord počinje u tom taktu); ostalo se mijenja ručno u „Uredi tekst i akorde“. Kad se broj dijelova ili taktova razlikuje, panel pokaže tekst sa servera. „Završi pregled izmjena“ upiše serversku reviziju kao osnovu, pa sljedeća objava ne dobija 409.

### Web aplikacija (faza 6c)

Isti frontend kao program, drugi ulaz: `app/web/index.html` → `app/src/web/` (ekrani), dijeli teme, fontove i dijagrame akorada.

- **Razvoj:** `npm run dev:web` u `app/` (http://localhost:5174; server s `WEB_ORIGIN=http://localhost:5174`). **Build:** `npm run build:web` → `app/dist-web/` (statički fajlovi za bilo koji statički hosting).
- **Podešavanja u buildu** (`app/.env` ili okruženje): `VITE_SERVER_URL` (zadano http://127.0.0.1:8000), `VITE_GOOGLE_CLIENT_ID` (bez njega prijava kaže da nije podešena), `VITE_PROGRAM_URL` (stranica za preuzimanje programa).
- **Nalog** (klik na svoje ime): prekidač „Moje izmjene smiju se koristiti za učenje modela“ (zadano uključen; `PATCH /api/me`).
- **Ekrani:** Zajednica (pretraga, kartica po pjesmi), sve verzije pjesme, verzija (naslov YouTube snimka kao link, akordi i tekst po taktovima, dijagrami, glas; kolaborator klikne takt i predloži akorde; vlasnik usvaja/odbija, mijenja javno / tekst javno, poziva i uklanja kolaboratore; pozvani prihvata poziv), Moje verzije, Prijedlozi (na čekanju na mojim verzijama + moji sa statusom), Obavještenja, Prijava (Google), Poveži program.
- **Prijava:** Google Identity Services daje ID token, server naše tokene. Access token je samo u memoriji, refresh u `localStorage`; obnova je jedna za sve istovremene zahtjeve.
- Na mobitelu i tabletu (uže od 760 px) samo čitanje; prijedlozi i podešavanja su na širem ekranu. Kolekcije, komentari i uređivanje akorada na webu nisu u 6c.

### Mjerenje tačnosti

Provjereni akordi idu u `ground_truth/<pjesma>.json` (format u `engine/evaluate.py`), a analiza u `work/<pjesma>/analysis.json`.

```bash
.venv\Scripts\python eval.py --gt ground_truth --pred work --save prije.json
.venv\Scripts\python eval.py compare prije.json poslije.json
```

Verzije modela za akorde su u `engine/verzije/vN.json` (zadnja je podrazumijevana). Poređenje verzija na pjesmama s referencom, bez pisanja ičega:

```bash
.venv\Scripts\python -m tools.uporedi_verzije v1 v2 --greske          # --nepregledane: i nacrti
.venv\Scripts\python -m engine analyze-stems work/pjesma/stems --config engine/verzije/v1.json   # stara verzija
```

### Provjereni akordi (ground truth)

Za svaku pjesmu: `training/<pjesma>/audio.mp3` i `training/<pjesma>/akordi.txt` (`akordi.txt` i `napomene.txt` se commitaju; audio, izvorni PDF/docx i `.arhiva/` ne). Format `akordi.txt`:

```
[Strofa 1]
Bm              F#
Još uvek seća me sve
[Instrumental]
Takt: 4/4
| Bm | F# E |
```

Red akorda iznad reda teksta, `[Dio]` za dijelove, `| … |` za taktove (više akorada u taktu dijeli ga jednako), `N.C.` za „bez akorda“. H i Hm se čitaju kao B i Bm.

Pregled radi u programu za računar (`python -m desktop`, vidi gore): na pjesmi „Uredi akorde“ otvara editor akorada (pogledi **Precizno** i **Tekst**). Pjesmu koja još nema nacrt program prvo pripremi („Pripremi pregled“, oko minut): akordi se poravnaju sa snimkom (i transpozicija pronađe). Slušaš, pomjeraš granice (`←`/`→` doba, `Shift` četvrtina dobe), po potrebi kucaš razmaknicom (kucanje gura i sljedeće akorde kad je poravnanje daleko), uvod ili kraj kojeg nema u tekstu označiš dugmadima „Tekst počinje ovdje“ i „Tekst završava ovdje“, potvrđuješ označene akorde (jedan po jedan ili „Potvrdi sve“) i na kraju „Potvrdi pjesmu“. Akord se proširi ili suzi povlačenjem lijeve ili desne ivice (susjed se skrati; `Shift` gura i sljedeće, `Alt` bez lijepljenja za udarac). „Uredi tekst i akorde“ (ili prekidač Tekst) otvara `akordi.txt` u pogledu Tekst (bez akorada izbrisanih na traci), raspisan za dopunu (`tools/chartprep.py`): ispod reda akorada bez stiha stoji `…` (mjesto za stih), iznad stiha bez akorada red `-` (akord se drži; tu se upisuju akordi), a dio koji ima samo akorde dobije raspored redova iz dijela s tekstom i istim nizom akorada (instrumentalni dijelovi, npr. Intro i Solo, ostaju bez mjesta za stih). Dok kucaš, red ispod editora odmah kaže je li niz akorada isti kao na traci, koji bi se akordi promijenili (s brojem reda) i koliko mjesta za stih je još prazno; ništa se ne upisuje dok ne klikneš Primijeni. Neiskorištena mjesta `…` i `-` ne idu u fajl. „Zalijepi cijeli tekst“ (`tools/lyricfill.py`) prima cijeli tekst pjesme; red koji nosi više otpjevanih stihova (izvori često spoje dva) dijeli se na stihove dužine kakvu pjesma ima, na granici postojećeg stiha kad je ima: stihovi koji su već u editoru se prepoznaju (bez obzira na kvačice, interpunkciju i velika slova), a ostali redom popune mjesta `…`; ponovljen refren ide u kasnija mjesta. Akordi iznad novog stiha stanu na isti slog kao iznad stiha u dijelu odakle je raspored redova uzet. Stihovi kojima nema mjesta se pokažu posebno, a „Poništi raspored“ vraća editor kakav je bio. Ništa se ne upisuje dok ne klikneš Primijeni. Dijelovi bez pjevanja (`tools/sections.py`): dupli klik na oznaku dijela na traci nudi „Označi kao solo“; dio dobije naziv `[Solo · <stari naziv>]`, nema stihova, a stihovi iz njega i iza njega klize u sljedeća mjesta (skidanje oznake ih vraća). Dužina dijela mijenja se povlačenjem ivice oznake dijela (granica se lijepi za početak akorda; red akorada i stih se po potrebi podijele). Oba su prijedlog u pogledu Tekst, upisuje ih Primijeni. Model predlaže dijelove u kojima vokalna traka skoro ne pjeva („bez vokala?“, `engine/vocal.py`, pragovi u `vocal` u `engine/config.py`); u `ground_truth` svaki dio ima `instrumental`, pa agent za trening uči i mjeri prepoznavanje sola. S DSP razdvajanjem vokalna traka propušta gitaru, pa su prijedlozi oprezni. Primijeni upiše fajl (stara verzija ide u `training/<pjesma>/.arhiva/`) i spoji ga s trakom najmanjim brojem izmjena (`tools/chartmerge.py`): dopisan tekst i nazivi dijelova ne diraju ništa, izbrisan akord prepusti vrijeme prethodnom, dodan podijeli prethodni, promijenjen zadrži vrijeme; novi i promijenjeni dobiju „?“, ostala vremena i potvrde ostaju. Greška u tekstu označi red i ništa ne upisuje. Dupli klik na akord na traci otvara polje za novu oznaku, kako se čuje na snimku (`tools/charttranspose.py`): oznaka se upiše u `akordi.txt` u tonalitetu teksta, na mjesto tog akorda (kolona ostaje, duži akord gura susjede samo koliko mora), vrijeme ostaje, a akord je potvrđen. Padajući meni „Tekst prema snimku“ u desnom panelu kaže za koliko je tekst pomjeren u odnosu na snimak, u tonovima, s primjerom na zadnjem akordu pjesme (npr. Smak: „+1 ton (Dm → Em)“, jer je pjesmarica ton više radi lakšeg sviranja). Izbor iz menija transponuje samo `akordi.txt` (pjesmarica, izvoz) i `transpose` u spremljenom nacrtu; traka, vremena i akordi u `ground_truth` ostaju u tonalitetu snimka. Editor teksta piše istu napomenu. „Izbriši akord“ (`Backspace`) uklanja akord koji ne postoji u snimku; njegovo vrijeme preuzme prethodni, a potvrđen akord se briše tek uz potvrdu. Dok pjesma svira, potvrda i brisanje važe za akord koji se upravo čuje. Svaka komanda ima objašnjenje kad se miš zadrži na njoj. Rezultat je `ground_truth/<pjesma>.json` (bez teksta pjesme); `eval.py` računa samo potvrđene pjesme. Dijelovi snimka koje tekst ne bilježi su `X` i ne ocjenjuju se. Kad pratnja utihne (bas tiši za 5 dB ili više, a akord se ne čuje jasno; npr. samo glas i bubanj), poravnanje tu ne sluša snimak: akordi iz teksta dobiju trajanje koje imaju drugdje u pjesmi, označe se za provjeru, a stranica javi „Bez pratnje od … do …“.

## Plan

1. Prebaciti razdvajanje na `htdemucs_6s` i analizirati zasebno gitaru i bas.
2. `basic-pitch` na gitarskoj traci → stvarni gitarski tonovi i rifovi (ne samo melodija vokala).
3. `madmom` za akorde i taktove; prepoznati tip akorda iz onoga što gitara stvarno svira (barre/otvoreni hvat).
4. Aplikacija za računar (pywebview): pjesma se obrađuje lokalno, uz vrat gitare, tab (alphaTab), usporavanje i petlju za vježbu. Server (FastAPI + Postgres) služi samo za naloge, akorde s tekstom i Zajednicu, bez audija. Vidi `docs/plan-backend-desktop-trening.md`.
5. Izvoz: Guitar Pro, MusicXML, PDF.
