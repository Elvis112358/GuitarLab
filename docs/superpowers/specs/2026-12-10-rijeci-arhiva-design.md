# Vremena riječi: otporno čitanje, arhiva i vraćanje zadnje dobre verzije

Odlučeno 2026-12-10 (Elvis). Nastavak „Teksta uz pjesmu“ (spec `2026-12-09-tekst-uz-pjesmu-design.md`, plan 1 urađen na grani `tekst-uz-pjesmu-1`). Mockup na platnu: ploča „Vremena riječi: poruka kad je vraćena zadnja dobra verzija“ (`PorukaRijeci.dc.html`, red „Tekst u pogledu Uz pjesmu“).

## Zašto

`work/<pjesma>/rijeci.json` drži vremena riječi. Danas:

- jedan neispravan unos poništi sva vremena pjesme (`desktop/rijeci.py` vrati `None`), a player se tiho prebaci na procjenu, bez ikakve poruke;
- `tools/poravnaj_tekst.py` piše fajl direktno preko starog, pa prekid usred pisanja ostavi polovičan fajl;
- `tools/groundtruth.py` (`chords_from_lyrics`) na istom fajlu pukne greškom.

Plan 2 donosi ručne ispravke vremena (`rucno: true`). Whisperova vremena se ponovo izračunaju za par minuta, ručne ispravke ne mogu. Zato je „zadnja dobra verzija“ najvažnija baš za njih.

## Ciljevi

- Loš unos pogađa samo svoju riječ; sve ostale riječi rade.
- Program pamti zadnje dobro stanje i u nevolji se **sam vraća** na njega (Elvis: opcija A, bez pitanja).
- Korisnik dobija jasnu poruku šta je vraćeno; poruka stoji dok je ne zatvori s „U redu“.
- **Oštećeni fajl se uvijek sačuva** u arhivi pjesme, nikad se ne briše.
- Fajl se nikad ne ostavi polovičan.

## Ne-ciljevi

- Opšta istorija za sve radne fajlove (`akordi.txt` i ostalo): veći posao, preklapa se s istorijom izmjena u editoru (pristup 3, odbijen za sada).
- Ekran za pregled arhive i ručni izbor starije verzije.
- Sinhronizacija arhive sa serverom (plan 3 šalje samo važeća vremena).

## Anti-ciljevi (neuspjeh i kad tehnički radi)

- Ručna ispravka izgubljena bez traga.
- Player ne radi ili ne svira zbog lošeg `rijeci.json`.
- Narandžasta ili crvena „greška“ koju korisnik mora rješavati: poruka je obavijest šta je program uradio.
- Poruka koja se pojavljuje pri svakom otvaranju iste pjesme iako je zatvorena.

## Pristupi

1. **Jedno mjesto za čitanje i pisanje, s arhivom** (izabrano). Mali modul koji koriste svi: poravnanje, player, „Pripremi pregled“, kasnije editor iz plana 2. Provjera unosa, sigurno pisanje, arhiva zadnjih verzija, popravka pri čitanju, poruka. Malo više koda, ali plan 2 dobije gotovu zaštitu za ručne ispravke.
2. **Samo otporno čitanje i sigurno pisanje, bez arhive.** Jeftino, ali nema vraćanja na zadnju dobru verziju; ručne ispravke ostaju nezaštićene. Odbijeno.
3. **Opšta istorija za sve radne fajlove.** Najjače, ali veliko i preklapa se s istorijom editora. Za kasnije.

## Kako radi

### Modul

Nov modul `tools/rijeci.py`: samo standardna biblioteka, jer ga koristi i `tools/poravnaj_tekst.py` u `.venv-tekst`. `desktop/rijeci.py` (spajanje sa stihovima nacrta) i `tools/groundtruth.py` čitaju preko njega; niko drugi ne čita ni ne piše `rijeci.json` direktno.

### Ispravan unos

Riječ `{line, i, s, e, p}` (plus opciono `rucno`) je ispravna kad:

- `line` i `i` su cijeli brojevi ≥ 0;
- `s` i `e` su konačni brojevi, `0 ≤ s ≤ e`;
- `p` je broj u [0, 1];
- par `(line, i)` se ne ponavlja (drugi i svaki sljedeći isti par je neispravan).

Fajl je **oštećen u cjelini** kad nije čitljiv JSON, nije objekat, nema `tekst_sha` (tekst) ili `words` (lista). Ostala polja (`model`, `jezik`, `vokal`, `ponovo`) se čuvaju kakva jesu i ne provjeravaju.

Unos koji je ispravan, ali se ne može smjestiti u stihove (npr. `line` veći od broja stihova), nije oštećenje: ostaje u fajlu i samo se ne koristi, kao danas.

### Pisanje

`spremi(work_dir, data)`:

1. Provjeri sve unose. Ako je ijedan neispravan, **ne piše ništa** i javi grešku (pozivalac: poravnanje izađe s greškom; editor iz plana 2 odbije ispravku s porukom).
2. Ako postoji trenutni `rijeci.json` i ispravan je u cjelini, kopira ga u arhivu, osim ako je isti kao najnovija arhivska verzija.
3. Piše u privremeni fajl pa ga zamijeni (`os.replace`, uz kratko ponavljanje na Windowsu kao `desktop/preuzimanje.replace_file`).

### Arhiva

- Mjesto: `work/<pjesma>/.arhiva/rijeci/`.
- Dobre verzije: `rijeci-<GGGGMMDD-HHMMSS>.json`, čuva se **zadnjih 5**; starije se brišu.
- Oštećeni fajlovi: `ostecen-<GGGGMMDD-HHMMSS>.json`, sačuvan bajt po bajt; **nikad se ne brišu automatski** (ako postanu problem, odluka je Elvisova).
- Vrijeme u imenu je lokalno vrijeme spremanja; iz njega se piše „10.12. u 18:40“ u poruci.
- `work/` ne ide u git, pa ni arhiva.

### Čitanje i popravka

`ucitaj(work_dir, tekst_sha)` vraća vremena i, ako je nešto popravljeno, poruku. Tri slučaja (isti kao na platnu):

1. **Fajl oštećen u cjelini.** Sačuva ga kao `ostecen-…`. Uzme najnoviju arhivsku verziju koja je ispravna i ima isti `tekst_sha` kao trenutni `tekst.txt`, i vrati je na mjesto `rijeci.json`. Poruka: „Vremena riječi su bila oštećena, pa je vraćena verzija od {datum}. Oštećeni fajl je sačuvan u arhivi pjesme.“
2. **Pojedini unosi neispravni.** Sačuva cijeli fajl kao `ostecen-…`. Svaki loš unos zamijeni unosom s istim `(line, i)` iz najnovije arhivske verzije s istim `tekst_sha`, ako ga tamo ima; inače ga izbaci (ta riječ se procjenjuje iz akorada, kao pjesma bez vremena). Popravljen fajl se upiše na mjesto `rijeci.json` (sigurno pisanje, bez arhiviranja oštećenog). Poruka: „Za {n} riječi vremena nisu bila ispravna: {k} je vraćeno iz verzije od {datum}, a {m} se procjenjuje iz akorada. Oštećeni fajl je sačuvan u arhivi pjesme.“ (dio s datumom otpada kad je k = 0, dio s procjenom kad je m = 0; padeži po broju).
3. **Oštećen, a dobre verzije nema.** Sačuva ga kao `ostecen-…` i ukloni `rijeci.json` (premješta, ne briše), pa pjesma radi kao bez vremena riječi. Poruka: „Vremena riječi su oštećena, a starija verzija ne postoji, pa se tekst procjenjuje iz akorada. Oštećeni fajl je sačuvan u arhivi pjesme.“

Popravka se dešava jednom: poslije nje je `rijeci.json` ispravan, pa sljedeće čitanje ništa ne mijenja.

`tekst_sha` koji se ne slaže s trenutnim tekstom **nije oštećenje** (tekst je promijenjen poslije poravnanja): ponašanje ostaje kao danas (player bez vremena, „Pripremi pregled“ traži ponovno poravnanje), bez poruke.

### Poruka

- Popravka upiše poruku u `work/<pjesma>/.arhiva/rijeci/poruka.json` (vrsta, datum vraćene verzije, brojevi). Poruka ostaje dok je korisnik ne zatvori; „U redu“ briše taj fajl preko rute u `desktop/`.
- Nova popravka zamijeni staru poruku.
- Podaci playera dobijaju polje uz `words`, npr. `words_notice` (struktura, ne gotov tekst); tekst slaže frontend po platnu.
- Prikaz: u zaglavlju prozora teksta (`LyricsWindow.svelte`), ispod reda s „Prati pjesmu“, u modovima `vrat` i `bez_vrata`, i u editoru iz plana 2. Neutralne boje (panel #1B2527, okvir #2F4044, krem tekst, prigušena ikona `history` ili `info`), `role="status"`, dugme „U redu“. Tekst pjesme teče i dok poruka stoji.
- U Fokusu se poruka ne prikazuje (Fokus ostaje minimalan); vidi se po povratku u puni player.
- „Pripremi pregled“ (`chords_from_lyrics`) koristi isto čitanje: na popravljenim vremenima nastavlja, a poruka čeka u playeru.

## Šta je ostavljeno graditelju

- Tačna imena funkcija i rute za „U redu“ (po uzoru na postojeće rute u `desktop/`).
- Oblik strukture `words_notice` i padeži u poruci 2.
- Kako se `desktop/rijeci.py` prilagodi: spajanje sa stihovima ostaje isto, mijenja se samo izvor podataka.
- Testovi: po jedan za svaki od tri slučaja, za odbijeno pisanje neispravnih podataka, za arhivu (zadnjih 5, bez duplikata), za prekinuto pisanje (stari fajl ostaje), za poruku koja nestaje poslije „U redu“ i ne vraća se pri ponovnom otvaranju.

## Moje odluke (Elvis može ispraviti)

- Arhiva drži zadnjih 5 dobrih verzija; oštećeni fajlovi se ne brišu automatski.
- Vraća se samo verzija s istim tekstom (`tekst_sha`); verzija za drugi tekst ne bi dala nijedno vrijeme.
- Neispravni podaci se nikad ne pišu: poravnanje i editor dobiju grešku umjesto da pokvare fajl.
- Poruka se ne prikazuje u Fokusu.
- Modul je u `tools/`, jer ga koristi i poravnanje u `.venv-tekst`.
