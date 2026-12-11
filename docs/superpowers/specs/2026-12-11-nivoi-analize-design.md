# Nivoi analize i prikaz faza (admin)

Odlučeno 2026-12-11 (Elvis). Mockupi su na platnu „GuitarLab: dizajn playera“, u redu „Analiza pjesme: nivoi i faze (admin)“: `AnalizaNivo` (prekidač uz drop zonu) i `AnalizaFaze` (analiza u toku, gotovo).

Prvi prijedlog (prozor s karticama i opisom svake faze) Elvis je odbio kao preobiman: ne treba svaki put čitati šta nivo radi, dovoljan je tooltip. Od dvije lagane varijante izabrao je prekidač uz drop zonu (A), a ne pitanje poslije svakog prevlačenja (B).

## Zašto

Analiza nove pjesme u admin programu traje predugo. Upload odmah pokrene cijeli posao „analiza“, bez izbora, i to traje oko 30 minuta za pjesmu s gitarom. Uz to, kartica pjesme ne govori šta se radi, samo nazive koraka. Elvis želi:

- da bira koliko duboko se pjesma analizira;
- da vidi koja faza radi, šta radi i koliko je otprilike ostalo.

Da li spori koraci stvarno popravljaju rezultat još nije izmjereno. To je posebna, kasnija analiza.

## Ciljevi

- Tri nivoa analize u admin programu:
  - **Brza**: quick win.
  - **Srednja**: fiksan sastav s najboljim odnosom vremena i rezultata; zadani izbor.
  - **Duboka**: sve analize koje program ima.
- Izbor je mali prekidač s tri položaja (Brza | Srednja | Duboka) uz drop zonu u biblioteci. Izbor se pamti; prevlačenje pjesme odmah pokreće analizu tim nivoom, bez pitanja. Šta nivo radi i koliko traje piše samo u tooltipu.
- Kartica pjesme za vrijeme analize prikazuje traku po fazi i jedan red teksta: faza, pod-korak, „još oko N min“, „Otkaži“. Objašnjenje faze je samo u tooltipu na ikoni info.
- Procjena trajanja = dužina pjesme × brzina koraka izmjerena na ovom računaru. Brzina se popravlja nakon svake analize.
- Kad je analiza gotova: jedan red („Analizirano za 12:40. h-mol, 129 BPM.“) i dugmad za dodatke koji nisu urađeni.

## Šta nije cilj

- Izbor pojedinačnih koraka kvačicama. Elvis je izabrao tri nivoa.
- Korisnička verzija. Ona ostaje kakva jeste: nema prekidača; njen posao „analiza“ se ne mijenja.
- Prozor ili pitanje pri svakoj analizi.
- Polje za tekst uz izbor nivoa: tekst se i dalje unosi preko „Zalijepi tekst“.
- Mjerenje kvaliteta sporih koraka.
- Paralelno izvršavanje faza.
- GPU i brži modeli.
- Promjena modela v4 ili parametara analize. Engine samo počinje javljati pod-korake.

## Nivoi (sastav je fiksan)

Trajanja su za pjesmu od 4:12, po mjerenjima od 9. i 10. 12.

| Faza (id) | Koraci posla | Brza | Srednja | Duboka |
|---|---|---|---|---|
| Razdvajanje traka (`razdvajanje`) | `razdvajanje`, Demucs 6 traka, ~1,5× dužine | ✓ | ✓ | ✓ |
| … becruily gitara | unutar `razdvajanje`, ~5× dužine | – | – | ✓ (sam se preskoči kad gitara nije glavna) |
| Glavni i prateći vokal (`vokali`) | `karaoke`, ~7× dužine | – | – | ✓ |
| Klavir (SW) (`klavir`) | `klavir_sw`, ~8× dužine | – | – | ✓ |
| Note gitara (`gitare`) | `stereo` + `gitara`, 2–7 min | – | ✓ | ✓ |
| Ritam, akordi i tonalitet (`akordi`) | `akordi`, ~2 min | ✓ | ✓ | ✓ |
| Tekst uz pjesmu (`tekst`) | `rijeci` + `priprema` (tok faze 11A za nacrt sa samo tekstom), 1–2 min | – | – | ✓ samo kad pjesma ima tekst |

- Ukupno: Brza ~8 min, Srednja ~13 min, Duboka ~1 h 40 min.
- Redoslijed u Dubokoj: razdvajanje → vokali → klavir → note gitara → akordi → tekst. Akordi idu poslije vokala, jer se sloj Vokal računa iz glavnog vokala; tako se akordi računaju samo jednom.
- Brza i Srednja razdvajaju bez becruilyja. Za to `tools/razdvoji.py` dobija zastavicu `--bez-becruily`, a `info.json` tada bilježi `"becruily": "preskočeno"`.

## Kako se gradi

### Pristupi koje sam razmotrio

1. **Nivo se pretvara u korake na serveru** (`commands_for("analiza", ref, root, nivo)`).
   - Jedan izvor istine, lako se testira.
   - Postojeće spajanje istog posla (pjesma + vrsta) ostaje.
   - **Izabrano.**
2. **Frontend šalje listu koraka.**
   - Fleksibilnije, ali sastav nivoa bi živio u UI-u, a server bi morao provjeravati proizvoljne liste.
   - Odbijeno.
3. **Kvačice po fazi** (prvi prijedlog od 2026-12-11).
   - Elvis je izabrao tri nivoa.
   - Odbijeno.

Za izgled izbora: prozor s karticama nivoa (odbijen, preobiman), pitanje poslije prevlačenja (B, klik više po pjesmi) i prekidač uz drop zonu (A). **Izabran A.**

### Backend

- `desktop/jobs.py`:
  - `NIVOI = ("brza", "srednja", "duboka")`; zadano je `"srednja"`.
  - `commands_for("analiza", ref, root, nivo="srednja")` gradi korake po tabeli.
  - Ostale vrste posla ignorišu nivo.
  - `Job` dobija `nivo` (None za ostale vrste) i `phases`. `phases` je lista `{id, naziv, opis, koraci: [imena koraka], procjena_s, trajanje_s, stanje}`.
  - Svaki korak bilježi početak i kraj. Kad su svi koraci faze gotovi, faza dobija `trajanje_s`, a `trajanja` se ažuriraju.
  - `to_dict` vraća i `nivo`, `phases`, `pocetak` (epoch s) i `korak_pocetak`.
  - `JobQueue.submit(kind, ref, nivo=None)`: aktivan posao iste pjesme i vrste se vraća kakav jeste, i kad je tražen drugi nivo (Elvis prvo otkaže).
  - Korisnička `make_commands` prima nivo i ignoriše ga.
- **Ponovna analiza:**
  - Kad su trake već razdvojene, faza razdvajanja se preskače, kao danas.
  - Izuzetak je Duboka: kad `info.json` kaže da becruily nije korišten, a `guitar_share ≥ GUITAR_MAIN` i model postoji, razdvajanje ide ponovo. Ponovno razdvajanje već primjenjuje glavni vokal i SW klavir iz keša u `sep/`.
- **Faza „Tekst uz pjesmu“** radi samo kad je pri pokretanju `akordi.txt` nacrt sa samo tekstom (`lyrics_only_chart`). Inače se ne pojavljuje u listi faza. (Nova pjesma iz uploada nema teksta, pa za nju ove faze nema; tekst se doda kasnije preko „Zalijepi tekst“, kao danas.)
- **Faze vokali i klavir** koriste postojeće komande (`--samo karaoke`, `--samo klavir`). Akordi iz posla „vokali“ se ovdje ne ponavljaju.
- **Nova vrsta posla `gitare`** (admin): `stereo` + `gitara` + `akordi`, za dugme „Dodaj note gitara“ u playeru.
- **`desktop/trajanja.py`** (novo):
  - Pamti `sekundi rada po sekundi pjesme` za svaki korak u `data_dir()/trajanja.json`.
  - Nova vrijednost je prosjek stare i izmjerene (pola-pola), da jedna čudna pjesma ne pokvari procjenu.
  - Početne vrijednosti iz mjerenja:
    - `razdvajanje` 1,5 (uz becruily 6,5);
    - `karaoke` 7;
    - `klavir_sw` 8;
    - `stereo` 0,05;
    - `gitara` 1,2;
    - `akordi` 0,5;
    - `rijeci` 0,4;
    - `priprema` 0,1.
  - Pokvaren fajl → početne vrijednosti, bez rušenja.
  - Dužina pjesme se čita iz audio fajla bez dekodiranja cijelog fajla, istim alatom koji backend već koristi za audio (izbor je na graditelju). Kad dužina nije poznata, procjene nema („—“).
- **`GET /api/analiza/nivoi?song=<id>`** (admin) vraća tri nivoa s fazama i procjenom ukupnog trajanja, za tooltip. Bez `song` procjena je za pjesmu od 4 minute („oko 13 min za pjesmu od 4 min“).
- **Upload:** `POST` upload prima `nivo` u query stringu (nepoznat → 400); posao „analiza“ se pokreće s tim nivoom. `POST /api/songs/{id}/jobs` prima `{"vrsta": "analiza", "nivo": ...}`.
- **Engine:**
  - `analyze_stems(..., progress=None)` javlja pod-korake redom: `udarci`, `akordi`, `melodija`, `bas`, `gitare`, `tonalitet`.
  - `python -m engine analyze-stems ... --progress` ih ispisuje kao JSON redove `{"korak", "gotovo"}`, kao ostali alati.
  - Rezultat analize se ne mijenja.

### Frontend

- **`NivoPrekidac.svelte`** (samo admin): segmentirani prekidač s tri položaja, `role="radiogroup"`, svaki položaj `role="radio"` od najmanje 44 px visine.
  - Izabrani položaj je krem s tamnim slovima i narandžastom lampicom (motiv lampice iz loga); ostali su prozirni.
  - Tooltip (`role="tooltip"`, `aria-describedby`) na prelaz mišem i fokus: „Srednja, oko 13 min“ i jedna rečenica šta nivo radi.
  - Izbor se pamti u `localStorage` (`guitarlab.nivo`), zadano je Srednja.
- **Biblioteka:** prekidač stoji u `DropZone` između teksta i dugmeta „Dodaj pjesmu“. Upload šalje izabrani nivo. Podnaslov drop zone postaje samo „mp3 ili wav“.
- **`SongCard`:** „Analiziraj“ postaje podijeljeno dugme: glavni dio pokreće zapamćeni nivo i pokazuje njegovo ime („Analiziraj Srednja“ s imenom prigušeno), a strelica otvara meni s tri nivoa i procjenom za tu pjesmu. Izbor iz menija ne mijenja zapamćeni nivo.
- **`JobSteps.svelte`:** isti izgled kao danas (traka po koraku), ali po fazama:
  - traka faze koja radi se puni po procjeni (proteklo / procjena, najviše 95 %); bez procjene pulsira kao danas;
  - ispod traka jedan red: „<Faza>: <pod-korak>“, ikona info s tooltipom (rečenica faze), desno „još oko N min“ (zbir procjena preostalih faza) i „Otkaži“;
  - poslovi bez nivoa (razdvajanje, priprema, vokali, klavir, rijeci, gitare) dobijaju isti prikaz, s jednom fazom po koraku.
- **Gotovo:** jedan red s ikonom: „Analizirano za m:ss. <tonalitet>, <tempo> BPM.“ i dugmad „+ Glavni vokal (~29 min)“, „+ Klavir (SW) (~34 min)“, „+ Note gitara“ za ono što nije urađeno, te „U redu“ koje red sklanja. Red živi samo u memoriji programa.
- **Greška:** red pokaže poruku greške i „Pokušaj ponovo“ (isti nivo); gotove trake se ne razdvajaju ponovo.
- **Player:** dugme „Dodaj note gitara“ uz postojeće dodatke, kad pjesma nema `note_gitare.json`.
- **Rečenice faza** (samo u tooltipu, stalne, u frontendu):
  - Razdvajanje: „Model sluša cijelu pjesmu i dijeli je na šest traka: vokal, gitaru, bas, bubnjeve, klavir i ostalo.“
  - Vokali: „Odvajam glavni glas od pratećih, za karaoke i sloj Vokal na vratu.“
  - Klavir: „Drugi model izdvaja klavir i klavijature čistije od Demucsa.“
  - Note gitara: „Na gitarskoj traci tražim svaku notu i dijelim gitare na lijevu i desnu, za slojeve Lead i Ritam.“
  - Akordi: „Iz traka tražim udarce i takt, prepoznajem akorde i tonalitet, pa pratim melodiju vokala i bas i raspoređujem note po vratu.“
  - Tekst: „Slušam glavni vokal i tražim kad počinje svaka riječ teksta.“
- **Rečenice nivoa** (tooltip prekidača):
  - Brza: „Trake (Demucs), pa akordi, tempo i tonalitet. Vrat ima Vokal i Bas, bez Lead i Ritam gitare.“
  - Srednja: „Brza i note gitara za Lead i Ritam. Glavni vokal, klavir i becruily se dodaju kasnije iz playera.“
  - Duboka: „Sve: becruily gitara, glavni i prateći vokal, SW klavir, note gitara, akordi i tekst ako postoji.“
- **Nazivi pod-koraka:**
  - postojeći iz `view.ts`;
  - novi za engine: Udarci i takt, Akordi, Melodija vokala, Bas, Note na vratu, Tonalitet.

## Ograničenja

- Admin program.
- Nikad ne pushati i ne spajati u `main` bez Elvisa.
- Audio ne ide na server.
- Model v4 se ne mijenja.
- Sinan ne ulazi u učenje.
- Ne dirati Elvisove prave `training/` i `work/` u testovima.
- Testovi: `pytest` za `commands_for` po nivou, `trajanja` (prosjek, pokvaren fajl), procjene i upload s nivoom; `vitest` za prikaz faza (napredak, 95 % kapa, bez procjene, „još oko“) i pamćenje nivoa; `npm run check` bez upozorenja.

## Prepušteno graditelju

- Kako se čita dužina mp3 na backendu.
- Raspored komponenti u Svelteu.
- Tačan izgled pulsiranja i ikone (Material Symbols, kao na platnu).
- Gdje se u `jobs.py` mjeri vrijeme koraka.
