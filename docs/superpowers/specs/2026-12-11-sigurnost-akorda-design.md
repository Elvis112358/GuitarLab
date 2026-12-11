# Broj sigurnosti akorda u nacrtu (mala izmjena)

Odlučeno 2026-12-11 (Elvis): „?“ na akordu ostaje kakav je; broj sigurnosti se samo čuva, da se poslije potvrde
sljedeće pjesme izmjeri hvata li „?“ akorde koje Elvis stvarno mijenja ili briše.

## Zašto
Poravnanje (`engine/align.py`) već računa sigurnost svakog akorda: prosjek po dobama razlike između dodijeljenog
akorda i najboljeg drugog osnovnog šablona (dur/mol/7). Iz nje nastaje samo `flag` (donjih 10 % ili ispod 0, plus
mjesta bez pratnje), a broj se baca. Bez broja se ne može reći bi li drugi prag uhvatio više grešaka.

## Šta se mijenja
- `align_chart`: svaki akord dobija `conf` (float, 3 decimale; `None` za X i N, koji nemaju šablon).
- `build_candidate`: `conf` ide u akorde kandidata, pa ga imaju `work/<pjesma>/pregled_kandidat.json` i nacrt.
- Ništa drugo: `flag`, prag, oznake, vremena, model v4, player, editor i server ostaju isti. Broj se ne prikazuje.

## Pristupi
1. **Samo sačuvati broj** (izabrano): jedna linija u poravnanju i prenos u kandidata; mjerenje kasnije.
2. Poredak panela po sigurnosti i postotak uz akord: odložen dok mjerenje ne pokaže da „?“ propušta greške.

## Kasnije (nije dio ove izmjene)
Kad Elvis potvrdi sljedeću pjesmu iz `training/`: uporediti `pregled_kandidat.json` s potvrđenim nacrtom
(promijenjeni/obrisani akordi, koliko ih je imalo „?“, bi li prag 20 % uhvatio ostale).

## Plan
1. Test u `tests/test_align.py`: akordi iz `align_chart` imaju `conf`; za X/N je `None`, za ostale broj; akordi s
   `flag` zbog niske sigurnosti imaju `conf` među najnižima. Test u `tests/test_groundtruth.py`: kandidat nosi `conf`.
2. Implementacija u `engine/align.py` i `tools/groundtruth.py`.
3. Cijeli pytest, commit.
