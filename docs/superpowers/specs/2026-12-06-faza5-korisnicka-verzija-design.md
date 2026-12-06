# Faza 5: korisnička verzija programa za računar (dizajn)

Elvis 2026-12-06: „odradi fazu 5 … ima sve approvale“. Odluke ispod su moje (Claude), na osnovu CLAUDE.md i
`docs/plan-backend-desktop-trening.md`. Elvis ih pregleda ujutro; sve je na grani `faza5-korisnicka`, ništa nije pushano ni objavljeno.

## Namjena
Isti program kao Elvisov (`python -m desktop`), ali za korisnike: instalira se bez Pythona, `.venv` i Node.js,
sam skine modele i javi kad ima nova verzija programa. Korisnik učita mp3, dobije trake (karaoke, backing track)
i akorde. Audio nikad ne napušta računar.

## Ciljevi
- **Instalacija (Windows):** `GuitarLab-<verzija>-setup.exe` (Inno Setup), bez administratora, u
  `%LOCALAPPDATA%\Programs\GuitarLab`; prečica u Start meniju i na radnoj površini; deinstalacija.
- **Mac:** skripta pravi `GuitarLab.app` i `.dmg` istim pravilom. Ovdje se ne može provjeriti (nema Maca):
  označeno kao neprovjereno; bez potpisa i notarizacije (Gatekeeper upozori).
- **Modeli po manifestu:** `models/manifest.json` (verzija modela, verzija parametara enginea, fajlovi s URL-om,
  sha256, veličinom i dozvolom). Program skine šta fali u folder podataka, provjeri sha256, a pola skinut fajl
  nastavi (HTTP Range). Ekran: „Preuzmi modele za analizu (X MB), jednom“, uz napredak.
- **Ažuriranje programa:** `program.json` (verzija, napomene, URL/sha256/veličina instalacije po sistemu).
  Program provjeri najviše jednom dnevno; „Nova verzija X“ → preuzmi (provjeren sha256) → „Instaliraj“ pokrene
  instalaciju i ugasi program. Model se ažurira odvojeno od programa.
- **becruily samo kod Elvisa:** u manifestu `"dozvola": "admin"`; korisnička verzija ga ne skida, a
  `tools.razdvoji` bez becruily fajlova uzima Demucs gitaru (`info.json`: `guitar_model: htdemucs_6s`).

## Ne-ciljevi
- Server, prijava, sinhronizacija (faza 6). ONNX/DirectML umjesto PyTorcha (kasnije: manja instalacija, brže).
- Uređivanje akorada kod korisnika (pregled, ground truth i trening ostaju samo u admin verziji).
- Automatska zamjena fajlova programa dok radi; potpisivanje instalacije.
- Objava na hostingu: Elvis bira R2 ili GitHub Releases i sam postavlja fajlove (alat pravi folder za upload).

## Anti-ciljevi
- Korisnička verzija ne smije slati audio ni bilo šta o pjesmama na mrežu (samo GET manifesta i fajlova modela).
- Ne smije pokvariti Elvisov način rada iz repozitorija (`GuitarLab.cmd`, `.venv`, `.venv-sep`).

## Pristupi (razmotreni)
1. **PyInstaller** (plan iz decembra): jedan zamrznut exe. Uz PyTorch i audio-separator je krhko (skriveni uvozi,
   ogromni hookovi), a poslovi se pokreću kao `python -m modul`, što zamrznut exe nema.
2. **Prenosivi Python u instalaciji (izabrano):** instalacija nosi samostalni CPython 3.11
   (python-build-standalone, isti koji koristi `uv`) s instaliranim paketima, kod (`engine`, `desktop`, `tools`)
   i izgrađen frontend. Poslovi rade kao i sad (`python -m …`), samo jednim Pythonom umjesto dva okruženja.
   Veće (PyTorch CPU), ali pouzdano i isto ponašanje kao kod Elvisa.
3. **Instalacija koja pri prvom pokretanju skine Python i pakete (`uv`):** mala instalacija, ali zavisi od PyPI-ja
   i mreže kod svakog korisnika; teže za podršku.

## Kako radi
- **Način rada:** `desktop/runtime.py` daje `Runtime(mode, data, models, sep_python, engine_config, …)`.
  - Admin (iz repozitorija, kao do sad): modeli `.venv-sep/models`, razdvajanje `.venv-sep`, podešavanja `guitarlab.json`.
  - Korisnik: ako pored koda postoji `korisnik.json` (piše ga alat za pakovanje) ili `--korisnik`. Podaci u
    `%LOCALAPPDATA%\GuitarLab` (Mac `~/Library/Application Support/GuitarLab`), modeli u `<podaci>/models`,
    pjesme u `~/Documents/GuitarLab`, razdvajanje istim Pythonom (`sys.executable`).
- **Korisnički način** u programu: samo izvor „Moje pjesme“; nema ruta pregleda ni posla „priprema“; nema dugmeta
  „Uredi akorde“. Analiza traži preuzete modele (inače 409 „Prvo preuzmi modele“), a akordi koriste parametre iz
  manifesta (`--config <models>/<engine>.json`).
- **Preuzimanje:** `desktop/preuzimanje.py` (jedan fajl: `.part`, Range, sha256, napredak) i `desktop/modeli.py`
  (manifest: provjera, šta fali, stanje). Oba rade kao posao u pozadini (postojeći `JobQueue`, laka traka), pa ih
  prekid, otkazivanje i gašenje programa pokrivaju isto kao razdvajanje.
- **API:** `GET /api/info` (način, verzija programa, stanje modela, nova verzija), `POST /api/modeli/preuzmi`,
  `POST /api/program/preuzmi`, `POST /api/program/instaliraj`. Iste zaštite (Host/Origin/JSON).
- **Pakovanje:** `python -m tools.paket` gradi `build/GuitarLab/` (Python, paketi iz `requirements-korisnik.txt`,
  kod, frontend, ffmpeg, `korisnik.json`) i, ako je Inno Setup instaliran, `build/GuitarLab-<v>-setup.exe`.
  `python -m tools.objavi_modele` pravi folder za upload s `manifest.json` (sha256, veličine) za dati osnovni URL.
- **ffmpeg:** audio-separator ga traži. Alat ga kopira u instalaciju (`--ffmpeg`, inače s PATH-a). Za javnu
  distribuciju treba LGPL build (Gyanov „full“ je GPL): otvoreno pitanje za Elvisa.

## Otvorena pitanja za Elvisa
1. Hosting: Cloudflare R2 ili GitHub Releases (repozitorij je možda privatan, onda Releases nisu javni).
   Do odluke `korisnik.json` nosi URL-ove koje alat dobije kao argumente.
2. ffmpeg build za distribuciju (LGPL).
3. Ime izdavača u instalaciji (sad „GuitarLab“).
