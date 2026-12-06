# Faza 6b: program ↔ server (plan)

> Inline, TDD po zadatku. Spec: `docs/superpowers/specs/2026-12-06-faza6-server-web-design.md` (6b) + odluke ispod.
> Elvis 2026-12-06: „GitHub Releases za hosting, nastavi sa 6b“. Grana `faza6-server`; ništa se ne objavljuje.
> Testovi: `.venv\Scripts\python -m pytest -q tests/desktop tests/server`, frontend `npm test` u `app/`.

## Odluke (moje, Elvis pregleda)
- **Prijava programa preko web stranice:** web (6c) pozove server `POST /api/auth/program` (sa svojim access tokenom) i
  dobije **novi, zaseban** refresh token za program, pa ga pošalje programu `POST http://127.0.0.1:<port>/api/nalog
  {"refresh"}`. Program ga odmah zamijeni (rotacija) i čuva samo u `<podaci>/nalog.json`. Web nikad ne daje programu svoj
  token, a odjava programa ne odjavljuje web.
- **Web smije zvati program samo na tri rute:** `GET /api/ping` (je li instaliran, verzija), `GET /api/nalog`,
  `POST /api/nalog`. Smije samo sa porijekla `web_url` (tačno poklapanje), uz CORS i
  `Access-Control-Allow-Private-Network` za Chrome. Sve ostale rute ostaju samo za stranicu programa.
  Analiza se s weba ne pokreće: web otvori stranicu programa (`http://127.0.0.1:47800/`), a mp3 se bira tamo.
- **Adrese:** `server_url` i `web_url` dolaze iz `korisnik.json` (paket) ili iz okruženja (`GUITARLAB_SERVER`,
  `GUITARLAB_WEB`; admin verzija). Bez njih nalog i objava su isključeni.
- **Objava verzije** (`POST /api/songs/<id>/objavi {javno, tekst_javno}`): dokument se gradi iz nacrta pregleda
  (dijelovi + tekst) ili iz analize (jedan dio „Pjesma“, bez teksta).
  - Taktovi su po 4 dobe iz `beat_grid`/`beats`, mjera 4/4.
  - U taktu su akordi koji počinju u njemu; ako prvi ne počinje na početku takta, ispred ide akord koji tada zvuči.
    `X` se izostavlja.
  - Dio takta je dio pjesme u kom takt počinje.
  - Tekst reda ide u takt akorda iznad kog stoji (kolone iz `akordi.txt`). Ako se akordi teksta i nacrta ne poklapaju
    1:1, tekst se ne šalje i objava to javi.
  - `beat_map.taktovi` su počeci taktova. Audio i trake nikad ne idu na server.
  - Prva objava pravi verziju (`POST /api/versions`), a sljedeća šalje novu reviziju (`PUT /doc` s `osnova`).
    Ako je na serveru novija revizija (npr. usvojen prijedlog), vraća 409 i ništa se ne pregazi.
  - Stanje objave je u `<work>/<pjesma>/objava.json` (`server`, `version_id`, `revizija`).

## Zadaci
1. Server: `POST /api/auth/program` (novi par tokena za program, uz access token).
2. `desktop/oblak.py`: klijent servera (zamjenjiv transport), nalog u `nalog.json`, refresh pri 401, odjava.
3. `desktop/guard.py` + rute `/api/nalog`: CORS za `web_url` na tri rute, preflight, Private Network.
4. `desktop/objava.py`: `doc_from_song(...)` (taktovi, dijelovi, tekst) + ruta `/api/songs/<id>/objavi` i `objava.json`.
5. Frontend: nalog (Prijavi se → `web_url/#/povezi-program`, Odjavi), dugme Objavi u playeru, stanje objave.
6. README, CLAUDE.md, završni pregled.

## Fokus pregleda
- Tuđa stranica (bilo koje drugo porijeklo) ne smije programu postaviti nalog ni čitati odgovore.
- Refresh token programa se ne vraća u odgovorima lokalnog API-ja i ne loguje.
- Objava ne smije poslati audio, trake ni sekunde osim `beat_map`.
- Ponovna objava nikad ne pregazi noviju reviziju sa servera.
- Pjesma bez analize ili bez dobi daje jasnu grešku, ne 500.
