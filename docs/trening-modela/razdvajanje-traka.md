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
