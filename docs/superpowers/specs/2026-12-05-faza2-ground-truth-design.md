# Faza 2: provjereni akordi s vremenima (ground truth), dizajn

Datum: 2026-12-05. Spec iznad ovoga: `docs/plan-backend-desktop-trening.md` (dio 4, Redoslijed tačka 2).

## Namjera
Elvis daje 10 pjesama: mp3 i tekst s akordima koji je provjerio. Tekstovi su sa sajtova s pjesmaricama ili ih je sam pisao, i **ispisani su do kraja** (svaka strofa i refren s akordima, bez „x2“). Iz toga treba napraviti `ground_truth/<pjesma>.json`, gdje svaki akord ima početak i kraj u sekundama. Na tome `eval.py` mjeri engine, a agent za trening (faza 3) uči i mjeri na neviđenim pjesmama. Ground truth je mjerilo svega što slijedi, pa mora biti tačan i ne smije tiho preuzeti greške modela.

## Ciljevi
- Pročitati tekst s akordima (akordi iznad teksta, `[Dio]`, instrumental `| Bm | F# |`) u strukturu: dijelovi, redoslijed akorada, stihovi s položajem akorda.
- Automatski dati vrijeme svakom akordu: poravnati poznati redoslijed akorada sa zvukom, po udarcima, uz otkrivanje transpozicije (12 tonaliteta).
- Stranica za pregled: Elvis sluša pjesmu uz akorde, pomjera granice za dobu i potvrđuje. Na istoj stranici je kucanje uz pjesmu, kao rezerva kad poravnanje ne valja.
- Zapis u `ground_truth/<pjesma>.json`, koji `eval.py` već čita.

## Šta nije u ovoj fazi
- Poravnanje riječi s vokalom (WhisperX, stable-ts): kasnije, za bojenje riječi u aplikaciji.
- Editor akorada iz dizajna aplikacije i bilo kakav UI za krajnjeg korisnika.
- Guitar Pro izvor (faza 2b).
- Promjena oznaka akorada: poravnanje mijenja samo vremena, nikad koji akord stoji.

## Šta bi bio neuspjeh i kad tehnički radi
- Ground truth koji je u stvari izlaz modela bez Elvisovog pregleda. Tada bi mjerenje mjerilo model samim sobom.
- Udarci iz našeg trackera upisani kao provjereni udarci. Tada `eval.py` mjeri tracker njime samim.
- Tekstovi pjesama u javnom repou (autorska prava).

## Ograničenja
- Python 3.11, postojeći paket `engine` (faza 1). Bez novih teških zavisnosti (bez PyTorcha).
- Audio i tekstovi se ne commitaju: `training/` ide u `.gitignore` (mp3 i `akordi.txt`). `ground_truth/*.json` sadrži samo akorde, dijelove i vremena, **bez teksta pjesme**, i commita se.
- Sve radi lokalno na Elvisovom računaru (Windows). Nazivi pjesama imaju č, ć, š, ž, đ.
- Oznake akorada: rječnik `engine/evaluate.to_mirex` (H = B, B je engleski B), proširen čestim oznakama iz pjesmarica: `m7b5, 7sus4, sus, 6/9, maj9, m9, 11, 13`. Nepoznata oznaka je **uvijek greška** s brojem reda i kolonom; red se nikad tiho ne preskače, jer bi akordi iza njega otišli na pogrešno mjesto. *(Moja odluka.)*

## Pristupi koji su razmatrani
1. **Automatsko poravnanje redoslijeda + pregled (izabrano).** Redoslijed akorada je poznat iz teksta. Traži se samo gdje svaki počinje, po udarcima. Brzo je (oko 5 minuta pregleda po pjesmi), a transpozicija se otkriva sama. Mana: granice predlaže isti zvučni model koji kasnije mjerimo, pa je pregled obavezan.
2. **Kucanje uz pjesmu.** Vrijeme je potpuno nezavisno od modela, ali traži punu pažnju za 30–40 promjena po pjesmi. **Izabrano kao rezerva**, na istoj stranici za pregled.
3. **Poravnanje teksta s vokalom.** Ovo treba aplikaciji, ali vuče PyTorch i velike modele, za naš jezik nije provjereno, a instrumentali nemaju riječi. Odgođeno.

Elvis je izabrao 1, s 2 kao rezervom.

## Kako (odluke)

### Ulaz
`training/<pjesma>/audio.mp3` (ili .wav) i `training/<pjesma>/akordi.txt`, UTF-8 (prihvata i BOM). Naziv foldera je naziv pjesme i ključ svuda: `work/<pjesma>/`, `ground_truth/<pjesma>.json`.

### Format `akordi.txt` i parser (`engine/chart.py`)
- `[Naziv dijela]` u svom redu počinje dio (Strofa 1, Refren, Instrumental…). Tekst prije prvog naziva ide u dio „Uvod“.
- **Red akorda** je red u kojem je svaki token oznaka akorda (prema `to_mirex`, plus `N` i `N.C.`). Kolona svakog akorda se pamti.
- **Red teksta** je red ispod reda akorda. Akord se veže za riječ koja počinje na njegovoj koloni ili najbližu desno od nje. To se čuva za kasnije (aplikacija), a poravnanje to ne koristi.
- **Red taktova:** `| Bm | F# E |` je jedan takt po `|…|`. Više akorada u taktu dijeli takt na jednake dijelove.
- Prazni redovi i redovi koji nisu ništa od ovoga (naslov, „Kapo 2“, izvođač) se zanemaruju. Red u kojem je **većina** tokena oznaka akorda, ali neki token nije, je greška s brojem reda (vjerovatno nepoznat akord), ne tekst. *(Moja odluka.)*
- `Takt: 3/4` u svom redu postavlja mjeru za instrumentalne taktove od tog mjesta; zadano je 4/4. *(Moja odluka.)*
- `N.C.` znači „nema akorda“ i postaje `N`.
- Uzastopni isti akordi (Bm na kraju reda i Bm na početku sljedećeg) se spajaju u jedan.
- Izlaz: `Chart(sections: list[Section])`. `Section(name, items)`, a stavke su akordi redom, s izvorom (red, kolona) i za instrumental s brojem doba.

### Poravnanje (`engine/align.py`)
- Ulaz: chroma i bas chroma po udarcima (postojeći `compute_chroma` + sinhronizacija po udarcima iz `recognize_chords`), redoslijed akorada iz teksta.
- **Lijevo-desni HMM:** stanja su akordi iz teksta tim redom, plus stanje „van teksta“ na početku i kraju (tišina, uvod koji tekst ne bilježi, aplauz, fade), s ravnom emisijom. U ground truth ta područja idu kao `X` (mir_eval: ne mjeri se), ne kao `N`, da engine ne bude kažnjen što čuje akorde koje tekst ne bilježi. `N` u ground truth dolazi samo iz `N.C.` u tekstu. *(Moja odluka.)* Iz stanja se ostaje ili prelazi u sljedeće; preskakanje nije dozvoljeno. Emisija je isti skor šablona kao u `recognize_chords` (`chord_templates`, bas težina). Prošireni akordi (m7b5, 9, sus…) koriste šablon iz svojih tonova (iz mir_eval kvaliteta), ne samo dur/mol/7. Najkraće trajanje je jedna doba. Viterbi daje početnu dobu svakog akorda.
- **Transpozicija:** poravnanje se pokrene za svih 12 pomaka. Bira se najbolji log-skor, a razlika do drugog najboljeg se čuva kao sigurnost. Ako pomak nije 0, izvještaj kaže „akordi u tekstu su N polutonova niže/više od snimka“, a ground truth dobija transponirane oznake i `transpose: N`.
- **Sigurnost po akordu:** prosječna razlika skora između dodijeljenog akorda i najboljeg drugog akorda na tim dobama. Akordi ispod praga se označe za pregled.
- **Instrumental s brojem doba:** ako tekst daje taktove (mjera iz `Takt:`, zadano 4/4), a dodijeljeno trajanje u snimku se razlikuje za više od 50 %, to je upozorenje (vjerovatno pogrešno prepisan instrumental).
- **Neslaganje strukture** (u snimku je dio koga nema u tekstu, ili obrnuto): poravnanje to ne može popraviti, jer ne preskače. Područje s naglo nižim skorom se označi kao „moguće neslaganje teksta i snimka od m:ss“. Popravka je izmjena `akordi.txt` (npr. dodati ponovljeni refren) i dugme „Učitaj tekst ponovo“ na stranici, koje ponovo pokrene poravnanje. *(Moja odluka.)*

### Pregled i kucanje (`tools/pregled.py` + `tools/pregled.html`)
- `python -m tools.pregled "<pjesma>"`: pokrene analizu ako `work/<pjesma>/analysis.json` ne postoji, pokrene poravnanje i otvori lokalnu stranicu (stdlib `http.server` na 127.0.0.1, slučajan port) u pregledniku. Server poslužuje mp3, pa se ništa ne bira ručno, i prima „Spremi“ (POST) koji upisuje `ground_truth/<pjesma>.json`.
- **Stranica:** traka dijelova; traka akorada na mreži udaraca, gdje je trenutni akord istaknut dok svira; stih ispod; nesigurni akordi označeni. Kontrole su play/pauza, brzina 50–100 % i skok na akord klikom.
  - **Pomjeranje:** klik na granicu, pa ←/→ pomjera za jednu dobu, a Shift+←/→ za četvrtinu dobe (granica ne mora biti na udarcu, za rubato i greške trackera). *(Moja odluka.)*
  - **Mreža udaraca:** ako tracker uhvati pola ili duplo tempo, dugmad ×2 i ÷2 promijene mrežu prije pregleda. *(Moja odluka.)*
  - **Kucanje:** dugme „Kucaj od ovdje“. Svaki pritisak razmaknice postavlja početak sljedećeg akorda iz teksta na najbliži udarac (ili na samo vrijeme pritiska, umanjeno za kašnjenje, ako je do udarca više od četvrtine dobe).
  - **Spremi nacrt:** upiše `reviewed: false`; može se nastaviti kasnije.
  - **Potvrdi:** upiše `reviewed: true`, ali tek kad je svaki označeni (nesigurni) akord potvrđen klikom ili pomjeren. Do tada je dugme isključeno i piše koliko ih je ostalo. *(Moja odluka.)*
- Stari ground truth se ne briše tiho: prije prepisivanja ide u `ground_truth/.arhiva/<pjesma>-<datum>.json`.

### `ground_truth/<pjesma>.json`
```json
{"song": "…", "source": "tekst", "transpose": 0, "reviewed": true,
 "chords": [{"c": "Bm", "s": 0.82, "e": 4.51}, …],
 "sections": [{"name": "Strofa 1", "s": 36.1, "e": 76.0}, …],
 "beat_grid": [0.82, 1.28, …],
 "align": {"score_margin": 12.3, "flagged": 4}}
```
- `beat_grid` su udarci našeg trackera, samo za pregled i agenta. **Nije `beats`**, pa ga `eval.py` ne mjeri.
- Tekst pjesme se ne upisuje.

### `eval.py`
- Fajlovi s `"reviewed": false` (ili bez ključa) se preskaču i navedu ispod tabele kao „nepregledano“. Mjerilo su samo pregledane pjesme.

## Odluke koje sam donio sam (Elvis ih provjerava)
Označene su gore s *(Moja odluka.)*: područja van teksta kao `X`; nepoznat akord je uvijek greška; prošireni rječnik akorada; `Takt:` za mjeru, zadano 4/4; neslaganje strukture se popravlja u `akordi.txt` uz oznaku na stranici; granice u četvrtinama dobe i ×2/÷2 mreže; nacrt i potvrda tek kad su sve oznake pregledane.

## Šta ostaje builderu
- Tačan prag sigurnosti za označavanje (krenuti s donjih 10 % po pjesmi i podesiti na testnoj pjesmi).
- Izgled stranice za pregled, u stilu dizajna aplikacije (tamna podloga, narandžasti akcent), bez frameworka, kao `web/viewer.html`.
- Kako se testira poravnanje: sintetička pjesma iz faze 1 (`tests/synth.py`) s poznatim akordima, uključujući transponovan tekst i uvod bez akorada.
