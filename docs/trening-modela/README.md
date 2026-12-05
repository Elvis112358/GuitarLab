# Trening modela: nalazi i plan

Sve što pregled potvrđenih pjesama otkrije o greškama modela, i šta iz toga treba isprobati pri treningu.

## Pravila
- **Model se ne mijenja dok sve pjesme iz `training/` nisu potvrđene** (odlučeno 2026-12-05). Tada agent za trening podešava parametre na svim pjesmama zajedno: uči na 9, mjeri na 10., a svaka iteracija se mjeri i na Sinanu („Još uvek seća me sve na tebe“), koji nikad ne ulazi u učenje.
- Svaka iteracija mijenja jednu stvar i dobija tabelu prije/poslije; Elvis odlučuje da li je prihvata.
- Eksperimenti na jednoj pjesmi se bilježe, ali se ne usvajaju: hipoteza vrijedi tek kad se potvrdi na više pjesama.

## Struktura
- `pjesme/<pjesma>.md`: nalazi jedne potvrđene pjesme (greške modela, eksperimenti s tabelom, pouke). Naziv kao folder u `training/`.
- Ovaj fajl: zbirni pregled pjesama i otvorene hipoteze koje treba provjeriti na svim pjesmama.

## Pjesme

| Pjesma | Potvrđena | Akordi tačni na prijedlogu modela (≤0,1 s) | Glavne greške |
|---|---|---|---|
| [Bajaga i Instruktori: Godine prolaze](pjesme/Bajaga%20i%20Instruktori%20-%20Godine%20prolaze.md) | 2026-12-05 | 179 od 198 (90,4%) | D → A prerano (bas prije gitare), dio bez pratnje počne dobu ranije, sinkope na pola dobe |

## Otvorene hipoteze

| Hipoteza | Izvor | Kako provjeriti |
|---|---|---|
| Promjena akorda se dešava na „i“ (pola dobe), a poravnanje radi po dobama | Bajaga: 10 od 19 ispravki | poravnanje na pola dobe (prvi eksperiment imao grešku u dijelu bez pratnje), mjereno na svim pjesmama |
| Bas najavi sljedeći akord prije gitare (D → A) | Bajaga: 12 mjesta | broj takvih ispravki po pjesmama; ako je opšta pojava, ocjena koja manje vjeruje basu na samoj granici akorda |
| Dio bez pratnje počinje dobu prerano i odsiječe akord koji traje | Bajaga: 9 akorada | provjeriti na drugim pjesmama s prazninom; popravku `_retime` mjeriti tek kad D → A ne kvari tipične dužine |

## Alati koji fale
- Mjera vremena poravnanja u `eval.py` (prijedlog modela prema potvrđenim vremenima), da svaka iteracija automatski dobije tabelu kao u `pjesme/`.
