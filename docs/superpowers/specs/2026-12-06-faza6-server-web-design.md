# Faza 6: server i web aplikacija (dizajn)

Elvis 2026-12-06: „fazu 6 isto poslije faze 5 … imaš approvale za fazu 5 i 6“. Odluke ispod su moje (Claude), iz
CLAUDE.md (Arhitektura, Korisnici i saradnja) i `docs/plan-backend-desktop-trening.md` (sekcije 0 i 2). Elvis ih
pregleda ujutro; sve je na grani `faza6-server`, ništa nije objavljeno, nema naloga ni hostinga.

## Namjena
Hostani dio: nalozi (Google), akordi s tekstom po taktovima kao verzije s revizijama, saradnja (kolaboratori i
prijedlozi), Zajednica (javne verzije, glasovi, komentari, kolekcije), obavještenja i ispravke korisnika kao
podaci za trening. Server **ne prima audio i ne pokreće model**.

## Ciljevi (ova faza)
- **6a, server (`server/`)**: FastAPI + SQLAlchemy 2 + Alembic. Postgres na hostingu, SQLite za razvoj i testove.
  - Prijava: `POST /auth/google {id_token}` → server provjeri Google ID token (`aud` = naš client ID, izdavač Google)
    → korisnik se napravi ili nađe → naš access JWT (15 min) i refresh token (30 dana, rotira se, u bazi samo hash).
    `POST /auth/refresh`, `POST /auth/logout`, `GET /me`.
  - Pjesme i verzije: jedna pjesma (naziv + izvođač, normalizovano) ima više verzija; verzija ima vlasnika,
    tonalitet, BPM, YouTube link, `javno`, `tekst_javno` i dokument akorda s tekstom (dijelovi → taktovi/redovi s
    akordima i stihovima). Svaka izmjena dokumenta je nova revizija; vraćanje stare verzije pravi novu reviziju.
  - Saradnja: vlasnik poziva kolaboratora (po emailu naloga); kolaborator šalje prijedloge vezane za dio i takt
    (stari → novi akord, obrazloženje); samo vlasnik usvaja ili odbija; dva prijedloga za isti takt: vlasnik bira
    jedan ili zadrži original (usvajanje jednog odbije ostale za taj takt). Kolaboratori ne glasaju o prijedlozima.
  - Zajednica: javne verzije; `GET /songs` je jedna kartica po pjesmi, verzije poredane po glasovima, pjesma se
    rangira po najboljoj verziji; pretraga po nazivu i izvođaču. Glasovi (verzija, komentar), komentari na dio
    pjesme, kolekcije (privatne, javne, zajedničke), obavještenja (prijedlog, usvajanje, komentar, glas).
  - Ispravke za trening: `POST /ispravke` (akordi i vremena, otisak zvuka: chroma 12 + bas po okviru, verzija
    modela i verzija računanja otiska). TRUSTED vlasnik → odmah referenca; ostalo čeka Elvisa
    (`GET/POST /admin/ispravke`). TRUSTED status daje admin. Korisnik može isključiti slanje (`/me` postavka).
- **6b, program ↔ server**: program za računar dobija prijavu (token unese web stranica preko lokalnog API-ja) i
  objavu verzije iz biblioteke (akordi s tekstom, `beat_map`, bez audija); web stranica sa zadanog porijekla smije
  pitati program na 127.0.0.1 da li je instaliran i pokrenuti analizu (uska lista ruta, CORS samo za to porijeklo).
- **6c, web aplikacija**: isti Svelte kod (`app/`), način „web“: prijava, Zajednica, čitanje verzije s akordima i
  tekstom, moje verzije, prijedlozi; mobitel i tablet samo čitaju. Ako program nije instaliran, ponudi preuzimanje.

## Ne-ciljevi
- Hosting, domena, Google OAuth client ID, slanje emailova (pozivi rade preko naloga koji već postoji; obavještenja
  su u aplikaciji). „Tvoj snimak“ i DTW (faza 7). Audio na serveru (nikad).

## Anti-ciljevi
- Server ne smije primiti audio ni iz njega izvesti pjesmu (otisak je 12 + bas brojeva po okviru).
- Tuđe privatne verzije, prijedlozi i kolekcije se ne vide (404, ne 403, da se ne otkrije postojanje).
- Tekst pjesme ide javno samo ako je `tekst_javno` (vlasnik bira; zadano da, po odluci 2026-12-05).

## Pristupi
1. **FastAPI + SQLAlchemy + Alembic, jedan servis (izabrano):** isti jezik i stil kao program; SQLite u testovima.
2. Supabase/Firebase: manje koda za prijavu, ali pravila (samo vlasnik usvaja, sukobi prijedloga) bi išla u
   funkcije platforme i vezala nas za nju.
3. Server koji čuva samo cijele dokumente bez revizija i prijedloga: jednostavnije, ali ne pokriva saradnju.

## Kako radi (6a)
- `server/config.py` (sve iz okruženja: `GUITARLAB_DB`, `GUITARLAB_SECRET`, `GOOGLE_CLIENT_ID`, `WEB_ORIGIN`),
  `server/db.py` (modeli), `server/auth.py` (Google provjera kao zamjenjiva funkcija, JWT), `server/routes/*.py`,
  `server/main.py` (`create_app(settings, verify_google=…)`), `alembic/` s prvom migracijom.
- Provjera Google tokena: `google-auth` (`id_token.verify_oauth2_token`); u testovima lažna funkcija.
- Dokument verzije: `{"dijelovi": [{"naziv", "instrumental", "redovi": [{"akordi": [{"takt", "doba", "akord"}],
  "tekst"}]}]}` + `taktova`, `tonalitet`; provjera oblika na serveru (`server/doc.py`), bez sekundi.
- Prijedlog: `{"dio": i, "takt": n, "stari": "Em", "novi": "G", "obrazlozenje"}`; usvajanje primijeni izmjenu na
  zadnju reviziju (ako se stari akord u međuvremenu promijenio → 409 „zastario“).

## Otvorena pitanja za Elvisa
1. Hosting (Hetzner VPS ili Fly.io) i domena; Google OAuth client ID (Google Cloud konzola).
2. Da li poziv kolaboratora treba ići i emailom (treba servis za slanje) ili je dovoljno u aplikaciji.
