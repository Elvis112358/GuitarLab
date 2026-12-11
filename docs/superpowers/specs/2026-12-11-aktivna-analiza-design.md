# Aktivna i startna analiza (admin)

Odlučeno 2026-12-11 (Elvis). Nema novih ekrana: postojeći player i editor dobijaju po jedan padajući izbor „Analiza“, a prekidač nivoa četvrti položaj. Prvi prijedlog (tri nova ekrana, usvojena verzija sa slojevima po izboru, poređenje dvije analize) Elvis je odbio kao prekomplikovan.

## Zašto

Analiza pjesme sada ima nivoe (Brza, Srednja, Duboka; spec `2026-12-11-nivoi-analize-design.md`), ali nova analiza piše preko stare, pa se nivoi ne mogu porediti. Elvis želi:

- da sve urađene analize ostanu sačuvane i da u playeru bira koja je aktivna, pa je čuje i vidi;
- četvrti nivo, **Korisnička**: analizu kakvu daje korisnički program, da vidi šta korisnik dobija;
- da u editoru izabere iz koje analize kreću akordi (startna tačka), a da se akordi uređuju samo na toj analizi, da ne zbuni korisnika.

## Ciljevi

- **Biblioteka:** prekidač nivoa ima četiri položaja: Brza | Srednja | Duboka | Korisnička. Meni „Analiziraj“ na kartici dobija istu četvrtu stavku. Tooltip Korisničke: „Isto što dobija korisnik: Demucs trake i akordi s modelom koji korisnici imaju (sada v4), bez nota gitara.“
- **Svaka urađena analiza se čuva posebno.** Nova analiza istim nivoom zamijeni samo svoju sačuvanu kopiju; drugi nivoi ostaju.
- **Player:** u zaglavlju, iza Štimanja, polje **Analiza** u istom stilu kao Tonalitet i Tempo (mali natpis, ispod vrijednost sa strelicom). Klik otvara listu urađenih analiza (ime, ispod datum i model, npr. „11.12. · model v4“; startna ima „tvoji akordi“). Izbor odmah mijenja aktivnu analizu.
  - Aktivna analiza daje sve što je napravila: akorde, tonalitet, tempo, note na vratu i tabu, trake u mikseru.
  - Šta aktivna nije napravila (npr. Brza nema note gitara ni glavni vokal) ostaje iz analize koja je bila aktivna prije. Elvis: „to je okej“.
  - Na analizi koja nije startna nema dugmeta „Uredi akorde i tekst“; na njegovom mjestu prigušen tekst s ikonom katanca: „Akordi se uređuju na <startnoj>“.
  - Dok na pjesmi radi posao, izbor je onemogućen (tooltip: „Sačekaj da analiza završi“).
- **Editor (Akordi i tekst):** isto polje Analiza u gornjoj traci, lijevo od izbora pogleda Uz pjesmu / Tekst / Precizno. Ono je startna tačka za akorde.
  - Prije nacrta (panel „Pripremi pregled“) izbor kaže iz koje analize se pravi nacrt; zadana je najdublja.
  - Kad nacrt postoji, promjena traži potvrdu (Elvis izabrao „zamijeni uz upozorenje“): „Akordi iz <stare> s tvojim ispravkama zamijenit će se akordima iz <nove>. Stara verzija ostaje u istoriji (.arhiva i git).“ Potvrda pravi novi nacrt iz nove analize istim tokom kao „Pripremi pregled“.
  - Tekst pjesme ne dolazi iz analize i ne mijenja se. Kod pjesama gdje su akordi upisani u `akordi.txt` (iz teksta ili ručno), oznake akorada ostaju; startna analiza daje samo vremena.
- **Zadana aktivna analiza:** startna kad nacrt postoji, inače najdublja urađena (Duboka > Srednja > Brza > Korisnička). Izbor u playeru se pamti po pjesmi. Kad posao analize završi, aktivna postaje zadana; novu analizu Elvis bira u polju.

## Šta nije cilj

- Novi ekrani, poređenje dvije analize na jednom ekranu, procenat poklapanja.
- Biranje izvora po sloju (Vokal iz jedne, Lead iz druge analize).
- Korisnička verzija programa: ostaje ista (nema polja Analiza ni čuvanja više analiza). Usvojena verzija za korisnika dolazi s editorom za korisnika.
- Promjena modela v4, parametara analize ili sastava nivoa.
- Demucs preko ONNX-a (kasnije, uz čišćenje koda i paketa).

## Kako se gradi

### Pristupi

1. **Aktivna analiza ostaje na starom mjestu, ostale su sačuvane kopije.** `work/<pjesma>/` (trake u `stems_model/`, `analysis.json`, `note_gitare.json`) je i dalje ono što cijeli program čita, a izbor u playeru vrati kopiju izabrane analize na to mjesto.
   - Sav postojeći kod (player, editor, objava, mjerenja, alati za trening) radi bez izmjene i uvijek vidi aktivnu analizu.
   - Pravilo „šta nije napravila ostaje iz prethodne“ dolazi samo od sebe: vraćaju se samo fajlovi koje izabrana analiza ima.
   - Cijena: disk (vidi niže) i kopiranje traka pri promjeni (sekunda-dvije).
   - **Izabrano.**
2. **Svaki dio programa čita izabranu analizu iz njenog foldera.** Bez kopiranja pri promjeni, ali ~50 mjesta u `desktop/` i `tools/` čita `work/<pjesma>/analysis.json` i `stems_model/` direktno, i sva bi trebalo mijenjati. Odbijeno: velika izmjena za istu korist.

### Čuvanje

- **Sačuvana analiza:** `work/<pjesma>/analize/<nivo>/` s fajlovima koje je ta analiza napravila:
  - `stems_model/` (sve trake i `info.json`), `analysis.json`, `note_gitare.json` ako postoji;
  - `analiza.json`: `{"nivo", "datum" (ISO), "model" (verzija engine parametara, npr. "v4"), "fajlovi": [relativne putanje], "dodaci": [npr. "vokali"], "prenesena": bool}`. Dodaci se vide u listi („11.12. · model v4 · + glavni vokal“).
- **Nije dio analize** i nikad se ne sklanja ni vraća: tekst i vremena riječi (`rijeci.json`, arhiva riječi), `pregled_kandidat.json`, `gp_poravnat.json`, `trajanja.json`, keš `sep/`.
- **Kad posao završi uspješno**, fajlovi koje je napravio kopiraju se u `analize/<nivo>/` (stara kopija tog nivoa se prvo obriše). Isto za dodatke iz playera (glavni vokal, SW klavir, note gitara, becruily): oni dopunjuju sačuvanu kopiju aktivne analize.
- **Disk:** trake su ~270 MB po analizi. Unutar `analize/` fajl koji je bajt-po-bajt isti kao u drugoj sačuvanoj analizi dijeli se hardlinkom (Brza, Srednja i Korisnička imaju iste Demucs trake), pa realno jedna Demucs i jedna Duboka garnitura po pjesmi. Fajlovi u `work/<pjesma>/` (aktivna) su uvijek prave kopije, jer alati pišu preko njih.
- **Aktivna:** `work/<pjesma>/aktivna.json` = `{"nivo": "<nivo>"}`; startna: `{"osnova": "<nivo>"}` u istom fajlu kad nacrt postoji. (Ime fajla i ključevi su izbor graditelja; bitno je da nijedno ne ide u git ni na server.)
- **Prelazak (jednom, pri prvom čitanju pjesme):** postojeći `work/<pjesma>/` se sačuva kao jedna analiza, `prenesena: true`, nivo po sadržaju: becruily gitara, glavni vokal ili SW klavir → Duboka; `note_gitare.json` → Srednja; inače Brza. Kad pjesma ima nacrt, ta analiza je i startna.

### Pokretanje analize

- Prije posla „analiza“ s nivoom (i Korisničkom), izlazi aktivne analize u `work/<pjesma>/` se sklone (već su sačuvani), da novi nivo ne naslijedi trake starog: `razdvoji` inače ponovo primijeni glavni vokal i SW klavir iz keša (`_reapply`). Demucs, becruily, karaoke i SW izlazi ostaju u kešu `sep/`, pa se modeli ne pokreću ponovo kad već postoje.
- **Korisnička** u admin programu: `razdvoji --bez-becruily`, pa `engine analyze-stems --config <engine korisnika>`, bez nota gitara i stereo gitara. Engine korisnika je zadnja verzija iz `engine/verzije/` koju bi `tools/objavi_modele.py` objavio (`latest_engine`); kad prvo izdanje bude objavljeno, verzija iz objavljenog manifesta.
- Posao koji ne uspije ili se otkaže ne mijenja sačuvane analize; aktivna se vrati iz kopije.

### Player

- `GET /api/songs/{id}/player` dobija `analize`: lista urađenih `{nivo, naziv, datum, model, startna}` i `aktivna` (nivo).
- `POST /api/songs/{id}/aktivna` `{"nivo"}`: vrati kopiju u `work/<pjesma>/` i zapamti; 409 dok na pjesmi radi bilo koji posao (i poravnanje teksta); 404 za nivo koji nije urađen.
- Kad aktivna nije startna, player prikazuje akorde iz `analysis.json` te analize, ne nacrt iz `ground_truth` (danas nacrt ima prednost uvijek kad postoji). Kad je aktivna startna, ponašanje je kao danas.

### Editor

- `GET` podataka editora dobija istu listu i `osnova`.
- Promjena osnove kad nacrt postoji: potvrda u prozoru (`confirm`), pa: aktivna = nova osnova; postojeći `ground_truth/<pjesma>.json` i `akordi.txt` idu u `.arhiva/` kao danas (`archive_file`); nacrt se pravi istim tokom kao „Pripremi pregled“ (posao `priprema`).
  - Pjesma kojoj su akorde predložili modeli (postoji `tekst.txt`, tok „Zalijepi tekst“ iz faze 11A): `akordi.txt` se vrati na sam tekst iz `tekst.txt`, pa akordi dolaze iz nove analize.
  - Pjesma s akordima upisanim iz teksta, PDF-a ili ručno (nema `tekst.txt`): oznake akorada ostaju, nova analiza daje samo vremena.

### Frontend

- Jedna komponenta `AnalizaIzbor.svelte` za player i editor: dugme s imenom analize i strelicom, lista `role="listbox"` s opcijama najmanje 44 px visine, tastatura (strelice, Enter, Esc), izabrana s narandžastom tačkom (kao na mockupu koji je Elvis odobrio).
- Prekidač nivoa (`NivoPrekidac.svelte`) i meni „Analiziraj“: četvrta stavka `korisnicka`.
- Bez izbora kad pjesma ima samo jednu analizu: polje tada pokazuje samo ime, bez strelice.

## Ograničenja

- Samo admin program; korisnička verzija se ne mijenja.
- Nikad ne pushati i ne spajati u `main` bez Elvisa.
- Audio ne ide na server; `analize/` je u `work/` (nije u gitu).
- Model v4 se ne mijenja. Sinan ne ulazi u učenje.
- Testovi ne diraju Elvisove prave `training/` i `work/` (tmp_path).
- Testovi: `pytest` za čuvanje i vraćanje analize (samo fajlovi te analize, ostalo ostaje), hardlink dijeljenje u `analize/` i prava kopija na vrhu, prelazak postojeće pjesme po sadržaju, posao koji ne uspije, 409 dok radi posao, player bez nacrta kad aktivna nije startna, promjena osnove (arhiva i novi nacrt), komande Korisničke; `vitest` za `AnalizaIzbor` (lista, tastatura, jedna analiza) i katanac umjesto „Uredi akorde i tekst“; `npm run check` bez upozorenja.

## Dopune pri planiranju (2026-12-11)

Nađeno u kodu pri pisanju plana (`docs/superpowers/plans/2026-12-11-aktivna-analiza.md`):

- **Nacrt akorada danas ne dolazi iz analize nivoa.** `tools/groundtruth.py` pravi nacrt iz starih traka `work/<pjesma>/stems/` (DSP ili demucs-onnx), a ne iz `stems_model/`. Da bi startna analiza zaista bila startna tačka, nacrt čita trake aktivne analize (`stems_model/`), a stare trake ostaju rezerva kad njih nema.
- **Analiza nivoom uvijek ponovo slaže trake.** Prije posla se izlazi aktivne sklone, pa razdvajanje ide uvijek. Modeli se ne pokreću ponovo jer su njihovi izlazi u kešu `sep/`; ostaje slaganje i upis traka (do minute).
- **Slojevi Lead i Ritam** su u `analysis.json`, ne samo u fajlovima. Kad aktivna analiza nema note gitara, player ih uzima iz `analysis.json` analize iz koje su ostale note gitara. Red ispod zaglavlja kaže odakle.
