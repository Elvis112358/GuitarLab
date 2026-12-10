# Note (Vokal, Lead gitara) i raspored na vratu: mjere (faza 11 B)

Spec: `docs/superpowers/specs/2026-12-09-faza11b-vokal-lead-vrat-design.md`. GP fajlovi se koriste samo interno; ovdje su samo brojke i nazivi pjesama.

## Proba basic-pitcha (2026-12-09)
- **Okruženje:** `.venv-sep` (Python 3.11.15). U njega je instaliran `basic-pitch==0.4.0 --no-deps`, uz `pretty_midi`, `resampy` 0.4.3 (već bio tu) i `mir_eval` 0.8.2. numpy je ostao 2.4.6, TensorFlow nije instaliran, a onnxruntime je 1.32.0 (već bio tu).
- **Model:** `basic_pitch/saved_models/icassp_2022/nmp.onnx` (`ICASSP_2022_MODEL_PATH` sam bira ONNX kad TensorFlowa nema). TensorFlow se ne učitava (`"tensorflow" not in sys.modules`). Upozorenja o CoreML, TFLite i TF su samo obavijesti.
- **Libar**, gitarska traka (becruily, 328,9 s), pragovi 0,5 / 0,3, najkraća nota 80 ms:
  - 3 199 nota;
  - učitavanje 2,8 s, predviđanje 13,3 s na CPU-u;
  - amplitude od 0,20 do 0,89, medijan 0,48.
- Note ne dolaze sortirane po vremenu, pa ih alat sortira.
- **Zaključak:** ONNX put radi u `.venv-sep`. Rezerve (`.venv-pitch`, TensorFlow samo za admin) zasad ne trebaju.

## GP poravnat sa snimkom (2026-12-09)
`python -m tools.gp_poravnaj --training training/batch2 --work work/batch2` piše `work/batch2/<pjesma>/gp_poravnat.json` (nikad u git).

Postupak:
- chroma GP nota (po GP tempu, ponavljanja razmotana) i chroma snimka bez bubnjeva idu kroz DTW s podnizom na 10 Hz;
- pomak tona bira najbolje poravnanje od četiri kandidata po profilu tonova (i 0);
- početak note se primakne onsetu u traci instrumenta (±50 ms).

Takt je dobar kad je sličnost ≥ 0,6. Pjesma je uspjela kad je dobrih taktova bar 50 %.

| Pjesma | Pomak | Kvalitet | Dobri taktovi | Uspjelo |
|---|---|---|---|---|
| Atomsko Sklonište - Johnny | +0 | 0.73 | 89 % | da |
| Bijelo Dugme - Ipak poželim neko pismo | +0 | 0.56 | 41 % | ne |
| Bijelo Dugme - Đurđevdan | +0 | 0.72 | 96 % | da |
| Gibonni - Libar | +0 | 0.80 | 100 % | da |
| Hanka Paldum - Voljela sam voljela | +0 | 0.73 | 96 % | da |
| Haris Džinović - Dajte vina hoću lom | +2 | 0.61 | 56 % | da |
| Parni Valjak - Sve još miriše na nju | +2 | 0.66 | 72 % | da |
| Pink Floyd - Wish You Were Here | +0 | 0.73 | 89 % | da |
| Queen - You Don't Fool Me | +1 | 0.64 | 65 % | da |
| Smak - Profesor | +0 | 0.75 | 96 % | da |
| Toma Zdravković - Ispod palme | +1 | 0.53 | 25 % | ne |
| Valentino - Oka tvoja dva | +0 | 0.70 | 88 % | da |

Šta se vidi:
- **Pomak tona** se slaže s nacrtima akorada: Haris i Parni Valjak +2, Queen +1. Samo pomak iz profila tonova je za Tomu dao +5, pa se pomak sad bira po kvalitetu cijelog poravnanja.
- **Neuspjele pjesme:**
  - Toma ima samo 25 % dobrih taktova (pomak +1; nacrt akorada je imao 0). Treba poslušati da li GP odgovara snimku.
  - Ipak poželim ima 41 %. GP pokriva 179 od 268 s, a dio koji pokriva se slabo poklapa.
- **Johnny je uspio** (89 %), iako je bila sumnja da je GP druga verzija. Poravnanje tonova kaže da GP odgovara snimku, pa je razlika u akordima vjerovatno do modela. Treba provjeriti na uho (admin sloj GP).
- **Đurđevdan i Hanka** (potvrđeni na uho) imaju 96 % dobrih taktova.


## Raspored na vratu prema GP trakama (2026-12-09)
`python -m tools.mjeri_note --vrat`. GP note s vremenima iz GP-a (bez zvuka) idu kroz stari pohlepni raspored i novi Viterbi, oba sa istom sklonošću položaju i sa štimom trake. Bas je u GP-u tab za bas gitaru, pa se za njega mjere samo skokovi ruke i hvatovi preko raspona.

Tri pokušaja podešavanja (gitarske trake, sve note zajedno):

| Postavka | Ista žica i prag | Isti položaj ±1 |
|---|---|---|
| Stari pohlepni, sklonost 7. pragu (dosadašnji program) | 40 % | 42 % |
| Viterbi, `lead_pref` 7, `hold_pref_weight` 0,1 | 61,5 % | 58,0 % |
| Viterbi, `lead_pref` 3 | 81,3 % | 79,4 % |
| **Viterbi, `lead_pref` 1, `hold_pref_weight` 0,2 (usvojeno)** | **85,8 %** | **84,3 %** |

Manja kazna za praznu žicu (`open_penalty` 0,2 ili 0) i manji trošak pomaka nisu pomogli. Gitaristi u ovim GP fajlovima uglavnom sviraju nisko na vratu, a sklonost 7. pragu je to kvarila.

Po trakama, s istom sklonošću (1), stari pohlepni → Viterbi:

| Pjesma | Traka | Uloga | Nota | Ista žica i prag (staro → novo) | Isti položaj ±1 | Skok prosjek | Skok max | Preko raspona |
|---|---|---|---|---|---|---|---|---|
| Atomsko Sklonište - Johnny | Gitara | gitara | 1106 | 53 % → 53 % | 6 % → 6 % | 0.0 → 0.0 | 2 → 3 | 1 → 0 |
| Atomsko Sklonište - Johnny | Bass | bas | 488 | – | – | 0.0 → 0.0 | 0 → 0 | 0 → 0 |
| Bijelo Dugme - Ipak poželim neko pismo | Gitara | gitara | 590 | 61 % → 49 % | 72 % → 67 % | 0.2 → 0.2 | 8 → 8 | 17 → 0 |
| Bijelo Dugme - Ipak poželim neko pismo | Bas | bas | 233 | – | – | 0.0 → 0.0 | 1 → 4 | 0 → 0 |
| Bijelo Dugme - Đurđevdan | Bas | bas | 146 | – | – | 0.1 → 0.1 | 2 → 2 | 0 → 0 |
| Gibonni - Libar | Acoustic Rhythm | gitara | 2465 | 53 % → 85 % | 42 % → 84 % | 0.0 → 0.2 | 2 → 3 | 150 → 0 |
| Gibonni - Libar | Acoustic Guitar | gitara | 1073 | 71 % → 99 % | 33 % → 98 % | 0.2 → 0.1 | 8 → 6 | 0 → 0 |
| Gibonni - Libar | Solo Guitar | lead | 183 | 34 % → 39 % | 28 % → 32 % | 1.0 → 0.8 | 12 → 12 | 0 → 0 |
| Gibonni - Libar | Guitar Fills | lead | 163 | 96 % → 96 % | 100 % → 100 % | 0.0 → 0.0 | 1 → 1 | 0 → 0 |
| Gibonni - Libar | Bass | bas | 550 | – | – | 0.1 → 0.1 | 2 → 4 | 0 → 0 |
| Hanka Paldum - Voljela sam voljela | Staza 4 | gitara | 975 | 46 % → 100 % | 18 % → 100 % | 0.3 → 0.1 | 4 → 2 | 169 → 0 |
| Hanka Paldum - Voljela sam voljela | Staza 6 | bas | 248 | – | – | 0.1 → 0.1 | 2 → 2 | 0 → 0 |
| Haris Džinović - Dajte vina hoću lom |  | gitara | 415 | 85 % → 88 % | 83 % → 86 % | 0.6 → 0.5 | 6 → 7 | 4 → 0 |
| Haris Džinović - Dajte vina hoću lom |  | gitara | 708 | 78 % → 81 % | 87 % → 88 % | 0.3 → 0.4 | 6 → 7 | 10 → 0 |
| Haris Džinović - Dajte vina hoću lom |  | gitara | 2893 | 90 % → 100 % | 99 % → 100 % | 0.0 → 0.1 | 2 → 2 | 4 → 0 |
| Parni Valjak - Sve još miriše na nju | Track 1 | gitara | 555 | 56 % → 67 % | 50 % → 58 % | 1.1 → 0.3 | 8 → 4 | 27 → 0 |
| Parni Valjak - Sve još miriše na nju | Track 2 | gitara | 520 | 95 % → 96 % | 93 % → 93 % | 0.0 → 0.0 | 1 → 0 | 0 → 0 |
| Parni Valjak - Sve još miriše na nju | Track 6 | gitara | 46 | 100 % → 100 % | 100 % → 100 % | 0.0 → 0.0 | 0 → 0 | 0 → 0 |
| Pink Floyd - Wish You Were Here | Acoustic Guitar | gitara | 2018 | 99 % → 99 % | 100 % → 100 % | 0.0 → 0.0 | 1 → 1 | 0 → 0 |
| Pink Floyd - Wish You Were Here | Acoustic 12 String | gitara | 738 | 100 % → 100 % | 100 % → 100 % | 0.0 → 0.0 | 1 → 1 | 0 → 0 |
| Pink Floyd - Wish You Were Here | Lead Guitar 1 | lead | 169 | 52 % → 49 % | 65 % → 63 % | 0.5 → 0.4 | 4 → 7 | 1 → 0 |
| Pink Floyd - Wish You Were Here | Bass | bas | 340 | – | – | 0.0 → 0.0 | 1 → 1 | 0 → 0 |
| Queen - You Don't Fool Me | Rhy. Guitar | gitara | 1068 | 93 % → 93 % | 100 % → 100 % | 0.0 → 0.0 | 0 → 0 | 0 → 0 |
| Queen - You Don't Fool Me | Clean Lead | lead | 70 | 53 % → 74 % | 79 % → 97 % | 0.5 → 0.5 | 6 → 8 | 0 → 0 |
| Queen - You Don't Fool Me | Dist. Lead | lead | 351 | 41 % → 44 % | 38 % → 43 % | 0.6 → 0.4 | 11 → 11 | 1 → 0 |
| Queen - You Don't Fool Me | Bass | bas | 829 | – | – | 0.0 → 0.0 | 1 → 1 | 0 → 0 |
| Smak - Profesor | Gitara | gitara | 1080 | 44 % → 47 % | 43 % → 46 % | 0.2 → 0.1 | 10 → 10 | 0 → 0 |
| Smak - Profesor | Bas | bas | 659 | – | – | 0.0 → 0.0 | 1 → 2 | 0 → 0 |
| Toma Zdravković - Ispod palme | Gitara | gitara | 1294 | 97 % → 99 % | 100 % → 100 % | 0.0 → 0.0 | 1 → 1 | 0 → 0 |
| Valentino - Oka tvoja dva | Akusticna gitara | gitara | 460 | 43 % → 56 % | 57 % → 55 % | 0.0 → 0.0 | 1 → 1 | 0 → 0 |
| Valentino - Oka tvoja dva | Akusticna gitara | gitara | 1606 | 100 % → 100 % | 100 % → 100 % | 0.0 → 0.0 | 0 → 0 | 0 → 0 |

Gitare ukupno, ista_pozicija: 76 % → 86 %

Gitare ukupno, isti_polozaj: 71 % → 84 %

Šta se vidi:
- **Hvat preko raspona prstiju:** novi raspored ga nikad ne traži. Stari ga je tražio do 169 puta po traci (Hanka, Libar).
- **Ritam i akustične trake** su skoro kao u GP-u: Hanka 100 %, Haris 100 %, Libar akustična 99 %, Pink Floyd 99–100 %.
- **Solo dionice su slabije:**
  - Libar „Solo Guitar“ 39 %;
  - Queen „Dist. Lead“ 44 %;
  - Pink Floyd „Lead Guitar 1“ 49 %;
  - Smak 47 %.
  Solisti sviraju više na vratu i biraju žicu po zvuku, a sklonost niskim pozicijama to ne zna. Pomoći bi mogla različita sklonost za solo dijelove ili učenje iz GP-a (kasniji korak).

## Uloge GP gitarskih traka: ritam ili lead (Elvis potvrdio 2026-12-10)

Za mjeru podjele gitara (`python -m tools.mjeri_note --uloge`) svaka gitarska GP traka dobija ulogu u `gp-trake.json`. Prijedlog se zasniva na nazivu trake i na tome koliko nota je u hvatovima (3 ili više istovremeno). `gitara` znači da traka miješa oba (ne ulazi u mjeru uloga). Elvis je oznake potvrdio 2026-12-10.

| Pjesma | Traka | Nota | U hvatovima | Srednja visina (MIDI) | Najviši prag | Prijedlog |
|---|---|---|---|---|---|---|
| Atomsko Sklonište - Johnny | 0 Gitara | 1106 | 1 % | 50 | 7 | ritam (rif, jedina gitara) |
| Bijelo Dugme - Ipak poželim neko pismo | 0 Gitara | 590 | 18 % | 57 | 19 | gitara (miješano) |
| Gibonni - Libar | 0 Acoustic Rhythm | 2465 | 99 % | 58 | 8 | ritam |
| Gibonni - Libar | 1 Acoustic Guitar | 1073 | 0 % | 77 | 20 | lead (visoke pojedinačne note) |
| Gibonni - Libar | 2 Solo Guitar | 183 | 0 % | 72 | 22 | lead |
| Gibonni - Libar | 3 Guitar Fills | 163 | 0 % | 55 | 5 | lead |
| Hanka Paldum - Voljela sam voljela | 3 Staza 4 | 975 | 100 % | 65 | 8 | ritam |
| Haris Džinović - Dajte vina hoću lom | 0 (bez naziva) | 415 | 5 % | 69 | 13 | lead |
| Haris Džinović - Dajte vina hoću lom | 1 (bez naziva) | 708 | 28 % | 60 | 13 | gitara (miješano) |
| Haris Džinović - Dajte vina hoću lom | 2 (bez naziva) | 2893 | 100 % | 57 | 6 | ritam |
| Parni Valjak - Sve još miriše na nju | 0 Track 1 | 555 | 0 % | 65 | 15 | lead |
| Parni Valjak - Sve još miriše na nju | 1 Track 2 | 520 | 0 % | 55 | 8 | ritam (rif) |
| Parni Valjak - Sve još miriše na nju | 2 Track 6 | 46 | 0 % | 56 | 4 | ritam |
| Pink Floyd - Wish You Were Here | 0 Acoustic Guitar | 2018 | 81 % | 55 | 5 | ritam |
| Pink Floyd - Wish You Were Here | 1 Acoustic 12 String | 738 | 76 % | 55 | 3 | ritam |
| Pink Floyd - Wish You Were Here | 2 Lead Guitar 1 | 169 | 4 % | 71 | 17 | lead |
| Queen - You Don't Fool Me | 0 Rhy. Guitar | 1068 | 0 % | 43 | 5 | ritam |
| Queen - You Don't Fool Me | 5 Clean Lead, 6 Dist. Lead | 70, 351 | 0 %, 3 % | 64, 69 | 17, 22 | lead |
| Smak - Profesor | 0 Gitara | 1080 | 29 % | 56 | 20 | gitara (miješano) |
| Toma Zdravković - Ispod palme | 0 Gitara | 1294 | 58 % | 57 | 4 | ritam |
| Valentino - Oka tvoja dva | 0 Akusticna gitara | 460 | 0 % | 60 | 7 | lead (pojedinačne note) |
| Valentino - Oka tvoja dva | 1 Akusticna gitara | 1606 | 91 % | 57 | 3 | ritam |

## Podjela gitara na Lead i Ritam prema GP ulogama (2026-12-10)

`python -m tools.mjeri_note --uloge`. Mjeri se na GP notama iz dobro poravnatih taktova. GP nota ulazi u mjeru kad ima našu notu istog tona čiji je početak unutar ±50 ms, a tačna je kad naša nota ima istu ulogu. U zagradi je broj uparenih nota. Mjere se samo pjesme koje imaju i lead i ritam GP traku (oznake je Elvis potvrdio 2026-12-10).

| Pjesma | Lead tačno | Ritam tačno |
|---|---|---|
| Gibonni - Libar | 57 % (196) | 68 % (487) |
| Haris Džinović - Dajte vina hoću lom | 62 % (8) | 86 % (374) |
| Parni Valjak - Sve još miriše na nju | 39 % (36) | 67 % (45) |
| Pink Floyd - Wish You Were Here | 38 % (8) | 79 % (566) |
| Queen - You Don't Fool Me | 53 % (30) | 50 % (6) |
| Valentino - Oka tvoja dva | 11 % (9) | 94 % (50) |
| **ukupno** | **52 % (287)** | **77 % (1528)** |

Ukupna tačnost (73 %) zavarava: kad bi sve note bile ritam, bila bi 84 %, jer je ritam nota mnogo više. Zato se probe porede po prosjeku lead i ritam tačnosti, gdje slijepa podjela daje 50 %.

| Proba (`split` u configu) | Lead | Ritam | Prosjek |
|---|---|---|---|
| zadano (`switch_cost` 3, `w_height` 1, `w_poly` 2) | 52 % | 77 % | 64,7 % |
| `switch_cost` 1,5 | 52 % | 78 % | 65,2 % |
| `w_height` 2, `w_poly` 1 | 55 % | 73 % | 64,0 % |
| `switch_cost` 1,5, `w_height` 2 | 56 % | 73 % | 64,3 % |

Razlike su unutar šuma, a lead uzorci su mali (osim Libra), pa ostaju zadane vrijednosti. Podjela je jasno bolja od slijepe (64,7 % prema 50 %), ali je daleko od pouzdane. Glavna ocjena je Elvisovo slušanje u playeru. Bolja podjela vjerovatno traži učenje (vlastiti model, `README.md`) ili MVSep (sljedeća faza).

### Stereo (2026-12-10)

`tools/gitare_stereo.py` na batch2 pjesmama. Snimak je širok kad je korelacija L/D < 0,6, panorama ima dva vrha i svaka strana nosi bar 15 % energije gitare.

| Pjesma | Korelacija L/D | Udio lijevo / desno | Široko |
|---|---|---|---|
| Atomsko Sklonište - Johnny | 0,22 | 79 / 21 % | da |
| Hanka Paldum - Voljela sam voljela | 0,30 | 54 / 46 % | da |
| Parni Valjak - Sve još miriše na nju | 0,19 | 87 / 13 % | da (od praga 0,1) |
| Smak - Profesor | 0,58 | 12 / 88 % | da (od praga 0,1) |
| Haris Džinović - Dajte vina hoću lom | 0,61 | 93 / 7 % | ne |
| Gibonni - Libar | 0,76 | 85 / 15 % | ne |
| Đurđevdan, Pink Floyd, Queen, Valentino | ≥ 0,95 | – | ne (mono) |

Johnny i Hanka u GP-u imaju samo jednu gitarsku traku, pa se uloge stereo izvora ne mogu mjeriti prema GP-u. Ocjena je samo slušanjem. Parni Valjak je granični slučaj: ako Elvis na snimku čuje dvije gitare lijevo i desno, prag `stereo.min_side_share` se može spustiti na 0,1.

## Note prema GP-u i granice prigušivanja (2026-12-10)

`python -m tools.mjeri_note --note`. Mjeri se F1 nota: početak ±50 ms i ton ±50 centi, bez kraja, samo u dobro poravnatim taktovima, na batch2 pjesmama bez Sinana. „Gitara“ su sve naše note gitare (Lead + Ritam) prema svim GP gitarskim trakama. Za poređenje je dat i pyin (dosadašnji način za Vokal) na gitarskoj traci.

| Pjesma | Gitara F1 | bez oktave | F1 sigurnih | F1 nesigurnih | pyin na gitari F1 |
|---|---|---|---|---|---|
| Atomsko Sklonište - Johnny | 8 % | 18 % | 8 % | 2 % | 0 % |
| Gibonni - Libar | 18 % | 13 % | 17 % | 3 % | 1 % |
| Hanka Paldum - Voljela sam voljela | 13 % | 17 % | 12 % | 4 % | 0 % |
| Haris Džinović - Dajte vina hoću lom | 20 % | 14 % | 19 % | 3 % | 0 % |
| Parni Valjak - Sve još miriše na nju | 8 % | 8 % | 8 % | 1 % | 1 % |
| Pink Floyd - Wish You Were Here | 18 % | 13 % | 17 % | 2 % | 2 % |
| Queen - You Don't Fool Me | 6 % | 9 % | 6 % | 0 % | 1 % |
| Smak - Profesor | 13 % | 16 % | 12 % | 3 % | 3 % |
| Valentino - Oka tvoja dva | 5 % | 6 % | 5 % | 0 % | 0 % |

Nalazi:
- **basic-pitch je jedini koji uopšte hvata gitaru:** pyin na gitarskoj traci daje skoro nijednu notu (F1 0–3 %).
- **Brojke su niske i treba ih čitati oprezno.** GP tab nije transkripcija baš ovog snimka (aranžman, udvostručene gitare, ukrasi), a basic-pitch čuje i alikvote i druge instrumente koji su procurili u gitarsku traku. Mjera zato služi za poređenje verzija, ne kao apsolutna ocjena.
- **Sigurnost nota radi:** note ispod granice imaju F1 0–4 %, a sigurne 5–19 %. Prigušivanje zato skriva uglavnom pogrešne note.
- **Lead → GP lead** je slab (0–7 %): podjela griješi oko polovine lead nota (vidi „Podjela gitara“), a GP lead trake su kratke.
- **Vokal** se mjeri samo tamo gdje GP ima vokalnu traku (Đurđevdan, Queen), pa je uzorak premali za zaključak.

Granica prigušivanja (preciznost nota koje ostaju sigurne / udio prigušenih):

| Granica | Vokal | Gitara |
|---|---|---|
| 0,3 | 15 % / 4 % | 15 % / 0 % |
| 0,4 | 16 % / 24 % | 15 % / 1 % |
| 0,5 (zadano) | 12 % / 52 % | 15 % / 11 % |
| 0,6 | 13 % / 68 % | 16 % / 32 % |
| 0,7 | 16 % / 87 % | 17 % / 54 % |

Odluka:
- **Gitara (Lead i Ritam):** ostaje 0,5. Prigušuje 11 % nota, a te note su skoro sve pogrešne.
- **Vokal:** s 0,5 na 0,4 (Elvis prihvatio 2026-12-10). Na 0,5 se priguši polovina nota, a preciznost se ne popravlja.

### Stereo s pragom 0,1 (Elvis 2026-12-10)

Na pragu `stereo.min_side_share` 0,1 široki su Johnny, Hanka, Parni Valjak i Smak. Prema GP ulogama može se mjeriti samo Parni Valjak, jer jedini ima i lead i ritam GP traku:

| Izvor | Lead tačno | Ritam tačno | Prosjek |
|---|---|---|---|
| note | 39 % (36) | 67 % (45) | 53 % |
| stereo | 53 % (49) | 41 % (70) | 47 % |

Lijeva i desna traka Parnog Valjka ne prate GP podjelu na lead i ritam. Moguće je da obje strane sviraju pomiješano, ili da GP trake nisu raspoređene po stranama kao na snimku. Ocjena ide po sluhu: solo svake strane u mikseru i poređenje izvora Stereo i Note u playeru.
