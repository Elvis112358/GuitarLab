# Nalazi o modelu iz potvrđenih pjesama

Šta je pregled pojedine pjesme otkrio o greškama modela. **Model se ne mijenja dok sve pjesme iz `training/` nisu potvrđene** (odlučeno 2026-12-05): tada agent za trening podešava parametre na svim pjesmama zajedno (uči na 9, mjeri na 10., uvijek i na Sinanu), a hipoteze odavde provjerava na svim pjesmama, ne na jednoj.

## Bajaga i Instruktori: „Godine prolaze“ (potvrđena 2026-12-05)

Mjera: početak akorda iz prijedloga poravnanja (`engine/align.py`, `build_candidate`) prema potvrđenom `ground_truth`; „tačno“ = unutar 0,1 s. Doba ≈ 0,487 s (≈123 BPM).

**Rezultat modela:** 198 akorada, isti niz kao u tekstu. 179 (90,4%) potvrđeno na vremenu koje je model predložio, 19 pomjereno.

**Greške:**
1. **D → A prerano (12 mjesta), 0,7–2 dobe.** Bas pređe na A (kvinta od D ili najava) prije gitare, a poravnanje se jako oslanja na bas (`bass_weight`, `bass_mix`).
2. **Dio bez pratnje 2:43–2:55 (9 akorada), 1–1,7 dobe prerano.** Prepoznavanje dijela bez pratnje (`GAP_SMOOTH`, `GAP_MIN_BEATS`) krene dobu ranije i odsiječe akord koji traje; `_retime` taj akord ne računa u raspon, pa svi sljedeći kasne za njim.
3. **10 od 19 ispravki je na „i“ (pola dobe).** Poravnanje radi po dobama i sinkopiranu promjenu ne može predstaviti.

**Eksperimenti (svi vraćeni, ništa nije usvojeno):**

| Izmjena | Tačno (≤0,1 s) | Od 19 ispravljenih pogođeno | Od 179 dobrih pokvareno |
|---|---|---|---|
| Model kakav jeste | 90,4% | 0 | 0 |
| `bass_weight` 0 | 76,3% | 2 | 30 |
| `bass_weight` 0,1 | 83,3% | – | – |
| `bass_mix` 0,25 / 0 | 80,3% / 73,2% | – | – |
| `root_boost` 0,25 | 85,9% | 0 | 9 |
| bas na kvinti vrijedi kao korijen (0,5 / 0,8 / 1,0) | 82,8% / 78,3% / 74,7% | 1 | 16 |
| `self_transition` 0,95 | isto kao model | 0 | 0 |
| `_retime` uzima i odsječeni akord na početku praznine | 88,9% | 0 | 3 |
| poravnanje na pola dobe (brzi eksperiment) | 15,7% | 0 | 148 |

**Pouke:**
- Bas ukupno više pomaže nego šteti; slabljenje basa popravi 1–2 akorda, a pokvari 9–30.
- Popravka praznine sama ne pomaže: tipična dužina akorda (npr. A = 4 dobe) uzima se iz ostatka pjesme, a tamo je napuhana greškom D → A. Prvo popraviti D → A, pa onda prazninu.
- Pola dobe je jedino što je pomoglo na D → A (pomak do ±0,5 dobe), ali eksperiment je imao grešku: dio 2:30–3:00 pomjeren za 20 doba (vjerovatno konstante praznine ili `_retime` na pola dobe). Nije istraženo.
- Mjera je pristrasna: 90% potvrđenih vremena je baš prijedlog modela, pa svaka izmjena koja pomjera granice gubi. Treba više pjesama prije zaključka.

**Za kasnije (kad su sve pjesme potvrđene):**
- mjera vremena poravnanja u `eval.py` (prijedlog modela prema potvrđenim vremenima), da svaka iteracija dobije ovu tabelu;
- poravnanje na pola dobe (ispraviti grešku iz eksperimenta), mjereno na svim pjesmama;
- provjeriti da li je D → A prerano (bas prije gitare) opšta pojava ili samo ova pjesma.
