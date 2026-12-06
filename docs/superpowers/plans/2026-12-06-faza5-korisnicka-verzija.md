# Faza 5: korisnička verzija (plan)

> Izvršava se inline (superpowers:executing-plans), TDD po zadatku.

**Cilj:** program za računar koji se instalira bez Pythona, sam skine modele po manifestu i javi novu verziju.
**Spec:** `docs/superpowers/specs/2026-12-06-faza5-korisnicka-verzija-design.md`
**Testovi:** `.venv\Scripts\python -m pytest -q`; frontend `npm run check` i `npm test` u `app/`.

## Globalna pravila
- Server samo na 127.0.0.1; nove POST rute prolaze `GuardMiddleware` (JSON, Host/Origin).
- Na mrežu idu samo GET zahtjevi za manifest i fajlove; nikad audio ni podaci o pjesmama.
- Admin način (repozitorij) radi kao do sad; svi postojeći testovi ostaju zeleni.
- becruily (`"dozvola": "admin"`) korisnička verzija ne skida.
- Tekst za korisnika na bosanskom; poruke grešaka kao `{"error": ...}`.

## Fokus pregleda
- Prekinuto preuzimanje (`.part`) se nastavlja, a pogrešan sha256 briše fajl i javlja grešku.
- Server bez Range podrške (200 umjesto 206) ne smije dati spojen pokvaren fajl.
- Manifest s putanjom u imenu fajla (`../x`) se odbija.
- Analiza u korisničkom načinu bez modela vraća jasnu poruku, ne pad posla.
- Nova verzija programa se poredi kao verzija (0.10.0 > 0.9.0), ne kao tekst.

## Zadaci
1. **`desktop/preuzimanje.py`**: `download(url, dest, sha256, size, progress=None, opener=urlopen) -> Path`
   (`.part`, Range nastavak, provjera veličine i sha256, atomično preimenovanje) i `sha256_file(path)`.
   Testovi `tests/desktop/test_preuzimanje.py` s lokalnim `http.server` (Range i bez Range).
2. **`desktop/modeli.py`**: `parse_manifest(raw) -> dict`, `wanted(manifest, mode)`, `missing(manifest, dir, mode)`,
   `status(...)`, `install(manifest, dir, mode, progress)` i CLI `python -m desktop.modeli --manifest URL --dir D
   [--mode korisnik] --progress`; `stanje.json` čuva sha256 skinutih fajlova (bez ponovnog hashiranja 700 MB).
   `tools/objavi_modele.py`: folder za upload + `manifest.json`. Testovi `tests/desktop/test_modeli.py`,
   `tests/test_objavi_modele.py`.
3. **`desktop/runtime.py`** + `desktop/__main__.py` (`--korisnik`, `korisnik.json`), korisnička podešavanja,
   `jobs.commands_for` preko `Runtime` (Python za razdvajanje, `--models`, `--config`), `tools/razdvoji.py --models`
   i becruily samo ako postoji. Testovi `test_runtime.py`, dopune `test_jobs.py`, `test_razdvoji.py`, `test_main.py`.
4. **`desktop/azuriranje.py`**: `parse_program(raw)`, `newer(a, b)`, `check(url, current, cache, now)` (najviše
   jednom dnevno), `install_command(path)`. Test `test_azuriranje.py`.
5. **Server**: `JobQueue.submit_system`, `GET /api/info`, `POST /api/modeli/preuzmi`, `POST /api/program/preuzmi`,
   `POST /api/program/instaliraj`; korisnički način bez ruta pregleda i „priprema“; 409 bez modela.
   Test `test_korisnik.py`.
6. **Frontend**: `api.info()`, komponenta `Sistem.svelte` (modeli, nova verzija) u Biblioteci, skrivanje
   „Uredi akorde“ u korisničkom načinu. Vitest za pomoćne funkcije (`lib/sistem.ts`).
7. **Pakovanje**: `requirements-korisnik.txt`, `tools/paket.py` (Windows; Mac grana neprovjerena),
   `packaging/windows/GuitarLab.iss`, `packaging/mac/`. Provjera: izgradnja, pokretanje izgrađenog programa u
   korisničkom načinu s privremenim folderom podataka, preuzimanje modela s lokalnog servera, analiza jedne pjesme.
8. **Dokumentacija**: README (korisnička verzija, objava modela i programa), CLAUDE.md (stanje faze 5).
