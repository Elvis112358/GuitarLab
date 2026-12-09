# Faza 11 (A): tekst bez akorada → vrijeme riječi i akordi iznad njih (dizajn)

Datum: 2026-12-09. Plan iznad ovoga: `C:\Users\Elvis\.claude\plans\sad-kad-imas-kontekst-breezy-wren-of-75623af3-b436-4fe1-a3c9-88da160ee708.md`. Redoslijed je A, pa B (slojevi Vokal i Lead gitara), pa C (više traka); Elvis je to odlučio 2026-12-09.

## Namjera
Danas Elvis za svaku pjesmu sam piše akorde iznad teksta u `akordi.txt`, s ponavljanjima. Program onda samo traži vremena tih akorada, a pogrešna ručno pomjera. Tekst pjesme nema vrijeme ni po stihu ni po riječi (`engine/align.py` stavlja u vrijeme samo akorde).

Cilj: Elvis zalijepi **samo tekst**. Program sam nađe kad se pjeva koja riječ, uzme akorde koje je prepoznao (model v4) i stavi svaki akord iznad riječi koja se pjeva kad se akord promijeni. Elvis u postojećem editoru samo ispravlja pogrešne akorde.

## Ciljevi
1. Ulaz je tekst bez akorada: prazan red odvaja dio, a `[Refren]` je neobavezan.
2. Za svaku riječ se dobije početak i kraj na vokalnoj traci, uz oznaku nesigurnih.
3. Kad tekst nema akorde, akordi dolaze iz `recognize_chords` (v4) i stoje iznad prave riječi. Dijelovi bez pjevanja postaju instrumentalni redovi `| Bm | F# |`.
4. Izlaz je obični `akordi.txt` i kandidat za pregled. Editor (Precizno, Tekst, „?“, Potvrdi) radi bez izmjena.
5. Vremena riječi se čuvaju (`work/<pjesma>/rijeci.json`), pa bojenje riječ po riječ u playeru i Fokusu kasnije ne traži novu analizu.

## Šta nije u ovoj fazi
- Bojenje riječ po riječ u playeru i Fokusu (samo se čuvaju podaci), i uvoz `.lrc`.
- Korisnička verzija. Whisper model ima 1,5–3 GB, pa se odluka o instalaciji i preuzimanju donosi poslije, kad se vidi koliko je dobar. Ova faza radi u admin programu (`training/`).
- Poravnanje akorada uz pomoć vremena riječi, kad tekst već ima akorde. Postojeći tok ostaje isti, a riječi se samo dodaju.
- Izmjena modela za akorde: v4 ostaje.

## Odluke koje ovo mijenja (Elvis, 2026-12-09)
Pravilo „oznake akorada dolaze samo iz teksta“ dobija nastavak: **„… ili iz modela, kad ih Elvis potvrdi u editoru“**.
- Ako `akordi.txt` ima akorde (iz PDF-a ili GP-a), oni ostaju referenca, kao do sada.
- Ako je samo tekst, akorde predlaže model, kandidat dobija `"source": "model"`, a `reviewed: true` dolazi tek kad Elvis potvrdi sve akorde.

## Šta bi bio neuspjeh i kad tehnički radi
- Riječi se „lijepe“ za pogrešan stih. Ponovljeni refren se lako zamijeni sa susjednim.
- Akord stoji iznad riječi prije ili poslije prave, pa sviranje uz tekst kasni ili žuri.
- Instrumental (solo, uvod) završi kao stih bez riječi ili se izgubi.
- Akordi se pretjerano usitne, pa iznad svake riječi stoji akord jer model treperi između dva akorda.
- Tekst pjesme dospije u `ground_truth` (nikad ne smije) ili se `akordi.txt` prepiše bez kopije.

## Kako radi

### 1. Poravnanje riječi s vokalom (`tools/poravnaj_tekst.py`, poseban proces)
- **Alat:** stable-ts (MIT; `model.align(audio, tekst, language="hr")`) s Whisper težinama (MIT). Radi riječ po riječ i koristi gotov tekst, pa ništa ne transkribuje.
- **Rezerva:** WhisperX s CLASSLA wav2vec2 modelom za hrvatski (`classla/wav2vec2-xls-r-parlaspeech-hr`), ali samo ako proba (korak 0) pokaže da stable-ts nije dovoljan. Licencu CLASSLA modela treba provjeriti.
- **Vokal:** `work/<pjesma>/stems_model/vocals.wav` (Demucs, čist), a ako ne postoji, `stems/vocals.wav` (DSP).
- **Okruženje:** poseban venv `.venv-tekst` (torch CPU, stable-ts). `.venv-sep` se ne dira, jer ide u korisničku instalaciju. Proces se pokreće kao `tools/razdvoji.py`: s `--progress` porukama, kao posao u pozadini.
- **Izlaz:** `work/<pjesma>/rijeci.json` sa `{"tekst_sha": …, "model": …, "words": [{"line", "i", "s", "e", "p"}]}`. Riječi se pamte samo po broju stiha i riječi; tekst ne ide u ovaj fajl.
  - `p` je sigurnost riječi. Riječ s malim `p` ili neprirodnog trajanja (razvučen slog, preklapanje) dobija oznaku za provjeru.

### 1a. Šta je proba odlučila (2026-12-09, Elvis slušao na Smaku i Bajagi)
- **Whisper `medium`, bez VAD-a i bez pomaka vremena.** VAD je na Smaku srušio 11 stihova na isto mjesto. Bajaga kasni oko 0,4 s prema Elvisovim klikovima akorada, ali Elvis je presudio da model ostaje kakav jeste („Smak je savršeno pokupio kad se šta pjeva“).
- **Sumnjivi stihovi se poravnaju još jednom**, samo u prozoru između susjednih dobrih stihova. Stih je sumnjiv kad:
  - bar polovina riječi nema trajanje;
  - medijan sigurnosti mu je ispod 0,05;
  - pada gdje je vokal tih (ispod percentila 90 − 25 dB);
  - ima rupu između riječi dužu od 3 s.
  Zapis o tome ide u `rijeci.json` (`ponovo`).
- Riječ bez trajanja i bez sigurnosti (ispod 0,05 s i ispod 0,05) **nije nađena**. Stih kome je nađeno manje od pola riječi je **nesiguran**: ide u tekst bez akorada, ispred sljedećeg sigurnog stiha, a kandidat ga nabraja u upozorenju. Na Smaku su to „Ljudi nije fer / Čovek živi kao ker“ u trećem bloku (oko 2:00).

### 2. Akordi iznad riječi (`tools/tekst_akordi.py`, glavni `.venv`)
Ulaz su riječi s vremenima, stihovi po dijelovima i prepoznati akordi `recognize_chords` (v4) po udarcima, sa istih traka kao danas (`work/<pjesma>/stems`).
1. **Čišćenje:** akord kraći od 0,9 udarca ide dužem susjedu, uzastopni isti se spajaju, a `N` se izbacuje.
2. **Stih** traje od početka prve do kraja zadnje riječi. Riječ duža od 3 s se skraćuje, jer je Whisper zna razvući preko instrumentala.
3. **Promjena akorda u trenutku t unutar stiha:** akord ide iznad riječi koja se pjeva u t. Ako je t u pauzi između riječi, ide iznad sljedeće riječi. Kad dvije promjene padnu na istu riječ, druga se pomjera desno.
4. **Promjena između stihova:**
   - Ako je pauza kraća od **dva takta** (8 udaraca), akord ide na sljedeći stih. Jedan takt je bio premalo, jer udah između stihova zna trajati i 2 s.
   - Duža pauza postaje instrumentalni red taktova `| A | D G |`, po 4 udarca u taktu. Dio se zove Intro na početku, Outro na kraju i Instrumental u sredini.
   - Početak ili kraj kraći od takta pripada prvom odnosno zadnjem stihu.
   - Promjena unutar jednog udarca prije prvog stiha poslije instrumentala pripada tom stihu.
5. **Stih na početku dijela** (prvi i prvi poslije instrumentala) uvijek pokazuje akord koji zvuči, i kad se on ne mijenja.
6. **Kolone:** akord stoji tačno iznad prvog slova svoje riječi. Kad se dva akorda preklope, drugi se pomjera desno do razmaka.
7. **Nazivi dijelova:** dijelovi iz teksta (`[Refren]`) se zadržavaju. Bez njih, dio počinje poslije svakog instrumentala i zove se „Dio N“.
8. Rezultat je tekst u formatu `engine/chart.py` i prije upisa prolazi kroz `parse_chart`. Test to provjerava.

### 3. Tok u programu (urađeno na grani `faza11-tekst`)
- U biblioteci pjesma bez `akordi.txt` ima dugme **„Zalijepi tekst“**. Editor tada pokazuje polje za tekst umjesto „Pripremi pregled“.
  - Ruta je `POST /api/songs/<id>/review/tekst`.
  - Ne prima tekst s redovima akorada. Ne prepisuje `akordi.txt` s akordima ni pjesmu koja već ima `ground_truth`.
  - Tekst bez akorada se smije zamijeniti, a stari ide u `.arhiva`.
- „Pripremi pregled“ za `akordi.txt` bez ijednog reda akorada pokreće posao s koracima:
  1. `trake`, samo kad nema nijedne vokalne trake: DSP trake, `desktop.priprema --trake`;
  2. `rijeci`: `tools.poravnaj_tekst` u `.venv-tekst`. Preskače se kad `rijeci.json` već odgovara tekstu i modelu;
  3. `priprema`: `build_candidate_any`.
- `build_candidate_any` uradi sljedeće:
  - zalijepljeni tekst sačuva u `training/<pjesma>/tekst.txt`;
  - stari `akordi.txt` premjesti u `.arhiva`;
  - upiše tekst s akordima modela;
  - pozove postojeći `build_candidate`, uz `source: "model"` i upozorenje „Akorde je predložio model…“ (plus spisak nesigurnih stihova).
- Sljedeća priprema iste pjesme ide starim putem, jer `akordi.txt` sad ima akorde.
- `engine/chart.py` ostaje strog. Tekst bez akorada čita `tools/tekst_pjesme.py` (`read_lyrics`), koji koristi samo standardnu biblioteku, pa radi i u `.venv-tekst`.
- Editor se nije mijenjao. Upozorenje modela stoji na vrhu kao ostala upozorenja kandidata.
- **Nije urađeno:** vremena riječi za pjesme čiji `akordi.txt` već ima akorde. Bojenje riječ po riječ i poravnanje akorada uz pomoć riječi ostaju za kasnije.

## Mjerenje (prije nego što išta uđe u program)
**Korak 0, proba alata**, na Bajagi i Smaku (potvrđeni):
- **Referenca bez ručnog rada:** u `akordi.txt` svaki akord stoji iznad riječi na kojoj se mijenja, a `ground_truth` ima potvrđeno vrijeme svakog akorda. Za svaku takvu riječ početak riječi ≈ potvrđeno vrijeme akorda, što daje 100–200 riječi po pjesmi.
- **Mjere:** medijan greške početka riječi, te udio riječi unutar 0,25 s i unutar 0,5 s (jedan udarac je oko 0,47 s).
- **Varijante:** stable-ts s Whisper `medium` i `large-v3`, na Demucs i DSP vokalu, uz vrijeme rada na ovom računaru. Ako nijedna ne prođe pola udarca na većini riječi, rezerva je WhisperX s CLASSLA modelom.
- Sinan se smije koristiti samo za mjerenje, ali bez reference vremena riječi ovdje nije potreban.

**Cijeli tok:** iz Bajaginog i Smakovog `akordi.txt` uklone se redovi akorada, pa se pusti novi tok.
- **Isti akord iznad iste riječi:** udio akorada iz originala kojima je generisani tekst stavio isti akord iznad iste riječi.
- **Prepoznavanje:** `evaluate_chords` generisanog kandidata prema `ground_truth` (dur/mol, korijen). Očekuje se oko v4 (Bajaga 77,8, Smak 76,9), jer akordi dolaze iz istog modela.
- **Instrumentali:** pronađeni dijelovi bez pjevanja prema dijelovima `instrumental` u `ground_truth`.

Tabela ide u `docs/trening-modela/tekst-poravnanje.md`.

## Testovi
- `read_lyrics`: dijelovi s nazivom i bez njega, prazni redovi, riječi po stihu.
- `tekst_akordi` na sintetičkim riječima i akordima:
  - promjena u riječi, u pauzi i između stihova;
  - kratak i dug razmak (instrumental);
  - dvije promjene na istoj riječi;
  - treperenje kraće od udarca;
  - izlaz se kroz `parse_chart` vraća u isti niz.
- `poravnaj_tekst`: format `rijeci.json`, a `tekst_sha` ponovo pokreće poravnanje kad se tekst promijeni. Pravi model se ne pokreće u testovima; koristi se lažni poravnjivač.
- Tok: pjesma bez `akordi.txt` → kandidat sa `source: "model"`, `tekst.txt` i `.arhiva`. `ground_truth` nema teksta.

## Zavisnosti i preuzimanja (traži Elvisovu dozvolu prije instalacije)
- `.venv-tekst` s paketima `torch` (CPU), `stable-ts` i `openai-whisper` (pip, oko 1 GB).
- Whisper težine: `medium` (1,5 GB) i/ili `large-v3` (3 GB), skinu se pri prvoj probi.
- Za rezervu: `whisperx` i CLASSLA model (oko 1,2 GB), samo ako zatreba.
