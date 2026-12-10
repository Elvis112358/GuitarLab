# Faza 11 C: više traka (glavni i prateći vokal, klavir, akustična i električna gitara)

Datum: 2026-12-10, dopunjeno 2026-12-11. Grana `faza11c-trake`. Plan faze 12 iz CLAUDE.md, dio C. Ide poslije faze 11 B (slojevi Vokal, Lead i Ritam gitara).

## Zašto
Gitarista vježba uz trake: utiša gitaru (backing track) ili vokal (karaoke), sluša jednu traku solo. Danas program ima jedan vokal, a klavir i klavijature su skoro uvijek u „Ostalo“ (Demucs ih ne nalazi). Elvis (2026-12-09) želi:
1. glavni i prateći vokal kao odvojene trake,
2. bolji klavir i klavijature (BS-RoFormer SW),
3. akustičnu i električnu gitaru, ali **prvo kao probu s mjerenjem**: ulazi samo ako mjera pokaže korist.

Lead i ritam gitara nisu dio ove faze (urađeno u 11 B; MVSep odgođen).

## Ciljevi
- Mikser u admin programu ima **Glavni vokal** i **Prateći vokal** umjesto jednog vokala, kad pjesma ima te trake.
- **Karaoke utiša oba vokala.** Pjevač može sam utišati samo glavni (solo/mute u mikseru), a prateći ostaje kao pratnja.
- Mikser ima **Klavir** iz SW modela kad je admin to zatražio za pjesmu.
- Sve mjereno prije i poslije na istim pjesmama, bez Sinana; nalazi u `docs/trening-modela/razdvajanje-traka.md`.

## Ne ciljevi
- Model akorada v4 se ne mijenja. Akordi, takt i tonalitet se i dalje računaju iz istih traka (cijeli vokal, gitara, bas, ostalo).
- Korisnička verzija (`--korisnik`) se ne mijenja u ovoj fazi (pitanje 2 je da li karaoke model ide korisnicima kasnije).
- Akustična i električna gitara kao nove trake (vidi „Proba: akustična i električna gitara“: mjera nije pokazala korist).
- Lead i ritam gitara po modelu (MVSep je odgođen).

## Anti-ciljevi
- Zbir traka u mikseru koji nije cijela pjesma (preset „Sve“ mora zvučati kao original; ništa dvaput, ništa ne fali).
- Duže razdvajanje svake pjesme za stvar koja toj pjesmi ne treba (npr. 35 min za klavir u pjesmi bez klavira).
- Audio na serveru. Sve ostaje na računaru.
- Model bez licence u korisničkoj instalaciji.

## Šta su probe pokazale (CPU i5-10400H, bez grafičke)

### Modeli (licenca, veličina, brzina)

| Model | Trake | Veličina | Licenca | Brzina (× dužina pjesme) |
|---|---|---|---|---|
| **anvuew karaoke** (BS-RoFormer) | glavni vokal / sve ostalo | 204 MB | **GPL-3.0** | ~7× (Đurđevdan 3:57 → 27 min, sam na procesoru) |
| frazer/becruily karaoke | isto | 204 MB | nema | nije mjeren do kraja (MVSep: malo slabiji od anvuew) |
| **BS-RoFormer SW** | bas, bubnjevi, ostalo, vokal, gitara, klavir | 668 MB | nejasna (izvorna HF stranica obrisana; kopije navode MIT ili CC-BY-NC-SA) | ~8× (Parni Valjak 4:05 → 34 min) |
| MVSep Mega 53 (6 od 53 glave) | akustična, električna gitara, glavni, prateći vokal, klavir, klavijature | 1369 MB | kod MIT, težine nejasne | ~8× (Parni Valjak → 32 min) |

Karaoke modeli rade samo na **cijeloj pjesmi**: na izdvojenom Demucs vokalu (Bajaga) glavni vokal je imao 6 % energije vokala, ostalo je završilo kao „instrumental“. Zato karaoke korak ide na `audio.mp3`.

### Glavni i prateći vokal (anvuew na cijeloj pjesmi)
Prateći vokal = Demucs vokal − glavni vokal (ostatak), da zbir traka ostane cijela pjesma.

| Pjesma | Glavni / vokal | Prateći / vokal | Vokal: F1 nota prema GP-u, cijeli → glavni |
|---|---|---|---|
| Bajaga | 48 % | 36 % | (nema GP vokala) |
| Đurđevdan | 30 % | 53 % (hor) | 6,3 → **9,9** (bez oktave 8,2 → 11,4) |
| Queen | 38 % | 61 % | 0,0 → 0,0 (bez oktave 0,8 → 2,3) |

Poravnanje teksta (Bajaga, Whisper medium kao program, 164 sidra prema akordima iznad riječi):

| Vokal | Riječi s vremenom | Medijan greške | ≤ 0,5 s |
|---|---|---|---|
| cijeli (Demucs, danas) | 187/187 | 0,53 s | 45 % |
| glavni (anvuew) | 186/187 | 0,54 s | 47 % |

Zaključak: odvojeni vokali služe **mikseru i karaoke**. Note Vokala se malo popravljaju na Đurđevdanu (više pronađenih nota), na Queenu nema razlike; poravnanje teksta se ne mijenja.

### Klavir (SW)
Demucs klavir je skoro nula na svim pjesmama osim Bajage (3,9 % energije); klavijature su u „Ostalo“ (Hanka 15,8 %, Ispod palme 28,1 %, Balašević 14,5 %, Parni Valjak 10,7 %). SW nalazi klavir gdje ga Demucs ne vidi (Libar 4,3 % prema 0,1 %).

Akordi v4 (dur/mol, korijen u zagradi) na trakama programa ne mijenjaju se kad klavir dolazi iz SW-a (Bajaga 57,3 → 57,3, Smak 81,5 → 81,5). Kad bi **sve** trake dolazile iz SW-a, akordi bi bili malo bolji (Bajaga 61,7, Smak 81,6, Parni Valjak 57,8 → 58,9, Libar 70,4 → 71,7), ali po cijenu ~35 min više po pjesmi i nejasne licence (vidi pristup B).

Kad se samo klavir uzme iz SW-a, a „Ostalo“ = Demucs ostalo + Demucs klavir − SW klavir (da zbir ostane cijela pjesma), u „Ostalo“ ostane nešto smeća od oduzimanja (Bajaga: ostalo 1,9 % → 5,2 % energije). Elvis treba to poslušati (vidi „Slušanje“).

### Proba: akustična i električna gitara (Mega 53)
Jedini javni model koji ih dijeli je Mega 53. Na Parnom Valjku podjela zvuči uvjerljivo po dijelovima (uvod skoro sav akustična, srednji dio električna, pred kraj opet akustična), ali:
- **Mjera prema GP-u ne pokazuje korist.** GP oznake instrumenta su nepouzdane (u Parnom Valjku su sve gitare „akustične“ po GP programu), pa se mjeri samo podjela na uloge. Akustična/električna kao lead/ritam pogađa 46 % ili 54 % (zavisno koja se uzme za lead), isto kao sadašnji izvori Note (54 %) i Stereo (46 %).
- F1 nota po traci je 3,6–5,8 %, isto kao gitara danas (GP poravnanje Parnog Valjka je slabo).
- Glavni vokal iz Mege je 1,6× preglasan (izlaz normalizovan na vrh 0,9; oblik isti kao vokal, korelacija 0,98), pa za vokal anvuew ostaje bolji.
- Licenca težina nejasna, ~8× dužine pjesme, 1,4 GB.

Wish You Were Here (4:53 → 39 min): sve GP gitare su akustične, a Mega to pogađa po energiji (akustična 24,5 % pjesme, električna 0,2 %; kratki električni dijelovi samo u uvodu s radijem). Ali basic-pitch na skoro praznoj električnoj traci nađe 2620 „nota“ od šuma, pa mjera uloga (Mega 72 % prema Note 79 %) ne kaže ništa dobro o Megi. Ni ovdje nema koristi za slojeve na vratu.

**Odluka u specu (moj poziv):** akustična i električna gitara **ne ulaze** u ovu fazu. Nalaz, komande i brojevi se zapisuju u `docs/trening-modela/razdvajanje-traka.md` (bez novih alata u `tools/`; moj poziv), da se proba može ponoviti kad dođe bolji model ili GP s pouzdanim oznakama.

## Pristupi

| Pristup | Šta | Prednost | Mana |
|---|---|---|---|
| **A. Dodatni koraci uz sadašnje (preporuka)** | Demucs/becruily ostaju. Karaoke korak (anvuew) daje glavni vokal; SW korak samo za klavir, kad admin zatraži | Akordi i ostale trake isti kao danas; svaki korak se može uključiti zasebno; vrijeme raste samo kad treba | Dva modela više (204 MB + 668 MB); oduzimanje ostavlja malo smeća u „Ostalo“ |
| B. SW kao osnova umjesto Demucsa | SW daje svih šest traka, becruily i dalje gitaru | Malo bolji akordi u programu (+1 do +4 boda dur/mol) | +35 min za svaku pjesmu; licenca SW nejasna, pa korisnici ne bi imali isti tok; mijenja trake na kojima je v4 mjeren |
| C. Mega 53 jednim prolazom | Jedan model za vokale, klavir i gitare | Jedan korak | Slabiji po traci (vokal pogrešno pojačan), 1,4 GB, licenca nejasna, akustična/električna bez dokazane koristi |

**Preporuka: A.** Ne dira akorde ni korisničku verziju, a svaka nova traka je zasebna i može se isključiti. B ostaje zapisan kao kandidat za kasnije (kad se odluči o licenci SW-a i kad trening mjeri akorde na `stems_model`).

## Dizajn (pristup A)

### Trake u `work/<pjesma>/stems_model/`
| Fajl | Šta | Novo |
|---|---|---|
| `vocals.wav` | cijeli vokal (Demucs), kao danas | ne |
| `vocals_lead.wav` | glavni vokal (anvuew „Vocals“, skraćen na dužinu ostalih traka) | **da** |
| `vocals_back.wav` | prateći vokal = `vocals` − `vocals_lead` | **da** |
| `piano.wav` | Demucs klavir; **SW klavir** kad je SW korak urađen | izvor se mijenja |
| `other.wav` | kao danas; kad je SW korak urađen: Demucs ostalo + Demucs klavir − SW klavir | izvor se mijenja |
| `bez_vokala.wav`, `bez_gitare.wav` | kao danas (`bez_vokala` = sve osim cijelog vokala) | ne |

`info.json` dobija `"vokali": "anvuew"` (ili izostaje) i `"klavir": "sw"` (ili `"demucs"`), da program i mjere znaju šta pjesma ima.

### `tools/razdvoji.py`
- Novi koraci poslije sadašnjih, prije spremanja: **`karaoke`** (anvuew na `audio.mp3`) i **`klavir_sw`** (SW na `audio.mp3`, uzima se samo klavir).
- `karaoke` radi kad postoji model (`has_karaoke_model()`, isto kao `has_guitar_model()` za becruily). Zadano uključen u admin programu (pitanje 1).
- `klavir_sw` radi **samo na zahtjev**: opcija `--klavir` i dugme u admin programu („Izdvoji klavir (SW, ~35 min)“) na pjesmi u biblioteci. Ponovo koristi već izdvojene trake (ne pokreće Demucs ponovo), samo zamijeni `piano.wav` i `other.wav`.
- Izlazi modela se ne normalizuju (audio-separator normalizuje izlaz na vrh 0,9; za oduzimanje je to pogrešno): `normalization_threshold` se postavi tako da ne mijenja jačinu, ili se jačina vrati prema ulazu. *Moj poziv; graditelj provjerava na Bajagi da je `vocals_lead + vocals_back == vocals`.*
- `assemble` i `mixes` ostaju; `vocals_lead`/`vocals_back` ne ulaze u `mixes`.
- Briše se zastarjelo pri ponovnom razdvajanju: `vocals_lead.wav`, `vocals_back.wav` (kao `guitar_a/b`).
- **Pjesme koje su već razdvojene** (moj poziv, provjera speca): oba nova koraka mogu raditi i sami na postojećem `stems_model/` (`--samo karaoke`, `--samo klavir`), bez ponovnog Demucsa; izlaz modela ide u keš `sep/karaoke_anvuew/` i `sep/sw/` kao i ostali koraci. U admin programu to su dugmad na pjesmi („Dodaj glavni i prateći vokal“, „Izdvoji klavir“). Poslije koraka karaoke pokreće se nova analiza (zbog sloja Vokal, ako pitanje 3 bude „da“). Postojeće pjesme se ne obrađuju automatski.
- **Ponovno razdvajanje čuva izbor klavira** (moj poziv): ako `info.json` ima `"klavir": "sw"` i keš `sep/sw/` postoji, `save()` ponovo primijeni SW klavir iz keša; Demucs klavir ostaje u kešu Demucs koraka, pa se oduzimanje uvijek može ponoviti. Vraćanje na Demucs klavir nije u ovoj fazi.
- **Podešavanja modela** (moj poziv): ista kao u probama koje je Elvis slušao: `segment_size` 256, `overlap` 2 za anvuew, SW sa svojim `num_overlap` 2, `batch_size` 1.
- `app/src/lib/library/view.ts` `STEP`: `karaoke: "glavni vokal (karaoke)"`, `klavir_sw: "klavir (SW)"`.

### Engine
- `engine/stems.py` se ne mijenja: učitava `vocals` (cijeli) i `OPTIONAL` (`guitar`, `piano`); nove trake ne ulaze u `mix`, pa se akordi ne mijenjaju (prateći vokal je već u `vocals`).
- Sloj **Vokal** (pyin): koristi `vocals_lead.wav` kad postoji, inače `vocals.wav` (pitanje 3). `Stems` dobija opcionalno polje `lead_vocal`; `analyze_stems` pušta pyin na njega. Mjera: `python -m tools.mjeri_note --note` prije i poslije.
- **Poravnanje teksta** (`tools/poravnaj_tekst.py`) ostaje na cijelom vokalu: glavni vokal nije pomogao (0,53 → 0,54 s).

### Program (`desktop/player.py`) i mikser
- `MIX_STEMS` dobija `vocals_lead`, `vocals_back` (iza `vocals`).
- `player_data`: kad postoje i `vocals_lead` i `vocals_back`, `stems` šalje njih, a **ne** `vocals` (mikser ne učitava traku koja bi se dvaput čula).
- `app/src/lib/audio/mixer.ts`: `TRACKS` kao `MIX_STEMS`; `isVocal = t === "vocals" || t.startsWith("vocals_")`; `SILENT.karaoke = isVocal` (oba vokala).
- `Mixer.svelte` `BASE`: `vocals_lead: "Glavni vokal"`, `vocals_back: "Prateći vokal"`.
- Sačuvan mikser (`gl.mix.<id>`) s trakom `vocals` se učita bez nje (postojeći `load` već odbacuje nepoznate trake).
- Mikser iz 11 B (`guitar_a`/`guitar_b`, `fitMix`, `gains(m, tracks, all)`) ostaje kakav je.

### Modeli i licence
- Admin radi iz repoa i modeli su već u `.venv-sep/models`, pa se **manifest u ovoj fazi ne mijenja**.
- `tools/objavi_modele.py`: odbija karaoke, SW i Mega fajlove isto kao becruily (proširena provjera imena + test), dok Elvis ne odluči drugačije (pitanje 2). Ako kasnije anvuew ide korisnicima, tada dobija `"dozvola": "svi"` u manifestu.
- Korisnička verzija nema ove modele, pa `razdvoji.py` kod korisnika radi isto kao danas.

### Mjere (prije → poslije, iste pjesme, bez Sinana)
- **Slušanje u mikseru** (glavna ocjena, Elvis): Bajaga, Đurđevdan, Queen (vokali); Libar, Bajaga, Ispod palme (klavir).
- `python -m tools.uporedi_verzije` i `eval.py`: akordi se ne smiju promijeniti (trake za akorde su iste).
- `python -m tools.mjeri_note --note`: Vokal prije/poslije (Đurđevdan, Queen).
- Vrijeme razdvajanja po pjesmi, upisano u `docs/trening-modela/razdvajanje-traka.md`.

## Slušanje
Fajlovi za slušanje prije odluke (u `work/`, ne idu u git):
- Bajaga, Đurđevdan, Queen: `sep/kara_anvuew_o2_mix/audio_(Vocals)_….wav` (glavni) i `vocals_back_ostatak.wav` (prateći).
- Bajaga, Libar: SW klavir i „Ostalo“ poslije oduzimanja (`var/<pjesma>/sw_klavir/`).
- Parni Valjak: Mega akustična i električna (`sep/mega53/`).

## Pitanja za Elvisa
1. **Vrijeme:** karaoke dodaje ~7× dužine pjesme (4 min pjesma → +28 min) svakom razdvajanju. Da li ide automatski za svaku pjesmu, ili samo na dugme kao klavir?
2. **Korisnici:** anvuew je GPL-3.0 (smije se dijeliti uz navođenje i istu licencu za težine). Da li karaoke model kasnije ide i korisnicima (`dozvola: "svi"`), ili ostaje samo admin dok se ne riješi licenca koda?
3. **Sloj Vokal:** pyin na glavnom vokalu (Đurđevdan 6,3 → 9,9 F1, Queen bez promjene) ili ostaje cijeli vokal?
4. **Klavir:** da li je smeće u „Ostalo“ poslije oduzimanja prihvatljivo (poslušati Bajagu), ili SW klavir ide kao dodatna traka bez oduzimanja (tada „Sve“ ima klavir dvaput)?

## Šta je ostavljeno graditelju
- Tačan način isključivanja normalizacije u audio-separatoru.
- Raspored dugmeta „Izdvoji klavir“ u biblioteci/playeru (admin), u stilu postojećih dugmadi.
- Testovi: `vocals_lead + vocals_back == vocals`; `player_data` ne šalje `vocals` kad ima oba; Karaoke utiša `vocals_*`; `objavi_modele` odbija nove modele.
