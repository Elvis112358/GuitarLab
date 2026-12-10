# Trening modela: nalazi i plan

Sve što pregled potvrđenih pjesama otkrije o greškama modela, i šta iz toga treba isprobati pri treningu.

## Pravila
- **Izmjena koja je izmjerena na pjesmama s referencom i popravlja ih usvaja se kao nova verzija modela** (Elvis, 2026-12-05; zamijenilo raniju odluku da se čeka da sve pjesme budu potvrđene). Svaka verzija je pun skup parametara u `engine/verzije/vN.json`. Stare verzije ostaju, pa se uvijek može vratiti na njih i porediti (`python -m tools.uporedi_verzije v1 v2`).
- Kad sve pjesme iz `training/` budu potvrđene, agent za trening podešava parametre na svim pjesmama zajedno: uči na 9, mjeri na 10., a svaka iteracija se mjeri i na Sinanu („Još uvek seća me sve na tebe“), koji nikad ne ulazi u učenje.
- Svaka iteracija mijenja jednu stvar i dobija tabelu prije/poslije; Elvis odlučuje da li je prihvata.
- Eksperimenti na jednoj pjesmi se bilježe, ali se ne usvajaju: hipoteza vrijedi tek kad se potvrdi na više pjesama.

## Verzije modela (prepoznavanje akorada bez teksta, dur/mol)

| Verzija | Datum | Šta je novo | Bajaga | Smak* | Sinan E** |
|---|---|---|---|---|---|
| v1 | 2026-12-05 | prototip (`softmax_scale` 12, bez tonaliteta) | 69,4 | 46,5 | 99,6 |
| v2 | 2026-12-05 | `softmax_scale` 20; tonalitet iz ocjena akorada (`chord_key`), akordi van njega −0,1 (`key_penalty`) | 77,8 | 76,7 | 0,0 |
| v3 | 2026-12-05 | akord van tonaliteta kome se terca jasno čuje ne gubi ništa (`key_third_gate` 0,125, `heard_thirds`) | 77,8 | 76,7 | 99,6 |
| v4 | 2026-12-05 | štim akordne chrome iz cijelog mixa, ne iz same akordne trake (`tuning_from_mix`) | 77,8 | 76,9 | 99,6 |

\* Smak je potvrđen 2026-12-05 (Elvis, cijela pjesma u d-molu kao na snimku; PDF je ton više radi lakšeg sviranja). Potvrđena referenca daje iste brojeve kao ranija privremena.
\** Sinan nije potvrđen; mjereno samo na šest mjesta gdje je Elvis potvrdio E dur (v2 je tu čuo Em). Sinan se zasad i ne potvrđuje (Elvis, 2026-12-05): na njemu se gleda koliko dobro model sam odredi akorde.

**Zašto v3.** Sinan je narodna pjesma s akordima van tonaliteta (h-mol/D dur s E durom i B7, hidžaz boja). v2 je svaki akord van tonaliteta kažnjavao, pa je E dur postao Em. Problem nije bio u skali, nego u tome što pravilo nije gledalo da li se terca čuje. Mjera je (vlastita terca − tuđa terca) / korijen, medijan na udarcima gdje je taj korijen najjači kroz cijelu pjesmu:

| Pjesma | Akord | Mjera | Stvarno |
|---|---|---|---|
| Sinan | E | 0,15 | E dur |
| Smak | D | 0,10 | Dm (kvintni akord) |
| Smak | G | 0,05 | Gm (kvintni akord) |
| Bajaga | E | 0,05 | nema ga u referenci |

Prag 0,125 je sredina između Smakovog D i Sinanovog E. Margina je mala (±0,025), pa se prag mora provjeravati sa svakom novom pjesmom. Po udarcu ista mjera ne radi (previše šuma): Sinan bi se vratio, a Smak bi pao na 57.

**Zašto v4.** Model je štim procjenjivao iz akordne trake, a pratnja zna zavarati tu procjenu. Kod Hanke je procjena bila −0,29 bina, a snimak je oko 0,2 polutona viši, pa je E pao prema E♭ i C dur je postao Cm (Elvis je na uho potvrdio C dur, kao u GP-u). Štim iz cijelog mixa (v3 → v4, mjereno kroz engine): Hanka do 1:40 53,7 → 92,7, Smak 76,7 → 76,9, Ipak poželim 54,5 → 54,7, Đurđevdan 42,0 → 40,7, Bajaga, Sinan E i Libar isto; prosjek sedam pjesama 67,9 → 73,4. Bas chroma je ostala kako je bila. Detalji u `razdvajanje-traka.md`.

**Pokušaj v4.1 (2026-12-09, Elvis odbio; v4 ostaje).** Mjereno na kešu chrome iz `stems/` (isto kao v4): Bajaga i Smak potvrđeni, Sinan na šest mjesta s E durom, batch2 prema GP nacrtima (Đurđevdan i Hanka do 1:40 potvrđeni na uho).
- Postojeći parametri, svaki sam (`self_transition`, `softmax_scale`, `root_boost`, `bass_weight`, `seventh_penalty`, `key_penalty`, `key_third_gate`, `silence_ratio`, po 3–5 vrijednosti): nijedan ne popravlja obje potvrđene pjesme; v4 je tu blizu optimuma. Najbliže je bio `root_boost` 0,25 (Smak +1,4, Bajaga −0,6).
- Bajagine greške su zamjene s akordom na kvinti (D → A 7,4 %, A → Em 3,9 %, Bm → F#m 3,3 %): obrtaj, bas svira kvintu.
- Prijedlog „bas glasa i za akord čija je kvinta“ (težina w5 u odnosu na glas za korijen):

| w5 | Bajaga | Smak | Sinan E | batch2 ø | Đurđevdan | Hanka |
|---|---|---|---|---|---|---|
| 0 (v4) | 77,8 | 76,9 | 99,6 | 59,4 | 40,4 | 98,0 |
| 0,3 | 78,3 | 77,6 | 99,6 | 59,4 | 40,4 | 96,7 |
| 0,5 | 78,8 | 79,1 | 99,6 | 59,7 | 39,1 | 96,7 |
| 0,65 | 80,2 | 79,1 | 99,6 | 59,6 | 39,1 | 96,7 |
| 0,75 | 79,6 | 75,5 | 99,6 | 60,5 | 50,2 | 96,7 |
| 0,8 | 79,6 | 74,8 | 0,0 | 60,2 | 49,7 | 96,7 |

  Plato 0,45–0,7, a od 0,8 Sinanov E dur pada na 0. Na 0,5 bas za tercu (+0,15 / +0,3) i `root_boost` 0,35 su neodlučni (jedna pjesma gore, druga dolje, ili ±0,6). Elvis ga nije usvojio; prijedlog ostaje kao hipoteza kad bude više potvrđenih pjesama.

- Stara verzija se pokreće s `--config engine/verzije/v1.json` (`python -m engine analyze-stems …`), a poređenje s `python -m tools.uporedi_verzije v1 v2 [--nepregledane] [--greske]`.
- Otvoreno: u Sinanovom uvodu (0:07–0:23) v1 čuje B7, a v2 i v3 Bm s kratkim A. Mjera terce za B je −0,10, pa ga v3 ne pušta. Elvisov pregled će reći šta je tačno.

## Struktura
- `pjesme/<pjesma>.md`: nalazi jedne potvrđene pjesme (greške modela, eksperimenti s tabelom, pouke). Naziv kao folder u `training/`.
- Ovaj fajl: zbirni pregled pjesama i otvorene hipoteze koje treba provjeriti na svim pjesmama.

## Pjesme
- Batch2 (12 pjesama, GP nacrti, model v4): `batch2.md`.

Dvije mjere: **poravnanje** (tekst je poznat, model traži samo vremena) i **prepoznavanje** (model sam, bez teksta i GP-a, dur/mol po trajanju). Cilj je dobro prepoznavanje, jer korisnik obično nema akorde.

| Pjesma | Potvrđena | Poravnanje: akordi tačni na prijedlogu (≤0,1 s) | Prepoznavanje: dur/mol | Glavne greške |
|---|---|---|---|---|
| [Bajaga i Instruktori: Godine prolaze](pjesme/Bajaga%20i%20Instruktori%20-%20Godine%20prolaze.md) | 2026-12-05 | 179 od 198 (90,4%) | 69,4% | poravnanje: D → A prerano (bas prije gitare), dio bez pratnje počne dobu ranije, sinkope na pola dobe; prepoznavanje: kratak D između dva A se preskoči (12%) |
| [Smak: Ljudi nije fer](pjesme/Smak%20-%20Ljudi%20nije%20fer.md) | u pregledu | – | 46,5% (prema nepotvrđenom prijedlogu) | Dm i Gm čuje kao dur (21%): kvintni akordi bez terce; tonalitet iz `engine/key.py` pogrešan (C umjesto F) |

## Otvorene hipoteze

| Hipoteza | Izvor | Kako provjeriti |
|---|---|---|
| Promjena akorda se dešava na „i“ (pola dobe), a poravnanje radi po dobama | Bajaga: 10 od 19 ispravki | poravnanje na pola dobe (prvi eksperiment imao grešku u dijelu bez pratnje), mjereno na svim pjesmama |
| Bas najavi sljedeći akord prije gitare (D → A) | Bajaga: 12 mjesta | broj takvih ispravki po pjesmama; ako je opšta pojava, ocjena koja manje vjeruje basu na samoj granici akorda |
| Dio bez pratnje počinje dobu prerano i odsiječe akord koji traje | Bajaga: 9 akorada | provjeriti na drugim pjesmama s prazninom; popravku `_retime` mjeriti tek kad D → A ne kvari tipične dužine |
| Prepoznavanje: `softmax_scale` 20 umjesto 12 | Bajaga +5,8, Smak −0,5 (korijen +4) | usvojeno u v2 |
| Prepoznavanje: mol/dur iz tonaliteta (tonalitet iz ocjena akorada, −0,1 za akorde van njega) | Smak +24 | usvojeno u v2; u v3 ne važi za akorde kojima se terca jasno čuje (Sinanov E dur vraćen); prag 0,125 provjeravati sa svakom pjesmom |
| Prepoznavanje: kratak akord između dva ista (Bajaga: A D A, D 1–1,6 s) se preskoči | Bajaga: D → A 12% u v1, 7% u v2 | manji `self_transition` pomaže (0,7: +3), ali zajedno s v2 slabije; mjeriti na više pjesama |
| Prepoznavanje: tonalitet računati iz akorada, ne Krumhanslom na chromi | Smak: Krumhansl kaže C, a pjesma je u F | provjeriti na svim pjesmama; utiče i na prikaz tonaliteta u playeru |

## Alati koji fale
- Referenca za Sinana (`akordi.txt` → potvrđen `ground_truth`), da svaka iteracija ima mjeru na pjesmi koja nikad ne ulazi u učenje.
- Mjera vremena poravnanja u `eval.py` (prijedlog modela prema potvrđenim vremenima), da svaka iteracija automatski dobije tabelu kao u `pjesme/`.

## Melodija i bas (za kasnije, Elvis 2026-12-06)
Elvis želi da melodija i bas jednog dana budu vjerodostojni kao u Guitar Pro (note s trajanjem u taktovima, žica i prag kao u pravom tabu). Do sada su se model i mjerenje bavili samo akordima. Faza 7 (vrat, tab, fokus) prvi put prikazuje melodiju i bas korisniku, pa je ovo stanje i plan.

**Stanje (analiza v4, 2026-12-06):**

| Pjesma | Melodija: note / udio vremena | Bas: note / udio vremena | Bas pomjeren za oktavu na gitaru |
|---|---|---|---|
| Bajaga | 109 / 9 % | 295 / 30 % | 234 od 295 |
| Smak | 122 / 14 % | 251 / 40 % | 142 od 251 |

- **Melodija** je `librosa.pyin` na vokalnoj traci, monofona, sa mnogo rupa. To je melodija pjevača, ne gitarska dionica; solo gitare i rifovi se uopšte ne prepoznaju.
- **Bas** je `pyin` na bas traci, monofon. `p` je stvarni ton (podignut najmanje do E1), `gp` je ton premješten na gitaru (najčešće oktavu više), a `str`/`fret` su za gitaru, ne za bas gitaru s 4 žice.
- **Žica i prag** (`engine/fretboard.py`) se biraju pravilom najmanjeg pomjeranja ruke oko zadanog praga (melodija oko 7., bas oko 2.), ne iz stvarnog sviranja.
- **Nema mjerenja:** `eval.py` mjeri samo akorde. Nema reference za note, jer `ground_truth` iz teksta nema nota, a poravnanje GP fajlova još nije napravljeno.

**Šta treba za vjerodostojne note (redom, svaki korak je posebna iteracija i Elvis odlučuje):**
1. **Referenca:** poravnati GP fajlove sa snimkom (DTW, već u planu) tako da `ground_truth` dobije note gitare i basa sa žicom, pragom i taktom (`source: gp`).
2. **Mjera:** u `eval.py` dodati note (mir_eval.transcription: početak, visina, kraj; F1) i položaj (pogođena žica i prag), posebno za melodiju, gitaru i bas.
3. **Modeli:** basic-pitch (polifono) na gitarskoj traci za gitarsku dionicu, posebno za bas. Usporediti s `pyin` na istim pjesmama.
4. **Ritam:** prva doba u taktu iz modela (madmom downbeat) umjesto procjene iz promjena akorada; trajanja nota zaokružena na dobe (osmine, šesnaestine), što je osnova Guitar Pro prikaza.
5. **Položaj na vratu:** učiti izbor žice i praga iz GP fajlova umjesto pravila najmanjeg pomjeranja.
6. **Sigurnost po noti** (kao „?“ za akorde), da prikaz može označiti nesigurne note.
7. **Prikaz kao u Guitar Pro:** notni zapis s tabom iz istih podataka (alphaTab je već u planiranim paketima), uz prijedlog izvoza u .gp5/MusicXML.

**Kako faza 7 ostavlja prostor za to:** player prima note kao opšti format `{s, e, p, gp, str, fret}` direktno iz `analysis.json`, pa bolji model ne traži izmjenu playera. Vrat i tab crtaju sve note koje zvuče u trenutku (spremno za polifoniju), a slojevi su na jednom mjestu (`app/src/lib/player/layers.ts`), pa se sloj „Gitara“ ili pravi prikaz bas gitare dodaje jednom stavkom. Žica i prag se računaju u engineu, ne u prikazu.

## Vlastiti model za lead i ritam gitaru (za kasnije, Elvis 2026-12-10)
Javnog modela koji zvuk gitare dijeli na lead i ritam nema. MVSep ga ima, ali samo kao web servis: istrenirali su ga sami (arhitektura MelBand/BS-RoFormer je javna, kod ZFTurbo `Music-Source-Separation-Training`), a težine nisu objavili. Za sada faza B dijeli gitare lokalno (podjela nota, stereo) i preko MVSep-a samo u admin programu. Vlastiti model je veći projekt, za fazu C ili kasnije:
- **Podaci su prepreka, ne metoda.** Treba mnogo pjesama s lead i ritam gitarom kao zasebnim audio trakama. Javne zbirke gitaru dijele uglavnom na akustičnu, čistu i distorziranu, ne na lead i ritam.
- **Sintetički parovi iz Elvisovih GP fajlova:** lead i ritam trake odsvirati kroz zvuk gitare i simulaciju pojačala, pa fino doučiti postojeći gitarski model (becruily) na dvije trake. Rizik: razlika sintetičkog i pravog zvuka. GP fajlovi ostaju interni.
- **MVSep kao učitelj:** njihove razdvojene trake kao cilj za naš model; prije toga provjeriti njihove uslove korištenja.
- **Računar:** treniranje traži jaku grafičku karticu (dani ili sedmice); naše okruženje za razdvajanje radi na procesoru, pa bi trebao iznajmljen GPU.
