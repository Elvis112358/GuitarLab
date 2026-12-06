# Faza 7: vrat gitare, tab i fokus mod u playeru (dizajn)

Datum: 2026-12-06. Spec iznad ovoga: `CLAUDE.md` (Dizajn: dogovorena pravila za vrat, tab i Fokus mod). Ekrani: platno „GuitarLab: dizajn playera“, artboardi `Main` (Player) i `Fokus`.

## Namjera
Faza 4 je vrat gitare, tab i fokus mod odgodila („Šta nije u ovoj fazi“), a nijedna kasnija faza ih nije preuzela. Bez njih player služi za slušanje i pregled akorada, ali ne za sviranje: ne vidi se gdje na vratu svirati, nema taba, i nema ekrana bez ometanja. To je ono zbog čega bi neko instalirao korisničku verziju. Elvis je 2026-12-06 odlučio da je ovo sljedeća faza, prije Tvog snimka (koji postaje faza 8).

## Ciljevi
1. **Podaci:** player dobija melodiju, bas i udarce iz analize, ne samo akorde.
2. **Vrat gitare** u playeru, s jednim slojem po izboru: Akordi, Melodija ili Bas. Vrat se može sakriti.
3. **Tab koji teče** ispod vrata, prati isti izbor sloja. Prekidač slojeva je vidljiv i kad je vrat sakriven.
4. **Fokus mod:** dugme Fokus pored Play otvara ekran samo sa trakom (tab), velikim „sada / sljedeće“, dobom u taktu, tekstom s akordima, pauzom i stopom.
5. Radi isto u admin i korisničkoj verziji programa.

## Šta nije u ovoj fazi
- Drugi tonalitet (− / +) i kapodaster; pravilo „Melodija i Bas samo u originalnom tonalitetu“ dolazi s njima.
- Izvoz u PDF, ekrani za mobitel i tablet, web player (web nema zvuk).
- Bolja melodija ili bas (promjena modela: posebna iteracija, Elvis odlučuje).
- Prepoznavanje takta 3/4 i 6/8: brojač doba pretpostavlja 4/4.
- Uređivanje nota ili hvatova, bojenje teksta riječ po riječ.

## Šta bi bio neuspjeh i kad tehnički radi
- Na vratu se vidi više slojeva odjednom.
- Vrat, tab ili kartice kasne za zvukom ili player počne trzati dok svira (crtanje na svaki kadar mora biti jeftino).
- Ulazak u fokus ili izlazak iz njega prekine reprodukciju, izgubi poziciju, petlju ili brzinu.
- Pjesma bez analize (samo provjereni akordi) ili bez melodije pukne player umjesto da sloj kaže da nema podataka.
- Tab akorada pokazuje hvat drugačiji od dijagrama na kartici „Sada“.

## Pristupi (Elvis izabrao A, 2026-12-06)
- **A. Sva tri sloja odmah, kao na platnu.** Melodija i bas se crtaju istim kodom, pa je dodatni posao mali; Elvis na svojim pjesmama odmah vidi koliko su melodija i bas dobri, što su i podaci za trening. Cijena: melodija iz vokala ima rupe (Bajaga 109 nota), pa sloj Melodija zna biti prazan.
- B. Prvo samo Akordi, Melodija i Bas sivi. Najmanje posla, ali pola dizajna čeka i isti kod se kasnije otvara ponovo.
- C. Akordi i Bas, Melodija tek s boljim modelom. Srednji put, ali melodija se kasnije ponovo radi.

## Kako radi

### Podaci (`desktop/player.py`)
`player_data` dodaje iz `work/<pjesma>/analysis.json`:
- `notes` i `bass`: liste `{s, e, p, gp, str, fret}` (vrijeme u sekundama, stvarni MIDI ton, ton na gitari, žica 0 = niska E, prag); note bez `str`/`fret` se izostavljaju;
- `beats`: lista vremena udaraca.

Uzimaju se i kad akordi dolaze iz provjerenog nacrta (`ground_truth`). Bez `analysis.json` sve tri liste su prazne. `PlayerData` u `app/src/lib/types.ts` dobija ista polja.

### Vrat gitare (`Fretboard.svelte`, SVG)
Izgled kao na platnu (`Main`): 6 žica, niska E dolje i visoka e gore, nazivi žica lijevo, pragovi 0–15 (do 17. ako analiza ima note iznad 15. praga, jer engine ide do `max_fret` 17; izmjena nakon završnog pregleda), oznake na 3, 5, 7, 9, 12 (dvostruka), 15 i 17, drvo #3A2318.
- **Akordi:** hvat trenutnog akorda iz `shapeFor` (isti kao dijagram na kartici), puni krugovi, korijen kao kvadrat, × za žicu koja ne svira. Ostali tonovi akorda na vratu (0–15) su obrisi. Tonovi akorda se računaju iz oznake: korijen i vrsta (dur, mol, 7, m7, maj7; nepoznata vrsta → samo dur ili mol trozvuk prema oznaci). Akord bez hvata u `shapeFor` prikazuje samo obrise tonova, a korijene kao kvadrat. `N` i `X` ostavljaju vrat prazan.
- **Melodija** (narandžasta #FF8A3D) i **Bas** (cijan #4FC3D9): puni krug s nazivom tona za svaku notu koja sada zvuči, obrisi s brojem 1 i 2 za sljedeće dvije note. U pauzi između nota nema punog kruga, a sljedeće note su i dalje označene.
- Sloj bez podataka (prazna lista) pokazuje natpis „Analiza nema melodiju za ovu pjesmu“ (odnosno bas), uz dugme Analiziraj ako `analysis.json` ne postoji.
- Iznad vrata: prekidač slojeva Akordi / Melodija / Bas (`aria-pressed`) i dugme „Sakrij vrat“ / „Prikaži vrat“. Ispod vrata kratko objašnjenje znakova, kao na platnu.
- `aria-label` opisuje stanje riječima („Vrat gitare, bas: sada F# na 2. pragu E žice, slijede …“).

### Tab (`Tab.svelte`, SVG)
- 6 linija, isti izbor sloja kao vrat. Prozor od 8 s vremena pjesme, trenutna pozicija na četvrtini širine; „Približi“ i „Udalji“ mijenjaju prozor (4, 8 ili 16 s).
- Iznad linija nazivi akorada na mjestu promjene, s „?“ za nesigurne (`flag`).
- **Akordi:** stupac brojeva iz istog hvata, na svaku drugu dobu dok akord traje (kao na platnu); bez udaraca jedan stupac po akordu.
- **Melodija i Bas:** broj praga na žici, na početku note.
- Klik na tab premota na to mjesto.
- Pomjeranje je jedna transformacija grupe (`translate`), a elementi se računaju samo kad se promijeni prozor ili sloj, da crtanje na svaki kadar ostane jeftino.

### Fokus mod (`Fokus.svelte`)
- Dugme **Fokus** (ikona `fullscreen`) u traci za reprodukciju, pored Play. Play i dalje svira u punom playeru.
- Fokus je sloj preko cijelog prozora programa u istom playeru, pa se zvuk, pozicija, petlja i brzina ne prekidaju.
- Sadržaj kao na platnu (`Fokus`): naziv pjesme s tonalitetom i tempom; prekidač Akordi / Melodija / Bas (isti izbor kao u playeru); stanje petlje i brzine (samo prikaz); veliko **Sada** i **Sljedeće** s opisom; **Doba X od 4**; tab (ista komponenta, veća); tekst, trenutni i sljedeći stih s akordima iznad; pauza, stop i vrijeme.
- Opis u „Sada / Sljedeće“: za akord „barre na N. pragu“ ili „otvoreni hvat“ (iz hvata); za notu „B žica, 7. prag“ ili „prazna E žica“. Uz Sljedeće: „za N doba“ (udarci do promjene); bez udaraca „za X s“.
- Tipke: razmaknica je pauza, Esc je stop. **Stop pauzira i vraća na puni player, a pozicija ostaje** (moja odluka; „stop“ ne vraća pjesmu na početak).

### Doba u taktu (`app/src/lib/player/beats.ts`)
Analiza zna gdje su udarci, ali ne i koji je prvi u taktu. Za svaku promjenu akorda uzme se najbliži udarac i njegov indeks po modulu 4; prva doba je ostatak na koji pada najviše promjena (izjednačeno: manji ostatak). „Doba X od 4“ se računa od toga. Pretpostavka 4/4 je ograničenje ove faze.

### Prostor za bolje note (Elvis 2026-12-06)
Melodija i bas će s vremenom dobiti bolje modele i prikaz kao u Guitar Pro (vidi `docs/trening-modela/README.md`, „Melodija i bas“). Ova faza zato:
- prenosi note kao opšti format `{s, e, p, gp, str, fret}`: `p` stvarni ton (za bas gitaru i notni zapis), `gp` ton kako se svira na gitari (pozicija na vratu); bolji model mijenja samo `analysis.json`, ne player;
- na vratu crta **sve** note koje zvuče u trenutku (ne samo jednu), pa je spremna za polifonu gitarsku dionicu;
- drži slojeve na jednom mjestu (`app/src/lib/player/layers.ts`: naziv, boja, odakle note): sloj „Gitara“ ili prikaz bas gitare s 4 žice je jedna nova stavka, prekidač i prikaz je pokupe sami;
- ne računa žicu i prag u prikazu: to ostaje u engineu (`engine/fretboard.py`), gdje se može učiti.
Notni zapis s trajanjima u taktovima (Guitar Pro) nije u ovoj fazi; tab koji teče je vremenski (sekunde), a notni prikaz je kasnije poseban (alphaTab).

### Pamćenje izbora
Sloj (Akordi / Melodija / Bas) i sakriven vrat se pamte u `localStorage`, za sve pjesme zajedno, kao mikser.

## Ograničenja
- Svelte 5 + TypeScript, isti kod za admin i korisničku verziju; dijagrami, vrat i tab se crtaju kao SVG, ikone su Material Symbols Rounded.
- Boje i fontovi iz `CLAUDE.md` (podloga #121819, krem #F2EADB, narandžasta #FF8A3D za melodiju, cijan #4FC3D9 za bas, Big Shoulders za nazive akorada).
- Pristupačnost: prave `<button>` kontrole, `aria-pressed` na prekidaču, `aria-label` na SVG-u, kontrast teksta 4.5:1, mete dodira ≥ 44 px.
- Logika bez prikaza (tonovi akorda, note sada i sljedeće, stupci taba, doba) ide u `app/src/lib/player/` i testira se (vitest) prije koda; `player_data` testom u pytestu.
- Audio, trake i tekst pjesme se ne commitaju i ne šalju (kao do sada).

## Ostavljeno graditelju
Tačne dimenzije i razmaci (prema platnu), da li je vrat ispod akorada ili ispod teksta na užem prozoru, imena pomoćnih funkcija i kako se dijeli kod između Taba u playeru i u fokusu.
