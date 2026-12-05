# Batch2: model v4 prema GP nacrtima (2026-12-05)

Model v4 na Demucs trakama (`work/batch2/<pjesma>/stems/`). GP nacrt (`training/batch2/<pjesma>/akordi.txt`) je poravnat na snimak istim alatom kao pregled (`build_candidate`). Slaganje je udio trajanja na kojem model bez teksta čuje isto što piše u poravnatom nacrtu.

**Nacrti nisu potvrđeni**, osim što je Elvis na uho potvrdio GP za Đurđevdan i Hanku (do 1:40). Neslaganje zato može biti greška modela, greška GP nacrta ili loše poravnanje.

| Pjesma | GP → snimak | dur/mol | korijen | Najčešća razlika (GP → model) |
|---|---|---|---|---|
| Valentino - Oka tvoja dva* | 0 | 89 | 92 | E7 → Em 2% |
| Hanka Paldum - Voljela sam voljela* | 0 | 82 | 82 | Dm → C 7% |
| Toma Zdravković - Ispod palme | 0 | 72 | 82 | E7 → Em 5% |
| Gibonni - Libar | 0 | 71 | 72 | Dm → F 4% |
| Haris Džinović - Dajte vina hoću lom | +2 | 67 | 77 | E → Em 5% |
| Parni Valjak - Sve još miriše na nju | +2 | 62 | 71 | C7 → Cm 3% |
| Bijelo Dugme - Ipak poželim neko pismo* | 0 | 55 | 65 | Fm → F 5% |
| Smak - Profesor | 0 | 52 | 76 | Dm → D 13%, Cm → C 7% |
| Pink Floyd - Wish You Were Here | 0 | 49 | 62 | Gm → G 10% |
| Queen - You Don't Fool Me | +1 | 42 | 74 | F7 → Fm 25% |
| Bijelo Dugme - Đurđevdan | 0 | 40 | 72 | Am → A 17%, Dm → D 10% |
| Atomsko Sklonište - Johnny | 0 | 15 | 51 | E7 → Em 22%, Am → Em 15% |
| **Prosjek** | | **58** | **73** | |

\* GP pokriva samo dio snimka (Valentino 3,4 od 5,1 min, Hanka 2,2 od 3,75, Ipak poželim 3,0 od 4,5).

## Šta se vidi
- **Korijen je uglavnom dobar (73%), a dur/mol nije (58%).** Isti obrazac kao Smak „Ljudi nije fer“ i Đurđevdan: model zamijeni dur i mol na istom korijenu (Dm ↔ D, Cm ↔ C, F7 ↔ Fm, Am ↔ A).
- **Đurđevdan** (GP potvrđen): model i dalje čuje A/D gdje je Am/Dm. Uzrok je poznat (alikvoti basa, tiha pratnja; `razdvajanje-traka.md`); v4 to ne rješava.
- **Wish You Were Here:** GP ima G i Gm podjednako, a pjesma je u G duru. Vjerovatno je GP nacrt pogrešan (akordi izvedeni iz nota), a model u pravu. Provjeriti na sluh.
- **Queen:** poravnanje kaže da je snimak pola tona iznad GP-a, a model čuje Fm gdje GP kaže F7. Provjeriti štim snimka i da li je GP u pravom tonalitetu.
- **Johnny:** GP je `Am E7 Am A7` cijelo vrijeme, a model čuje Am, E, G, C, Dm. Mnogo upozorenja „Moguće neslaganje teksta i snimka“: GP vjerovatno nije ista verzija ili raspored, pa poravnanje ne uspijeva. Prvo poslušati da li GP uopšte odgovara snimku.
- **Mnogo upozorenja „Instrumental u redu N: tekst kaže X doba, u snimku Y“** (Parni Valjak 79, Wish You Were Here 66, Ipak poželim 50): dužine taktova iz GP-a se ne slažu s mrežom udaraca. Kod sporih pjesama (WYWH 60 BPM) mreža udaraca je vjerovatno duplo gušća; na stranici se popravlja dugmadima ×2 / ÷2.

## Redoslijed pregleda (prijedlog)
1. Brze potvrde, gdje se model i GP slažu: Valentino, Hanka, Toma, Libar.
2. Gdje odlučuje uho (model ili GP): Wish You Were Here (G/Gm), Smak Profesor (Dm/D, Cm/C), Queen (F7/Fm i pola tona), Haris i Parni Valjak (E/Em, C7/Cm).
3. Đurđevdan (GP već potvrđen na uho, samo vremena).
4. Johnny tek kad se vidi da GP odgovara snimku.

Komanda: `.venv\Scripts\python -m tools.pregled "<pjesma>" --training training/batch2 --work work/batch2`.
