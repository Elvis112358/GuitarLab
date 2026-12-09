# Note (Vokal, Lead gitara) i raspored na vratu: mjere (faza 11 B)

Spec: `docs/superpowers/specs/2026-12-09-faza11b-vokal-lead-vrat-design.md`. GP fajlovi se koriste samo interno; ovdje su samo brojke i nazivi pjesama.

## Proba basic-pitcha (2026-12-09)
- **Okruženje:** `.venv-sep` (Python 3.11.15). U njega je instaliran `basic-pitch==0.4.0 --no-deps`, uz `pretty_midi`, `resampy` 0.4.3 (već bio tu) i `mir_eval` 0.8.2. numpy je ostao 2.4.6, TensorFlow nije instaliran, a onnxruntime je 1.32.0 (već bio tu).
- **Model:** `basic_pitch/saved_models/icassp_2022/nmp.onnx` (`ICASSP_2022_MODEL_PATH` sam bira ONNX kad TensorFlowa nema). TensorFlow se ne učitava (`"tensorflow" not in sys.modules`). Upozorenja o CoreML, TFLite i TF su samo obavijesti.
- **Libar**, gitarska traka (becruily, 328,9 s), pragovi 0,5 / 0,3, najkraća nota 80 ms:
  - 3 199 nota;
  - učitavanje 2,8 s, predviđanje 13,3 s na CPU-u;
  - amplitude od 0,20 do 0,89, medijan 0,48.
- Note ne dolaze sortirane po vremenu, pa ih alat sortira.
- **Zaključak:** ONNX put radi u `.venv-sep`. Rezerve (`.venv-pitch`, TensorFlow samo za admin) zasad ne trebaju.

## GP poravnat sa snimkom (2026-12-09)
`python -m tools.gp_poravnaj --training training/batch2 --work work/batch2` piše `work/batch2/<pjesma>/gp_poravnat.json` (nikad u git).

Postupak:
- chroma GP nota (po GP tempu, ponavljanja razmotana) i chroma snimka bez bubnjeva idu kroz DTW s podnizom na 10 Hz;
- pomak tona bira najbolje poravnanje od četiri kandidata po profilu tonova (i 0);
- početak note se primakne onsetu u traci instrumenta (±50 ms).

Takt je dobar kad je sličnost ≥ 0,6. Pjesma je uspjela kad je dobrih taktova bar 50 %.

| Pjesma | Pomak | Kvalitet | Dobri taktovi | Uspjelo |
|---|---|---|---|---|
| Atomsko Sklonište - Johnny | +0 | 0.73 | 89 % | da |
| Bijelo Dugme - Ipak poželim neko pismo | +0 | 0.56 | 41 % | ne |
| Bijelo Dugme - Đurđevdan | +0 | 0.72 | 96 % | da |
| Gibonni - Libar | +0 | 0.80 | 100 % | da |
| Hanka Paldum - Voljela sam voljela | +0 | 0.73 | 96 % | da |
| Haris Džinović - Dajte vina hoću lom | +2 | 0.61 | 56 % | da |
| Parni Valjak - Sve još miriše na nju | +2 | 0.66 | 72 % | da |
| Pink Floyd - Wish You Were Here | +0 | 0.73 | 89 % | da |
| Queen - You Don't Fool Me | +1 | 0.64 | 65 % | da |
| Smak - Profesor | +0 | 0.75 | 96 % | da |
| Toma Zdravković - Ispod palme | +1 | 0.53 | 25 % | ne |
| Valentino - Oka tvoja dva | +0 | 0.70 | 88 % | da |

Šta se vidi:
- **Pomak tona** se slaže s nacrtima akorada: Haris i Parni Valjak +2, Queen +1. Samo pomak iz profila tonova je za Tomu dao +5, pa se pomak sad bira po kvalitetu cijelog poravnanja.
- **Neuspjele pjesme:**
  - Toma ima samo 25 % dobrih taktova (pomak +1; nacrt akorada je imao 0). Treba poslušati da li GP odgovara snimku.
  - Ipak poželim ima 41 %. GP pokriva 179 od 268 s, a dio koji pokriva se slabo poklapa.
- **Johnny je uspio** (89 %), iako je bila sumnja da je GP druga verzija. Poravnanje tonova kaže da GP odgovara snimku, pa je razlika u akordima vjerovatno do modela. Treba provjeriti na uho (admin sloj GP).
- **Đurđevdan i Hanka** (potvrđeni na uho) imaju 96 % dobrih taktova.
