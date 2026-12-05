# Trening modela: nalazi i plan

Sve što pregled potvrđenih pjesama otkrije o greškama modela, i šta iz toga treba isprobati pri treningu.

## Pravila
- **Izmjena koja je izmjerena na pjesmama s referencom i popravlja ih usvaja se kao nova verzija modela** (Elvis, 2026-12-05; zamijenilo raniju odluku da se čeka da sve pjesme budu potvrđene). Svaka verzija je pun skup parametara u `engine/verzije/vN.json`. Stare verzije ostaju, pa se uvijek može vratiti na njih i porediti (`python -m tools.uporedi_verzije v1 v2`).
- Kad sve pjesme iz `training/` budu potvrđene, agent za trening podešava parametre na svim pjesmama zajedno: uči na 9, mjeri na 10., a svaka iteracija se mjeri i na Sinanu („Još uvek seća me sve na tebe“), koji nikad ne ulazi u učenje.
- Svaka iteracija mijenja jednu stvar i dobija tabelu prije/poslije; Elvis odlučuje da li je prihvata.
- Eksperimenti na jednoj pjesmi se bilježe, ali se ne usvajaju: hipoteza vrijedi tek kad se potvrdi na više pjesama.

## Verzije modela (prepoznavanje akorada bez teksta, dur/mol)

| Verzija | Datum | Šta je novo | Bajaga | Smak* | Sinan |
|---|---|---|---|---|---|
| v1 | 2026-12-05 | prototip (`softmax_scale` 12, bez tonaliteta) | 69,4 | 46,5 | čeka referencu |
| v2 | 2026-12-05 | `softmax_scale` 20; tonalitet iz ocjena akorada (`chord_key`), akordi van njega −0,1 (`key_penalty`) | 77,8 | 76,7 | čeka referencu |

\* Smak nije potvrđen; mjereno prema prijedlogu iz pregleda.

- Stara verzija se pokreće s `--config engine/verzije/v1.json` (`python -m engine analyze-stems …`), a poređenje s `python -m tools.uporedi_verzije v1 v2 [--nepregledane] [--greske]`.
- Poznat rizik v2: na Sinanu E7 postaje Em, a B7 u uvodu postaje Bm (v1 čuje E7 i B7). Sinan je pušten na pregled s nacrtom iz v2. Mjesta gdje se v1 i v2 razlikuju su u `training/Još uvek seća me sve na tebe/napomene.txt`. Kad Elvis potvrdi, vidi se koja je verzija u pravu.

## Struktura
- `pjesme/<pjesma>.md`: nalazi jedne potvrđene pjesme (greške modela, eksperimenti s tabelom, pouke). Naziv kao folder u `training/`.
- Ovaj fajl: zbirni pregled pjesama i otvorene hipoteze koje treba provjeriti na svim pjesmama.

## Pjesme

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
| Prepoznavanje: mol/dur iz tonaliteta (tonalitet iz ocjena akorada, −0,1 za akorde van njega) | Smak +24 | usvojeno u v2; na Sinanu E7 → Em i B7 → Bm, provjera na Sinanovoj referenci; ako je v1 u pravu, kazna samo za kvintne akorde bez terce |
| Prepoznavanje: kratak akord između dva ista (Bajaga: A D A, D 1–1,6 s) se preskoči | Bajaga: D → A 12% u v1, 7% u v2 | manji `self_transition` pomaže (0,7: +3), ali zajedno s v2 slabije; mjeriti na više pjesama |
| Prepoznavanje: tonalitet računati iz akorada, ne Krumhanslom na chromi | Smak: Krumhansl kaže C, a pjesma je u F | provjeriti na svim pjesmama; utiče i na prikaz tonaliteta u playeru |

## Alati koji fale
- Referenca za Sinana (`akordi.txt` → potvrđen `ground_truth`), da svaka iteracija ima mjeru na pjesmi koja nikad ne ulazi u učenje.
- Mjera vremena poravnanja u `eval.py` (prijedlog modela prema potvrđenim vremenima), da svaka iteracija automatski dobije tabelu kao u `pjesme/`.
