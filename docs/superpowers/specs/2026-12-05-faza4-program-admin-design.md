# Faza 4: GuitarLab za računar, Elvisova admin verzija (dizajn)

Datum: 2026-12-05. Spec iznad ovoga: `CLAUDE.md` (Arhitektura, Sljedeći korak 4) i `docs/plan-backend-desktop-trening.md` (sekcija 0). Ekrani: platno „GuitarLab: dizajn playera“ (Biblioteka, Player = `Main`, Editor akorada, Nav).

## Namjera
Elvis danas za svaku pjesmu traži da mu se pokrene poseban server za pregled (`python -m tools.pregled "<pjesma>"`), a trake za sviranje ne može sam ni napraviti ni slušati. Želi **jedan program** koji sam pokrene prečicom i u kojem:
- vidi sve svoje pjesme i njihovo stanje,
- pokrene razdvajanje traka i analizu,
- pregleda i potvrdi akorde (batch2 je na redu),
- svira uz pjesmu s mikserom: karaoke (bez vokala) i backing track (bez gitare).

Isti kod je osnova korisničke verzije (faza 5) i web aplikacije (faza 6), zato se ekrani prave **prema platnu dizajna** (Elvis 2026-12-05), ne kao kopija stare stranice za pregled. Odlučeno je i da je frontend odmah u Svelteu (Elvis 2026-12-05).

## Ciljevi
1. **Biblioteka** (kartica „Moje“ s platna): sve pjesme iz izvora (vidi Biblioteka), svaka sa stanjem; „Dodaj pjesmu“ prevlačenjem mp3/wav; analiza u pozadini s koracima i „Otkaži“.
2. **Player** (ekran `Main` s platna, dio): reprodukcija, premotavanje, brzina 50/75/100 % bez promjene visine tona, petlja A–B, kartice „Sada“ + sljedeći akordi s dijagramom hvata, tekst s akordima iznad riječi, tok pjesme, **mikser „Trake“** (jačina, Solo, Mute po traci) i dugmad **Karaoke** i **Backing track**.
3. **Editor akorada, način Uređivanje** s Elvisovim alatima: pogled **Tekst** (format `akordi.txt`) i pogled **Precizno** (traka s vremenima akorada i dijelovima), sa svim što stari pregled radi; **Spremi** i **Potvrdi pjesmu** pišu u `ground_truth/`.
4. Kad Editor pokrije sve funkcije starog pregleda, `tools/pregled.py`, `tools/pregled.html`, `tools/pregled.js` i `tests/js/pregled.test.js` se brišu (logika u `tools/groundtruth.py` ostaje).

## Šta nije u ovoj fazi
- Fokus mod, vrat gitare i tab, drugi tonalitet i kapodaster, izvoz u PDF.
- Panel „Nesigurni akordi“ i oznaka „?“ iz modela (model još ne daje sigurnost akorda). Oznaka „?“ za akorde koje pregled označi (`flag`) ostaje kao danas.
- Predlaganje, Pregled prijedloga, kolaboratori, istorija izmjena s vraćanjem, Zajednica, prijava, kolekcije, obavještenja (dolaze sa serverom, faza 6). U navigaciji je aktivna samo „Moja biblioteka“; ostale stavke se ne prikazuju.
- Instalacija, ažuriranje, pravi prozor programa (pywebview ili Tauri), manifest modela (faza 5).
- Poravnanje riječi s vokalom: tekst se boji po akordu i stihu, ne riječ po riječ.
- Mreža taktova u pogledu Precizno (traži provjeren `beat_map`).
- Promjena modela za akorde ili traka iz kojih se računaju akordi (to je iteracija modela, Elvis odlučuje posebno).

## Šta bi bio neuspjeh i kad tehnički radi
- Pregled u novom programu gubi nešto što stari radi (npr. dupli klik, solo, granice, popuna teksta), pa Elvis mora nazad na stari server. Zato stari pregled ostaje dok se ne pokaže da novi pokriva sve (lista u Editor).
- Trake u mikseru nisu sinhrone (čuje se fazni pomak ili eho kad su sve uključene).
- Prekinuto razdvajanje ostavi polovične fajlove koje sljedeće pokretanje tiho uzme kao gotove (`tools/razdvoji._run` uzima folder čim u njemu ima ijedan wav).
- Program je dostupan sa mreže ili s tuđe web stranice (server sluša bilo šta osim 127.0.0.1 ili prihvata tuđi Origin).
- Zvuk, trake ili tekst pjesme završe u gitu.

## Ograničenja
- **Windows sada, Mac kasnije** (Elvis 2026-12-05): ništa samo za Windows. Putanje preko `pathlib`, Python iz okruženja se nalazi i kao `Scripts/python.exe` i kao `bin/python`, bez `.bat`-only logike (pokretanje ima i `.cmd` i `.command`).
- Python 3.11, glavno okruženje `.venv`; razdvajanje traka radi samo u `.venv-sep` (PyTorch, audio-separator 0.49.1) i pokreće se kao poseban proces.
- Server sluša **samo 127.0.0.1**, uz iste provjere kao `tools/pregled.py`: Host i Origin moraju biti naši, POST samo `application/json` (osim slanja audio fajla), ograničenje veličine tijela. Naziv pjesme i putanje određuje server, nikad stranica.
- Audio, trake i `akordi.txt`/`napomene.txt` sadržaj se ne commitaju i ne šalju nikud; `ground_truth/` bez teksta pjesme (kao do sada).
- becruily (bez licence) samo u ovoj admin verziji.
- Izgled s platna: podloga #121819, paneli #1B2527, okviri #2F4044, tekst #F2EADB, prigušeno #A3AFAB, akcent #FF8A3D (melodija), cijan #4FC3D9 (bas); fontovi Big Shoulders (naslovi, akordi), Instrument Sans (tekst), JetBrains Mono (editor); ikone Material Symbols Rounded; dijagrami hvatova se crtaju (SVG). Fontovi i ikone se **pakuju uz program** (rade bez interneta), ne učitavaju se s Google servera.
- Postojeće rute i logika pregleda su testirane (`tests/test_pregled.py`, `tests/test_groundtruth.py`, `tests/js/pregled.test.js`); ponašanje se prenosi s testovima.

## Pristupi koji su razmotreni
**Ekrani**
- *Prvo stari pregled 1:1 u Svelte, pa ekrani iz dizajna.* Brže do pregleda batch2, ali se ekran pregleda kasnije pravi ponovo.
- *Biblioteka u Svelteu + stari pregled ugrađen, Svelte kasnije dio po dio.* Najbrže, ali dvije tehnologije dugo žive paralelno.
- **Izabrano (Elvis): ekrani iz dizajna odmah u Svelteu**, admin alati kao Elvisov način rada u editoru. Ništa se ne baca; cijena je da novi pregled stiže kasnije, a do tada radi stari.

**Server** *(moja odluka)*
- *Proširiti `ThreadingHTTPServer` iz `tools/pregled.py`.* Bez novih paketa, ali ruke ručno parsiraju rute, a faza 6 ionako uvodi FastAPI.
- **FastAPI + uvicorn**, jedan proces za sve pjesme. Isti alat kao budući server, automatska validacija tijela, `TestClient` za testove.

**Razdvajanje** *(moja odluka)*
- *Spojiti `.venv-sep` u `.venv`.* Jedan Python, ali PyTorch (~1 GB) ulazi u okruženje u kojem rade testovi i engine, i lako se pokvari `demucs-onnx`/`onnxruntime`.
- **Poseban proces u `.venv-sep`** (`python -m tools.razdvoji`). Server ostaje lagan, a prekid je samo gašenje procesa.

**Mikser** *(moja odluka)*
- *Više `<audio>` elemenata.* Brzina bez promjene visine radi sama, ali se trake razilaze i moraju se stalno sinhronizovati.
- **Web Audio: sve trake kao `AudioBuffer`, jedan sat za sve**, svaka traka kroz svoj `GainNode`. Sinhronizacija je tačna na uzorak. Brzina bez promjene visine traži time-stretch u `AudioWorklet`u (vidi Ostavljeno graditelju).

## Kako radi

### Pokretanje
- `python -m desktop` (iz korijena repoa, `.venv`): pokrene server na **127.0.0.1:47800** (stalni port, jer će ga web aplikacija u fazi 6 tražiti; `--port` za drugi) i otvori preglednik. Ako je port zauzet našim serverom, samo otvori preglednik; ako je zauzet nečim drugim, javi grešku.
- `GuitarLab.cmd` (Windows) i `GuitarLab.command` (Mac) u korijenu repoa rade isto; Elvis pravi prečicu na radnoj površini na `GuitarLab.cmd`. README opisuje kako.
- Frontend se gradi (`npm run build` u `app/`) u `app/dist/`, a server ga servira. Za razvoj: Vite dev server s proxyjem na `/api`. `app/dist/` se ne commita; `GuitarLab.cmd` gradi frontend ako `dist` ne postoji ili je stariji od `app/src`.

### Biblioteka
**Izvori** su u `guitarlab.json` u korijenu repoa (ne commita se; primjer `guitarlab.example.json` se commita):
```json
{"sources": [
  {"key": "training", "name": "Trening", "training": "training", "work": "work", "gt": "ground_truth"},
  {"key": "batch2", "name": "Batch 2", "training": "training/batch2", "work": "work/batch2", "gt": "ground_truth"},
  {"key": "moje", "name": "Moje pjesme", "training": "~/Documents/GuitarLab", "work": "~/Documents/GuitarLab", "gt": "ground_truth"}
], "default_source": "moje"}
```
Bez `guitarlab.json` važi ovaj primjer *(moja odluka: nove pjesme idu van repoa, u `Dokumenti\GuitarLab`, kao što će i kod korisnika; port 47800 isto moja odluka)*. Izvor `moje` je mjesto gdje idu pjesme dodane prevlačenjem; za njega su `training` i `work` isti folder, pa su audio i trake jedne pjesme na jednom mjestu (`<folder>/<pjesma>/audio.mp3`, `stems_model/`, `analysis.json`).

**Pjesma** je podfolder izvora s audio fajlom (`audio.mp3`, `audio.wav` ili prvi mp3/wav, kao `song_paths`). Fajlovi koji nisu folder (npr. `training/batch2/README.md`) i folder `batch2` unutar `training` se preskaču (izvor ne gleda dublje od jednog nivoa, a folder koji je i sam izvor se ne broji kao pjesma). **ID pjesme** je `<key>/<naziv foldera>`; server prima samo ID-eve koje je sam izlistao, pa putanja ne može izaći iz izvora.

**Stanje pjesme** (računa se iz fajlova pri svakom listanju, bez baze):
- `akordi`: `nema` (bez `akordi.txt`), `nacrt` (`ground_truth/<pjesma>.json` s `reviewed: false` ili ga nema), `potvrdjeno` (`reviewed: true`);
- `trake`: `nema` / `gotove` (`stems_model/` ima sve trake + `info.json`) uz `guitar_share` i `guitar_model` iz `info.json`;
- `analiza`: tonalitet, tempo i spisak akorada iz `analysis.json` (iz `work/<pjesma>/`) ako postoji;
- `posao`: trenutni posao za tu pjesmu (vidi Poslovi), ako ga ima.

Kartica pjesme (prema platnu): naziv, izvođač (dio naziva prije „ – “), tonalitet, tempo, akordi, oznake stanja i dugmad **Vježbaj** (Player), **Uredi akorde** (Editor; samo kad ima `akordi.txt`), **Razdvoji trake** (kad trake nisu gotove). Pjesme su grupisane po izvoru, s pretragom po nazivu i redoslijedom Naziv / Izvođač. Kartica „Objavi“, kolaboratori i ostale kartice biblioteke (Kao kolaborator, Sačuvane, Kolekcije) se ne prikazuju.

**Dodaj pjesmu:** prevuci ili izaberi mp3/wav (do 300 MB). Naziv foldera je ime fajla bez ekstenzije, s uklonjenim znakovima koji ne smiju u ime foldera (`<>:"/\|?*` i kontrolni) i bez tačke/razmaka na kraju; ako folder postoji, dobija ` (2)`, ` (3)`… Fajl se upiše kao `audio.mp3`/`audio.wav` u izvor `default_source` i odmah se pokrene posao **Analiza** (razdvajanje + akordi i tempo).

### Poslovi (u pozadini)
- Jedan red poslova, **jedan posao u isto vrijeme** (razdvajanje koristi cijeli procesor). Vrste:
  - **Razdvajanje**: `.venv-sep` python `-m tools.razdvoji "<naziv>" --training <izvor.training> --work <izvor.work>` → `stems_model/`.
  - **Analiza**: Razdvajanje (ako trake nisu gotove), pa `.venv` python `-m engine analyze-stems <work>/<pjesma>/stems_model` → `analysis.json` pored `stems_model`.
  - **Priprema pregleda**: kad pjesma s `akordi.txt` nema ni nacrt ni trake u `stems/` (`build_candidate` bi pokrenuo staro razdvajanje), pravljenje kandidata je posao, ne zahtjev koji visi.
- Napredak: koraci posla kao na platnu (Razdvajanje traka → Akordi i tempo), uz procenat koraka kad ga alat javlja. `tools/razdvoji.py` dobija `--progress` koji ispisuje JSON redove `{"korak": "demucs6s" | "becruily_guitar" | "becruily_demucs6s" | "spremanje", "gotovo": <0..1>}`; stranica stanje čita sa `GET /api/jobs` (svake sekunde dok posao traje).
- **Otkaži**: proces se ugasi (cijelo stablo procesa), a folder koraka koji je bio u toku (`sep/<korak>/` ili nedovršen `stems_model/`) se briše, da ga sljedeće pokretanje ne uzme kao gotov. Završeni koraci ostaju.
- Greška posla (izlazni kod ≠ 0) ostaje vidljiva na kartici s posljednjim redom greške; pjesma se može pokrenuti ponovo.
- Gašenje servera gasi i posao u toku (isto kao Otkaži).

### Player
- Podaci (`GET /api/songs/{id}/player`):
  - akordi: nacrt ili potvrđeni `ground_truth` (s `lines` i dijelovima, kao `load_draft`) ako pjesma ima `akordi.txt` i `ground_truth/<pjesma>.json`; inače prepoznati akordi iz `analysis.json`; ako nema ni toga, Player svira bez akorada i nudi „Analiziraj“; X i N se prikazuju kao prazno;
  - tekst s akordima: `lines` (samo kad postoji `akordi.txt`); akord u tekstu se boji dok svira, a stih koji svira je istaknut i ostaje u vidu;
  - tok pjesme: `sections` (iz nacrta) ili ništa;
  - tonalitet i tempo iz `analysis.json` ako postoji;
  - trake: spisak traka iz `stems_model/` (`guitar, vocals, bass, drums, piano?, other`) s URL-ovima; ako `stems_model` nema, svira se originalni audio bez miksera, uz dugme „Razdvoji trake“.
- Audio se servira s podrškom za `Range` (kao `/audio` u `tools/pregled.py`), za original i za svaku traku.
- Kontrole: play/pauza, klik na traku napretka i tok pjesme premotava, brzina 50/75/100 %, petlja A–B (postavi A, postavi B, isključi), razmaknica = play/pauza.
- **Kartice akorada**: „Sada“ (naziv, dijagram hvata, „još N s“) i tri sljedeća (naziv, dijagram, „za N s“). Dijagrami iz tablice hvatova u frontendu (otvoreni hvatovi gdje postoje, inače barre E/A oblik); akord kojeg nema u tablici dobije samo naziv.
- **Mikser „Trake“**: red po traci (Gitara, Bas, Vokal, Bubnjevi, Klavir ako postoji, Ostalo) sa klizačem jačine, **Solo** i **Mute**. **Karaoke** = vokal utišan, ostalo 100 %; **Backing track** = gitara utišana, ostalo 100 %; **Sve** vraća sve na 100 %. Ručna izmjena klizača poništava oznaku dugmeta. Mikser se pamti po pjesmi (u `localStorage`).
- Gdje je izvor zvuka gitare becruily, kartica i mikser to ne pokazuju korisniku posebno; u biblioteci se vidi „gitara: becruily“ kao informacija za Elvisa.

### Editor akorada (Elvisov način rada)
Otvara se iz kartice ili iz playera („Uredi akorde“), samo za pjesme s `akordi.txt`. Zaglavlje kao na platnu (naziv, „Nazad na pjesmu“, prekidač Tekst / Precizno, „Poslušaj od kursora“). Desni panel umjesto „Nesigurni akordi“ iz modela prikazuje **akorde za potvrdu** (`flag` i nepotvrđene) s Poslušaj / Potvrdi / Sljedeći, i upozorenja poravnanja.

**Pogled Precizno** = traka iz starog pregleda, u izgledu platna. Mora pokriti sve što stari pregled radi (ovo je kontrolna lista za brisanje starog):
- traka akorada i dijelova s reprodukcijom (kursor, klik premotava, traka se sama pomjera dok svira, vodoravno pomjeranje),
- pomjeranje granice akorda povlačenjem i strelicama (Shift za veći korak), s privlačenjem na dobu iz `beat_grid`; mreža ×2 i ÷2,
- **Kucaj od ovdje** (razmaknica postavlja početak sljedećeg akorda, Esc kraj), **Tekst počinje ovdje** i **Tekst završava ovdje** (dio prije/poslije je X),
- **Sljedeći označeni** (skok na sljedeći akord s „?“, pusti od sekunde prije), **Potvrdi akord** (Enter; dok svira potvrđuje akord koji se čuje), **Potvrdi sve**, **Izbriši akord** (Backspace/Delete, uz potvrdu u dijalogu; vrijeme preuzme prethodni, kao `GL.deleteChord`),
- dupli klik na akord: nova oznaka (`/api/chord` → `change_chord`, upis u `akordi.txt` u tonalitetu teksta),
- dupli klik na dio: solo da/ne (`solo_proposal`), povlačenje ivice dijela (`boundary_proposal`), oba kao prijedlog u editoru teksta,
- „bez vokala?“ prijedlozi (`vocal_suggestions`),
- transpozicija teksta „Tekst prema snimku“ (`transpose_chart`),
- ponovno poravnanje (`reload_chart`) i upozorenja (pokrivenost teksta i sl.),
- brzina 50/75/100 % kao u Playeru,
- tipke stranice su isključene dok je otvoren dijalog ili tekst editor (Backspace u tekstu ne briše akord),
- Spremi nacrt i Potvrdi pjesmu (`save_ground_truth`, uz grešku kad ostanu nepotvrđeni akordi).

**Pogled Tekst** = editor `akordi.txt` (JetBrains Mono): tekst sa servera (`editor_text`), Provjeri (`check_chart_text`, greška s brojem reda označi red), Popuni tekst pjesme (`fill_lyrics`), Primijeni (`apply_chart_text`, arhiva starog `akordi.txt`, sažetak zadržano / izbrisano / dodano / promijenjeno). Prijedlozi iz Preciznog (solo, granica) otvaraju Tekst s predloženim tekstom.

Logika iz `tools/pregled.js` (funkcije `GL.*`) prelazi u TypeScript module s istim testovima (prenesenim iz `tests/js/pregled.test.js` u Vitest).

### API (sve pod `/api`, JSON)
- `GET /songs` → spisak pjesama sa stanjem (Biblioteka).
- `POST /songs/upload?name=<ime fajla>` (tijelo = bajtovi audija, `Content-Type: audio/mpeg` ili `audio/wav`) → nova pjesma + posao Analiza.
- `GET /songs/{id}/player`, `GET /songs/{id}/audio`, `GET /songs/{id}/stems/{traka}` (Range).
- `GET /jobs`, `POST /songs/{id}/jobs` `{"vrsta": "razdvajanje" | "analiza" | "priprema"}`, `POST /jobs/{job}/cancel`.
- Pregled, iste rute i tijela kao `tools/pregled.py`, ali pod pjesmom: `GET /songs/{id}/review` (umjesto `/api/song`), `POST /songs/{id}/review/{realign | chart/text | sections/solo | sections/boundary | sections/vocal | chord | chart/transpose | chart/fill | chart/check | chart | save}`.
- Stanje pregleda (nacrt u memoriji) se drži **po pjesmi**, kao `state["data"]` u starom serveru.

## Testovi
- Python (pytest, FastAPI `TestClient`, privremeni folderi s malim sintetičkim wav fajlovima): listanje izvora i stanja, ID-evi (nepoznat ID i `..` → 404), upload (ime fajla s nedozvoljenim znakovima, duplikat, prevelik, pogrešan tip), Range, Host/Origin 403, rute pregleda (prenesene iz `tests/test_pregled.py`), red poslova s lažnom komandom (redoslijed, jedan u isto vrijeme, otkazivanje briše nedovršeni folder, greška ostaje vidljiva).
- `tools/razdvoji.py --progress` i brisanje nedovršenog koraka: testovi bez PyTorcha (lažni separator).
- Frontend (Vitest): preneseni testovi `GL.*`, mikser (Karaoke/Backing/Solo/Mute → jačine), petlja A–B, trenutni i sljedeći akordi za vrijeme, tablica hvatova.
- Ručna provjera u ugrađenom pregledniku na kopiji pjesme u privremenom folderu, nikad na Elvisovom nacrtu.

## Ostavljeno graditelju
- Struktura Svelte komponenti, rutiranje (hash rute su dovoljne), upravljanje stanjem.
- Time-stretch za brzinu bez promjene visine: biblioteka s dozvolom koja dopušta komercijalnu upotrebu (npr. MIT), u `AudioWorklet`u; licencu provjeriti i upisati u plan. Ako nijedna ne valja, brzina se pravi na serveru i to se javlja Elvisu prije gradnje.
- Kako se čita napredak iz audio-separatora (tqdm u stderr ili vlastiti callback); dovoljna je granularnost koraka.
- Tablica hvatova (koji oblici, koliko akorada).
- Memorija: dekodirane trake pjesme od 4 min su ~85 MB po traci; ako je ukupno preko ~1 GB (duge pjesme), smije se dekodirati mono ili s nižom frekvencijom, uz napomenu u planu.
