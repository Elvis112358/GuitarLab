# Hosting: Railway (server + baza) i Cloudflare Pages (web)

Odlučeno 2026-12-06 (Elvis): server i Postgres na **Railwayu**, web aplikacija na **Cloudflare Pages**, program i
modeli na **GitHub Releases**. AWS tek ako zatreba (isti kod, isti Dockerfile).

```
korisnik ──► Cloudflare Pages (web, statični fajlovi, besplatno)
   │                 │  fetch (CORS: WEB_ORIGIN)
   │                 ▼
   │          Railway: server (Dockerfile, python -m server) ──► Railway Postgres
   │
   └─► program na računaru (GitHub Releases) ──► isti server (objava verzija)
```

Audio, trake i modeli nikad ne idu na server; server čuva naloge, akorde s tekstom, prijedloge i glasove.

## Šta je u repozitoriju

| Fajl | Čemu služi |
|---|---|
| `Dockerfile` | Slika servera (Python 3.11, samo `server/` i `requirements-server.txt`). Railway ga sam nađe. |
| `.dockerignore` | U sliku ne ulazi ništa osim servera (audio, trening, modeli, program ostaju vani). |
| `app/.node-version` | Verzija Nodea za build weba na Cloudflare Pages i u GitHub Actions. |
| `.github/workflows/testovi.yml` | Testovi servera i weba na svakom pushu; Railway može čekati da prođu. |

Server na hostingu: `GUITARLAB_HOST=0.0.0.0` (u Dockerfileu), port daje Railway (`PORT`), bazu `DATABASE_URL`
(Railway Postgres; server ga sam prebaci na psycopg). Lokalno se ništa ne mijenja: 127.0.0.1:8000 i SQLite.

## Koraci (prvi put)

Redoslijed je bitan jer svaka usluga treba adresu one prije: Railway daje adresu servera, Cloudflare adresu weba,
Google treba adresu weba, a server adresu weba (CORS).

### 1. GitHub
Kod mora biti na GitHubu (grana s fazom 6). Repozitorij može ostati privatan: Railway i Cloudflare ga čitaju preko
svojih GitHub aplikacija, kojima daš pristup samo ovom repozitoriju.

### 2. Railway: server i baza
1. Nalog na <https://railway.com> (prijava GitHubom), plan **Hobby** (5 $ mjesečno, uključeno 5 $ potrošnje).
2. **New Project → Deploy from GitHub repo →** izaberi `GuitarLab` i granu. Railway nađe `Dockerfile` (u logu
   „Using detected Dockerfile“). Prvi deploy će pasti dok ne upišeš varijable (tačka 4): to je očekivano.
3. U projektu **+ New → Database → PostgreSQL**.
4. Servis servera → **Variables**:
   | Varijabla | Vrijednost |
   |---|---|
   | `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` (referenca na bazu, ne kopiraj lozinku) |
   | `GUITARLAB_SECRET` | dug slučajan niz (vidi ispod); u meniju varijable izaberi **Seal** |
   | `GOOGLE_CLIENT_ID` | iz koraka 4 (dok ga nema, upiši privremeno `nije-podeseno`) |
   | `WEB_ORIGIN` | iz koraka 3, npr. `https://guitarlab.pages.dev` (bez `/` na kraju) |
   | `GUITARLAB_ADMINS` | tvoj email (admin pregled ispravki) |

   Tajni ključ napraviš sam, na svom računaru (ne šalji ga nikome):
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
5. Servis servera → **Settings**:
   - **Region:** EU (npr. europe-west4), blizu korisnika.
   - **Networking → Generate Domain**: dobiješ adresu tipa `https://guitarlab-server.up.railway.app`.
   - **Deploy → Healthcheck Path:** `/api/ping`.
   - **Deploy → Pre-deploy Command:** `python -m server migriraj` (migracije jednom po deployu, i kad bude više kopija).
   - **Wait for CI:** uključi (deploy tek kad prođu GitHub Actions testovi).
6. Provjera: `https://<adresa-servera>/api/ping` vraća `{"app":"guitarlab-server"}`.
7. Server pri objavi verzije provjerava YouTube link preko `https://www.youtube.com/oembed` (odlazni HTTPS, bez
   ključa, 5 s). Railway to dozvoljava bez podešavanja; ako YouTube ne odgovori, objava dobije 503 i može se ponoviti.

### 3. Cloudflare Pages: web
1. Nalog na <https://dash.cloudflare.com> → **Workers & Pages → Create → Pages → Connect to Git →** `GuitarLab`.
2. Podešavanja builda:
   | Polje | Vrijednost |
   |---|---|
   | Framework preset | None |
   | Root directory | `app` |
   | Build command | `npm run build:web` |
   | Build output directory | `dist-web` |
3. **Environment variables** (Production):
   | Varijabla | Vrijednost |
   |---|---|
   | `VITE_SERVER_URL` | adresa servera iz koraka 2 (npr. `https://guitarlab-server.up.railway.app`) |
   | `VITE_GOOGLE_CLIENT_ID` | iz koraka 4 (poslije njega ponovi deploy: vrijednost se upiše pri buildu) |
   | `VITE_PROGRAM_URL` | stranica izdanja programa na GitHubu |
4. Dobiješ adresu tipa `https://guitarlab.pages.dev`. Upiši je u Railway kao `WEB_ORIGIN`.

### 4. Google prijava
1. <https://console.cloud.google.com> → novi projekt „GuitarLab“.
2. **APIs & Services → OAuth consent screen:** External, naziv aplikacije, tvoj email za podršku. Dovoljni su
   osnovni podaci (email, ime): bez posebnih dozvola nema Googleove provjere aplikacije.
3. **Credentials → Create credentials → OAuth client ID → Web application.**
   **Authorized JavaScript origins:** adresa weba (`https://guitarlab.pages.dev`) i za razvoj `http://localhost:5174`.
   Redirect URI ne treba (dugme Google prijave radi bez njega).
4. Client ID (završava na `.apps.googleusercontent.com`, nije tajna) upiši u Railway (`GOOGLE_CLIENT_ID`) i
   Cloudflare (`VITE_GOOGLE_CLIENT_ID`), pa ponovi deploy weba.

### 5. Provjera i program
1. Otvori web, prijavi se Googleom, pogledaj Zajednicu.
2. Instalacija programa s pravim adresama:
   `python -m tools.paket --server-url https://<server> --web-url https://<web> ...` (ostali parametri u README-u).
3. U programu „Poveži nalog“, pa Objavi pjesmu; verzija se vidi na webu.

## Objava programa (GitHub Releases)
Izdanja su u javnom repozitoriju `Elvis112358/GuitarLab`:
- `kanal` (prerelease): stalne adrese `manifest.json` (modeli) i `program.json` (zadnja verzija programa); fajlovi
  se zamjenjuju pri svakoj objavi, a instalirani program ih čita,
- `modeli-<verzija>` (prerelease): težine modela,
- `v<verzija>` (latest): `GuitarLab-<verzija>-setup.exe`. „Latest“ je uvijek zadnji program, zato su `kanal` i
  `modeli-*` prerelease.

Redoslijed (svaku objavu Elvis odobrava; prije prve odluka o LGPL ffmpeg buildu):
1. Modeli prije prve objave programa: `python -m tools.objavi_modele --base-url
   https://github.com/Elvis112358/GuitarLab/releases/download/modeli-<v> --model <v>` (folder `out/objava-modela`).
2. Nova verzija: `python -m tools.verzija minor --novo "…"` (ili `patch`), commit.
3. Instalacija: `python -m tools.paket --server-url https://<server> --web-url https://<web>
   --izdanja-url https://github.com/Elvis112358/GuitarLab/releases/download/v<verzija> --ffmpeg <LGPL ffmpeg.exe>`.
4. Suha proba: `python -m tools.objavi_program --setup build/GuitarLab-<verzija>-setup.exe
   --program-json build/program.json [--modeli out/objava-modela --model <v>]` ispiše `gh` komande.
5. Objava: ista komanda s `--objavi`. Provjeri da su verzija programa, `program.json` i ime instalacije iste, pa
   napravi `kanal` ako ne postoji, `modeli-<v>` i `manifest.json` (ako su dati), `v<verzija>` i `program.json`.

Na Cloudflare Pages postaviti `VITE_PROGRAM_URL=https://github.com/Elvis112358/GuitarLab/releases/latest`
(Elvis), pa dugme „Preuzmi program“ na webu vodi na zadnju instalaciju. Instaliran program sam javi novu verziju
iz `program.json` i instalira je preko stare.

## Svaki sljedeći put
Push na granu koju Railway i Cloudflare prate: testovi (GitHub Actions) → Railway napravi novu sliku i pokrene
migracije → Cloudflare napravi novi build weba. Ništa ručno.

## Rast i troškovi (okvirno)

| Korisnika | Šta | Mjesečno |
|---|---|---|
| 20–200 | 1 kopija servera, mala baza | ~5–10 $ |
| 2.000 | isto, više RAM-a ako zatreba | ~10–20 $ |
| 20.000 | Railway Pro, 2+ kopije servera (Settings → Replicas), jača baza, backup | ~40–80 $ |

Web na Cloudflare Pages ostaje besplatan (statični zahtjevi nisu ograničeni). Potrošnja se vidi uživo u Railwayu
(**Usage**); postavi **Usage limit** da račun ne može preći iznos koji odrediš.

Prije desetina hiljada korisnika u kodu treba: pretragu Zajednice (`/api/songs`) prebaciti na upit u bazi sa
stranicama i ubrzati `/api/my/proposals` (sada dodatni upiti po prijedlogu). Server je bez stanja (JWT + Postgres),
pa više kopija radi bez izmjena.

## Domena (kasnije, opcionalno)
Kupi domenu (npr. preko Cloudflare Registrar), pa: web na `guitarlab.<domena>` (Pages → Custom domains), server na
`api.<domena>` (Railway → Networking → Custom Domain). Poslije toga promijeni `WEB_ORIGIN`, `VITE_SERVER_URL`,
Google „Authorized JavaScript origins“ i napravi novu instalaciju programa s novim adresama.
