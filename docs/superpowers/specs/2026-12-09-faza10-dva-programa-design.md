# Faza 10: dva programa kao .exe (dizajn)

Odobreno 2026-12-09 (Elvis). Izvor: plan `C:\Users\Elvis\.claude\plans\zelim-sljedecu-situaciju-1-bubbly-moore-of-c5fbdfaa-08a9-4845-8deb-af6fae9ff88b.md`, koraci 2a–2e.

## Namjera
Elvis želi da istovremeno koristi dva programa:
- **Admin**: za trening i pregled projekta, uvijek s najnovijim kodom s GitHuba.
- **Korisnički**: kakav korisnik skine s weba, da vidi koje su funkcije razvijene.

Oba su instalirani programi s ikonom i vlastitim prozorom, a ne kartica u pregledniku uz crnu konzolu. Verzija korisničkog programa se vidi, nova verzija zamijeni staru, a u programu piše šta je novo.

## Ciljevi
1. **Vlastiti prozor** (pywebview, WebView2), bez konzole. Zatvaranje prozora gasi program. `--preglednik` vraća staro ponašanje. Ako prozor ne može da se otvori, program se otvara u pregledniku.
2. **Verzije:**
   - jedan izvor je `desktop/__version__`,
   - `python -m tools.verzija patch|minor --novo "…"` diže verziju i dopisuje `desktop/izmjene.json`,
   - „O programu“ prikazuje verziju, datum i šta je novo, a u adminu i git commit.
   - Prva nova verzija je 0.2.0.
3. **Dvije instalacije koje rade istovremeno:**

   | | Korisnički „GuitarLab“ | Admin „GuitarLab Admin“ |
   |---|---|---|
   | Port | 47800 | 47801 |
   | Kod i podaci | vlastiti Python i kod | pokreće `.venv` i kod iz repoa |
   | Konfiguracija | — | `admin.json`: repo, server, web, port |
   | AppId | svoj | svoj |
   | Ikona | svoja | svoja |
4. **Admin ima najnoviji kod:**
   - pri startu `git fetch`,
   - ako je `main` iza `origin/main`, a repo je čist, nudi „Povuci najnoviji kod“ (`git pull --ff-only`, gradnja frontenda ako treba, restart),
   - inače samo upozorenje, a repo se ne dira.
5. **Korisnički se skida s weba:**
   - izdanje `v<verzija>` na GitHub Releases, a `program.json` i `manifest.json` u izdanju `kanal`,
   - web „Preuzmi program“ vodi na zadnje izdanje,
   - instalirani program sam javi novu verziju i instalira je preko stare,
   - objavu pravi `python -m tools.objavi_program`, a bez `--objavi` samo ispiše šta bi uradio. Svaku objavu Elvis odobrava.

## Šta nije u ovoj fazi
- Ekrani Projekt i Trening (faza 11).
- Web kolekcije i komentari (posebna sesija).
- Odluka o LGPL ffmpeg buildu je preduslov za prvu javnu objavu i ostaje na Elvisu.
- Mac: instalacija se ne mijenja i ne provjerava.

## Neuspjeh iako tehnički radi
- Program pokrenut preko `pythonw` padne ili nestane bez traga. Svaka greška pri pokretanju mora završiti u logu i u poruci na ekranu.
- Drugo pokretanje istog programa otvori drugi prozor ili javi grešku umjesto da dovede postojeći prozor naprijed.
- Admin povuče kod preko lokalnih izmjena ili na drugoj grani.
- Instalacija nove korisničke verzije ostavi dva unosa u „Aplikacije“.
- Admin i korisnički program se međusobno ometaju (isti port, isti podaci, ista prečica).
