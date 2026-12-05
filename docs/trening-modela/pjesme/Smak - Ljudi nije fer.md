# Smak: „Ljudi nije fer“

U pregledu od 2026-12-05, još nije potvrđena. Referenca za mjerenje je za sada prijedlog poravnanja (akordi iz teksta, vremena iz modela). Brojevi ispod se mijenjaju kad Elvis potvrdi pjesmu.

## Pjesma
- 6/8, oko 185 BPM po četvrtini (dobra oko 123 BPM), 3:19.
- Snimak je za cijeli ton niže od teksta i GP-a (u F, tekst u G). Štim je tačan (odstupanje ispod 0,1 polutona).
- Rok zvuk s distorziranom gitarom i orguljama. Akordi traju pola takta do dva takta (0,5–2 s).
- Pomoćni izvor je Elvisov GP fajl (`smak - ljudi nije fer.gp4`, nije revidiran, ne ide u repo). Raspored iz GP-a se poklapa sa snimkom uz pomak od oko 0,1 s. Po njemu su u `akordi.txt` dodani uvod (tri dijela) i rif prije strofe, a treća strofa je izbačena jer je nema u snimku.

## Prepoznavanje bez teksta (`recognize_chords`)
Ovo je ono što model daje kad nema ni teksta ni GP-a.

Osnovno: korijen 71,1%, dur/mol 46,5%.

Najveće greške su dio trajanja na kojem model griješi:
- Dm čuje kao D: 10,9%.
- Gm čuje kao G: 10,4%.

Mol akordi se čuju kao dur. Terca se u chromi skoro ne vidi: na Dm mala terca ima 0,45, a velika 0,40, na Gm 0,26 prema 0,23. Gitara vjerovatno svira kvintne akorde (power chords), bez terce. Dur ili mol se tu ne može čuti, može se samo zaključiti iz tonaliteta.

Tonalitet koji model sad računa (Krumhansl na chromi, `engine/key.py`) je pogrešan: kaže C, a pjesma je u F. Tonalitet izveden iz ocjena akorada je tačan (F): bira se tonalitet čiji akordi najbolje objašnjavaju svaki udarac.

## Eksperimenti
Sve je mjereno na Bajagi (potvrđena) i Smaku (prijedlog, nepotvrđen). Mjera je dur/mol, a u zagradi korijen.

| Varijanta | Bajaga | Smak | Prosjek |
|---|---|---|---|
| Osnovno | 69,4 | 46,5 (71,1) | 57,9 |
| `self_transition` 0,7 | 72,8 | 47,7 (75,6) | 60,2 |
| `self_transition` 0,5 | 75,1 | 45,0 | 60,1 |
| `softmax_scale` 20 | 75,2 (76,2) | 46,0 (75,1) | 60,6 |
| `softmax_scale` 30 | 72,4 | 43,8 | 58,1 |
| `softmax_scale` 6 | 44,6 | 43,1 | 43,8 |
| `bass_weight` 0,5 | 67,1 | 44,4 | 55,8 |
| `bass_weight` 0 | 58,8 | 49,5 | 54,2 |
| `root_boost` 0 | 71,9 | 50,1 | 61,0 |
| `root_boost` 1 | 68,3 | 43,6 | 55,9 |
| `bass_mix` 0 | 63,8 | 35,8 | 49,8 |
| bez septakorada | 71,2 | 48,4 | 59,8 |
| terca u šablonu ×1,5 | 66,1 | 47,2 | 56,6 |
| tonalitet (Krumhansl) −0,1 za akorde van njega | 69,7 | 53,5 | 61,6 |
| tonalitet iz ocjena −0,1 (+ V dur iz harmonijskog mola) | 69,7 | 70,4 | 70,1 |
| `softmax_scale` 20 + tonalitet iz ocjena −0,1 | **77,8** | **76,7** | **77,2** |
| `softmax_scale` 20 + tonalitet samo kad terca nije jasna (τ 0,5) | 77,4 | 70,8 | 74,1 |

**Cijena pravila tonaliteta.** Na Sinanu („Još uvek seća me sve na tebe“) pravilo briše akorde van tonaliteta, a `CLAUDE.md` ih navodi kao boju te pjesme (E/E7, B7 u uvodu). Da li su stvarno tu, pokazaće Elvisova referenca:
- osnovno: E7 18 s i B7 16 s;
- tonalitet −0,1: E7 postaje Em, a B7 nestane;
- i blaža verzija (samo kad terca nije jasna) briše B7.

Sinan nema referencu, pa se ne zna koliko je od tih 16 s B7 stvarno.

Usvojeno kao **model v2** (Elvis, 2026-12-05): `softmax_scale` 20 i tonalitet iz ocjena akorada sa `key_penalty` 0,1. Stara verzija je v1.

Elvis je na Sinanu potvrdio E dur tamo gdje je v2 čuo Em. **v3** zato pušta akord van tonaliteta kad mu se terca kroz pjesmu jasno čuje (`key_third_gate` 0,125). Smak ostaje 76,7, jer su njegovi D i G kvintni akordi (mjera 0,10 i 0,05).

## Pouke
- Mol i dur se na distorziranim gitarama ne čuju, zaključuju se iz tonaliteta. Tonalitet treba računati iz akorada, ne iz Krumhansla na chromi.
- Pravilo tonaliteta pomaže rok pjesmama, a kvari pjesme s akordima van tonaliteta (hidžaz, posuđeni akordi). Prije usvajanja treba referenca za Sinana i još pjesama.
- `softmax_scale` 20 pomaže na obje pjesme, a na Sinanu ne briše boje (B7 24 s, E7 22 s). Ne utiče na poravnanje s tekstom.
