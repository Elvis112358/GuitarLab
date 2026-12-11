# Razdvajanje traka modelom (istraživanje, 2026-12-05)

Grana `testiranje-modela`. Pitanja su dva:
1. Da li bolje izdvojeni bas, gitare (električna, akustična) i ostali instrumenti u srednjem opsegu pomažu prepoznavanju akorada?
2. Može li se napraviti backing track: sve osim gitare, da Elvis svira preko toga?

## Kako je sad
- `engine/separate.py` prvo pokušava `demucs-onnx`, koji **nije instaliran**. Sve trake u `work/` (Bajaga, Smak, Sinan) su zato iz DSP rezerve (`separate_dsp.py`: HPSS, sredina/strane, frekvencijski opsezi), a ne iz neuronskog modela.
- `engine/stems.py` gitaru i klavir (kad postoje) pripaja traci `other`. Akordi se računaju iz `other` + bas (`bass_mix`), a korijen iz basa.
- Ovaj računar: i5-10400H, 32 GB RAM, Intel UHD (bez NVIDIA kartice). Svaki model radi na procesoru.
- Svi brojevi modela v1–v3 izmjereni su na DSP trakama. Pravi model bi mogao sam po sebi pomjeriti rezultate, nagore ili nadolje.

## Šta postoji (javno, lokalno pokretljivo)

| Model | Trake | Gitara SDR* | Bas SDR* | Težine i licenca |
|---|---|---|---|---|
| HT-Demucs `htdemucs_6s` | vokal, bubnjevi, bas, gitara, klavir, ostalo | 5,2 (MVSep, gitara „so-so“), klavir slab | 11,4 | Meta, MIT; oko 55 MB |
| HT-Demucs `htdemucs_ft` | vokal, bubnjevi, bas, ostalo | – | 12,1 | MIT |
| MelBand-RoFormer guitar (becruily) | gitara, ostalo | oko 8 (autorov podatak) | – | HF `becruily/mel-band-roformer-guitar`, licenca neprovjerena |
| BS-RoFormer SW (6 traka) | kao `htdemucs_6s` | 9,05 | 14,6 | HF, oko 700 MB; licenca nejasna (negdje CC-BY-NC-SA) |
| MVSep „Mega 53 stems“, open-source verzija (ZFTurbo) | između ostalog **akustična** i **električna** gitara | akust. 5,0, el. 8,2 | – | ZFTurbo GitHub; veličina i licenca neprovjerene |

\* SDR s MVSep stranica (njihov skup pjesama), nije naše mjerenje. Viši je bolji. 5 dB se jasno čuje kao „gitara uz ostatke drugih instrumenata“, a 8–9 dB kao prilično čista gitara.

Ono što nisam našao:
- **Ritam i solo gitara odvojeno:** ne postoji nijedan javni model.
- **Akustična i električna kao posebni modeli:** samo kroz 53-stem model, koji je slabiji od pojedinačnih modela.

Svi modeli se pokreću preko `audio-separator` (MIT; Demucs i RoFormer `.ckpt`, traži PyTorch) ili preko ZFTurbo `Music-Source-Separation-Training`.

## Šta to znači za akorde (hipoteze, nemjereno)
1. **Pravi bas** (11–15 dB umjesto DSP opsega) bi trebao popraviti korijen: Bajagin D→A i Smakov D/G. Bas daje korijen, a gitara i klavir tercu.
2. **Odvojena gitara**: chroma samo iz gitare (+ klavir), bez vokala i orgulja koji ne pripadaju akordu. Na Smaku su gitare kvintni akordi pa terce ni tu nema; tamo pomaže klavir/orgulje ili tonalitet (v3).
3. **Akustična i električna odvojeno**: akustična gitara obično svira pune akorde s tercom, a distorzirana električna kvintne akorde ili rif. Kad postoji akustična, njena chroma bi bila najbolji svjedok dur/mol. To je najzanimljivija ideja, ali model je slab (5 dB) i postoji samo u 53-stem verziji.

## Backing track bez gitare
Kod modela sa zasebnom gitarom to je samo zbir ostalih traka (ili `mix − gitara`). Kvalitet direktno zavisi od gitara SDR-a: s Demucs 6s ostaju čujni tragovi gitare, a s RoFormerom (8–9 dB) je skoro čisto. U aplikaciji bi to bio dugme „Utišaj gitaru“ u mikseru. Licence se moraju provjeriti prije nego takav model uđe u aplikaciju za druge: Demucs je MIT, za ostale je nejasno.

## Rezultati probe (2026-12-05, Bajaga potvrđena, Smak privremena referenca)
Model v3, dur/mol. Udarci su isti za sve (iz DSP mixa), pa razlike dolaze samo od traka.

| Trake / izmjena | Bajaga | Smak | Prosjek |
|---|---|---|---|
| DSP (sadašnje), v3 | 77,8 | 76,7 | 77,3 |
| DSP, bas glasa i za kvintu (w5 0,8, w3 0,3, `bass_weight` 0,4) | 79,2 | 79,0 | **79,1** |
| Demucs 6s, v3 | 58,9 | 82,8 | 70,9 |
| Demucs 6s, bas i za kvintu, chroma C2–C6 | 70,7 | 84,2 | 77,4 |
| RoFormer SW, v3 | 61,7 | 81,9 | 71,8 |
| RoFormer SW, bas i za kvintu (`bass_weight` 0,4) | 73,4 | 83,6 | 78,5 |
| RoFormer SW, bas i za kvintu, chroma C2–C6 | 72,4 | 84,6 | 78,5 |

Vrijeme na ovom računaru: Demucs 4–6 min po pjesmi, RoFormer SW 26–33 min.

Nalazi:
- **Bas kao korijen vara kod obrtaja.** Na Bajagi pravi bas svira A ispod kratkih D akorada (D/A, Elvis potvrdio). DSP „bas“ je bio niski opseg svega, pa je D tamo bio jači i greška se nije vidjela. Kad bas glasa i za akord čiji je kvinta, popravlja se na svim trakama (+2 do +12).
- **Udio energije traka se čita iz signala.** Gitara nosi 1,9% (Demucs) do 5,3% (RoFormer) Bajage, a 37,5% Smaka. Pratnja Bajage je ukupno 9–12%, a vokal 52–56%.
- **Model za razdvajanje pomaže pjesmi u kojoj gitara nosi akord** (Smak +5 do +8), **a odmaže pjesmi s tihom pratnjom** (Bajaga −6 do −8 u odnosu na DSP). Kod Bajage melodija iz vokala vraća dio (Demucs 58,9 → 68,1, RoFormer 61,7 → 71,4).
- **RoFormer je za akorde tek malo bolji od Demucsa** (+1), a šest puta sporiji. Za čistoću gitare i backing tracka presuđuje uho.
- Bez basa i bez vokala (samo gitara) akordi su loši na obje pjesme (43–62). Bas nosi korijen i treba ga zadržati, ali kao glas za ton akorda, ne kao zakon.

**Đurđevdan (batch2, GP nacrt koji je Elvis potvrdio na uho) i Sinan mijenjaju sliku:**
- Model na Đurđevdanu čuje A/D gdje je Am/Dm (slaganje 42%). Uzrok je bas u akordnoj chromi: peti alikvot basa je velika terca (kod niskog A to je C#), pa svaki akord s korijenom u basu dobija lažnu dur tercu. Sama pratnja na 0:20–0:46 ima C 0,33 prema C# 0,25 (mol).
- Kad se u akordnu chromu uzimaju samo osnovni tonovi basa (bas chroma E1–E3), Đurđevdan ide sa 42 na 60, a s „basom za kvintu“ na 64.
- **Obje ispravke ruše Sinanov E dur na 0%.** I dokaz za Sinanovu veliku tercu (kontrast 0,142) je dobrim dijelom dolazio iz DSP „basa“: bez njega je 0,072. Ali Elvis je na uho potvrdio da je to E dur. DSP „bas“ kod Sinana nije samo bas, nego niski opseg svega, pa vjerovatno nosi i G# iz harmonike ili gitare.
- Na Đurđevdanu D ima kontrast terce 0,15 i bez basa, a GP kaže Dm. To nije melodija: Elvis čuje a-mol s tonovima A H C D E, a vokal to potvrđuje (na Dm: F 0,39 prema F# 0,27; na Am: C 0,47 prema C# 0,32). Pratnja je tiha (8% energije, RMS 0,006–0,015 prema vokalu 0,085) i njena chroma je skoro ravna (D# ≈ F# ≈ E), pa je „F#“ šum.
- Zato kad je pratnja tiha, akord treba čitati i iz vokala. Pratnja+vokal s basom iz dvije oktave: Đurđevdan 42 → 57, Bajaga (Demucs) 59 → 71. Sinanov E dur i tu pada, a to čeka Demucs trake za Sinana.

**Štim (2026-12-05, Hanka):** model procjenjuje štim iz akordne trake (`chroma_cqt` bez zadanog `tuning`). Kod Hanke je ta procjena −0,29 bina, a snimak je oko 0,2 polutona viši (vokal +0,20, mix +0,14). E zato padne prema E♭, pa C postane Cm. Elvis je na uho potvrdio da je C dur, kao u GP-u. Procjena štima iz cijelog mixa (model v3, inače nepromijenjen):

| Pjesma | sada | štim iz mixa | štim iz vokala | štim 0 |
|---|---|---|---|---|
| Bajaga (DSP) | 77,8 | 77,8 | 78,1 | 78,8 |
| Smak (DSP) | 76,7 | 76,9 | 76,4 | 76,9 |
| Sinan E (DSP) | 99,6 | 99,6 | 0,0 | 0,0 |
| Đurđevdan (Demucs, GP) | 42,0 | 40,7 | 39,4 | 42,5 |
| Hanka do 1:40 (Demucs, GP) | 53,7 | **92,7** | 92,3 | 93,1 |
| Libar (Demucs, GP*) | 71,0 | 71,0 | 72,2 | 71,0 |
| Ipak poželim (Demucs, GP*) | 54,5 | 54,7 | 53,1 | 52,6 |
| **Prosjek** | 67,9 | **73,4** | 58,8 | 59,3 |

Štim iz mixa popravlja Hanku, a ostale pjesme ostaju u okviru ±1,3. **Usvojeno kao model v4** (Elvis, 2026-12-05; `tuning_from_mix`), engine daje istu tabelu.

**Skala Hanke:** Elvis čuje D E F G A B♭ C. Stabilni tonovi vokala (držani ≥ 0,25 s) to potvrđuju: D 27%, B♭ 26%, G 16%, E 12%, A 11%, C 6%, F 2%, a D# 0%. D# iz prvog brojanja dolazi samo iz kratkih prelaza i ukrasa, pa se skala mora brojati samo po stabilnim tonovima.

**Filteri šuma (Demucs trake, v3, bez ispravke štima):** oduzimanje poda šuma ne mijenja ništa (69,3 → 69,2). Glas pratnje i vokala po okviru (glasnoća · jasnoća²) daje 69,3 → 73,9: Bajaga +11, Đurđevdan +16, Libar +2, Smak −2, Hanka −3. Treba ponoviti zajedno sa štimom iz mixa i na Sinanovim Demucs trakama.

Sljedeće (redom, na više pjesama, batch2):
1. ~~Bas glasa za ton akorda: kandidat za v4~~: ruši Sinanov E dur, ne usvaja se ovako. Prvo Demucs trake za Sinana, pa ponoviti mjerenje terce bez alikvota basa.
2. Miješanje traka po udjelu energije: kad je pratnja tiha, dodati vokal.
3. Model za razdvajanje u pipeline (Demucs, MIT) tek kad 1. i 2. budu bolji od DSP-a na većini pjesama.

## Akordi na trakama programa (2026-12-06, model v4)
Trake programa (`stems_model/`, `tools/razdvoji.py`): Demucs 6s za cijelu pjesmu, a gitara iz becruily MelBand-RoFormera kad nosi ≥ 10 % energije. Poređenje sa trakama na kojima je model dosad mjeren (`stems/`: DSP za Bajagu, Smaka i Sinana, Demucs 6s za batch2). Dur/mol / korijen, %. Batch2 reference su GP nacrti (osim dijelova koje je Elvis potvrdio na uho), Sinan samo na mjestima koja je Elvis potvrdio (E dur).

| Pjesma | gitara (udio) | dosadašnje trake | `stems_model` | razlika |
|---|---|---|---|---|
| Bajaga | Demucs (2,0 %) | 77,8 / 77,8 (DSP) | 57,3 / 57,3 | −20,5 |
| Smak, Ljudi nije fer | becruily (37,6 %) | 76,9 / 76,9 (DSP); Demucs 82,1 | 81,5 / 81,5 | +4,6 (prema Demucsu −0,6) |
| Sinan, E dur | becruily (45,2 %) | 99,6 / 99,6 (DSP) | 95,0 / 95,0 | −4,6 |
| Johnny | becruily (22,8 %) | 14,6 / 51,1 | 19,8 / 51,1 | +5,2 |
| Ipak poželim | becruily (20,3 %) | 54,7 / 64,8 | 50,7 / 60,6 | −4,0 |
| Libar | becruily (18,1 %) | 71,0 / 72,4 | 70,4 / 71,9 | −0,6 |
| Dajte vina | becruily (12,1 %) | 67,3 / 77,2 | 69,1 / 78,4 | +1,8 |
| Sve još miriše | becruily (22,7 %) | 61,7 / 71,4 | 57,8 / 68,4 | −3,9 |
| Wish You Were Here | becruily (42,9 %) | 48,6 / 61,8 | 49,8 / 61,3 | +1,2 |
| You Don't Fool Me | becruily (24,0 %) | 42,4 / 74,2 | 47,0 / 73,5 | +4,6 |
| Profesor | becruily (23,8 %) | 52,1 / 76,1 | 48,4 / 70,9 | −3,7 |
| Đurđevdan, Hanka, Ispod palme, Oka tvoja dva | Demucs (0,4–8,3 %) | isto | isto | 0 |
| **Prosjek (15 pjesama)** | | **64,1** | **62,8** | −1,3 |

Nalazi:
- **becruily gitara ne mijenja akorde u prosjeku**: na 9 batch2 pjesama na kojima je uzeta prosjek razlike prema Demucs gitari je 0,0 (od −4,0 do +5,2). Za akorde nije ni bolja ni gora; njena vrijednost je čistija gitara i backing track za slušanje.
- **Pad prosjeka dolazi od pjesama koje su dosad imale DSP trake**: Bajaga −20,5 (tiha pratnja, isti nalaz kao proba s Demucsom 57,3–58,9) i Sinan −4,6. Na Sinanu, mjernoj pjesmi, trake modela su gore od DSP-a.
- Zato se trake programa **ne uvode u prepoznavanje akorada**: model v4 ostaje na dosadašnjim trakama, a `stems_model/` služi playeru (Karaoke, Backing, Solo). Uvođenje ide tek s izmjenom koja na njima popravlja Bajagu i Sinana (vokal kad je pratnja tiha, glas po okviru: vidi gore), kao nova verzija modela.

## Prijedlog za UI (Elvis, 2026-12-05)
U mikseru playera izbor: **Sve · Samo gitara · Bez gitare · Bez vokala (karaoke)**.
- Gitara ima smisla samo kad je glavna. Aplikacija to zna iz udjela energije gitarske trake (Bajaga 1,9%, Smak 37,6%). Ispod praga (npr. 10%, odrediti na više pjesama) dugmad za gitaru su siva, uz natpis „gitara je u ovoj pjesmi tiha“.
- Karaoke: vokal se izdvaja najpouzdanije od svih traka (SDR oko 10–11 i kod Demucsa), pa „Bez vokala“ radi i tamo gdje gitara ne radi. Tekst uz karaoke je onaj koji korisnik sam unese (zalijepi ili uveze `.lrc`) i gleda lokalno.
- Trake se prave i čuvaju samo lokalno, kao i audio.
- U aplikaciju smije model čija licenca to dozvoljava: Demucs (MIT) da, za RoFormer modele provjeriti.

## Plan probe (čeka Elvisovu dozvolu za preuzimanje)
1. Zasebno okruženje `.venv-sep` (da glavni `.venv` ostane lagan): `audio-separator[cpu]` + PyTorch CPU.
2. Modeli redom, od najmanjeg: `htdemucs_6s` → becruily guitar → BS-RoFormer SW. 53-stem tek ako prva tri obećavaju.
3. Bajaga i Smak (+ Sinan samo za slušanje): akordi v3 na svakom skupu traka, tabela prema DSP-u. Zatim jedna po jedna izmjena: (a) samo novi bas, (b) chroma samo iz gitare+klavira, (c) sve.
4. Backing track `bez_gitare.wav` u `work/<pjesma>/` (audio se ne commita) da Elvis posluša.

## Faza 11 C: glavni i prateći vokal, SW klavir, akustična i električna gitara (2026-12-10/11)
Spec `docs/superpowers/specs/2026-12-10-faza11c-vise-traka-design.md`. Probe na CPU-u (i5-10400H, bez grafičke), audio-separator u `.venv-sep`, `segment_size` 256, `overlap` 2, `batch_size` 1. Sinan nije korišten.

| Model | Trake | Veličina | Licenca | Brzina (× dužina pjesme) |
|---|---|---|---|---|
| anvuew karaoke (BS-RoFormer) | glavni vokal / ostalo | 204 MB | GPL-3.0 | ~7× (Đurđevdan 3:57 → 27 min, sam na procesoru) |
| BS-RoFormer SW | 6 traka, i klavir | 668 MB | nejasna | ~8× |
| MVSep Mega 53 (6 od 53 glave) | akustična, električna gitara, glavni, prateći vokal, klavir, klavijature | 1369 MB | kod MIT, težine nejasne | ~8× (Parni Valjak 32 min, Wish You Were Here 39 min) |

**Vokali.** Karaoke model radi samo na cijeloj pjesmi (na izdvojenom Demucs vokalu Bajage glavni vokal je imao 6 % energije vokala). Prateći = Demucs vokal − glavni.

| Pjesma | Glavni / vokal | Prateći / vokal | Vokal F1 nota (GP), cijeli → glavni |
|---|---|---|---|
| Bajaga | 48 % | 36 % | – |
| Đurđevdan | 30 % | 53 % | 6,3 → 9,9 |
| Queen | 38 % | 61 % | 0,0 → 0,0 |

Poravnanje teksta (Bajaga, 164 sidra): cijeli vokal medijan greške 0,53 s, glavni 0,54 s. Poravnanje zato ostaje na cijelom vokalu; sloj Vokal se računa iz glavnog (Elvis 2026-12-11). Na kopiji Bajage poslije koraka `vokali`: 284 note Vokala prema 66 na cijelom vokalu (isti kod), akordi isti.

**Klavir.** Demucs klavir je skoro nula osim na Bajagi; klavijature su u „Ostalo“ (Hanka 15,8 %, Ispod palme 28,1 %, Balašević 14,5 %). SW klavir ne mijenja akorde v4 (Bajaga 57,3, Smak 81,5). Oduzimanje ostavi malo smeća u „Ostalo“ (Bajaga 1,9 % → 5,2 % energije); Elvis je izabrao oduzimanje, da zbir traka ostane cijela pjesma.

**Akustična i električna gitara (Mega 53): nema koristi, ne ulazi.** GP oznake instrumenta su nepouzdane (u Parnom Valjku su sve gitare „akustične“), pa se mjerila podjela na uloge: Parni Valjak 46/54 % (Note 54 %, Stereo 46 %); Wish You Were Here: Mega tačno vidi da je sve akustično (električna 0,2 % energije), ali basic-pitch na praznoj traci nađe šum, pa mjera uloga ne kaže ništa. Mega glavni vokal izlazi 1,6× preglasan (normalizacija izlaza na 0,9). Za ponovnu probu: audio-separator validator dozvoljava najviše 16 traka, pa se `PARAMETER_RANGES["num_stems"]` proširi, a nepotrebne glave (`mask_estimators`) odrežu prije `separate`.
