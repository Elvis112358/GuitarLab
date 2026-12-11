# Poravnanje teksta s vokalom (faza 11 A, 2026-12-09)

Elvis zalijepi samo tekst. Program nađe kad se pjeva svaka riječ (stable-ts + Whisper), a akordi modela v4 idu iznad riječi koja se pjeva kad se akord promijeni. Spec: `docs/superpowers/specs/2026-12-09-faza11-tekst-bez-akorada-design.md`.

## Proba (Smak i Bajaga, potvrđene pjesme)
**Referenca:** u Bajaginom `akordi.txt` svaki akord stoji iznad riječi, a `ground_truth` ima potvrđeno vrijeme akorda, pa je početak riječi ≈ vrijeme akorda. To daje 127 riječi. Smakovi akordi ne stoje iznad riječi, pa za njega takve reference nema: Smak je provjeren na sluh.

| Varijanta | Bajaga: medijan greške početka riječi | Napomena |
|---|---|---|
| `medium`, Demucs vokal, hr | 0,47 s (sistematski +0,42 s) | riječ počinje kasnije od Elvisovog klika akorda |
| `medium` + VAD | — | Smak: 11 stihova se srušilo na 54,2 s; odbačeno |

- **Pomak:** model ne pomjera vremena. Uz pomak od −0,4 s Bajaga zvuči tačnije, ali Elvis je presudio da ostaje bez pomaka („Smak je savršeno pokupio kad se šta pjeva“).
- **Jesu li Elvisovi klikovi akorada pomjereni?** Nisu:
  - medijan razlike promjena akorada modela v4 prema `ground_truth` je 0,00 s;
  - na istom udarcu je 79 % promjena (Bajaga) i 77 % (Smak).
  Razlika od 0,4 s je između početka riječi i promjene akorda: akord se mijenja na udarac, a pjevač uđe malo kasnije. Učenje modela nije pokvareno.
- **Smakove oznake dijelova u `ground_truth` su pogrešne** (Elvis potvrdio):
  - pjevanje počinje na 0:18,6;
  - „Intro 2“ i „Intro 3“ su Strofa 1 i Refren;
  - treća strofa je na snimku, oko 1:57–2:28.
  Ispravlja se na sljedećem pregledu Smaka.

## Pravila koja su proba odredila
- **Sumnjivi stihovi se poravnaju ponovo** u prozoru između susjednih dobrih stihova. To je popravilo više Smakovih stihova iz trećeg bloka.
- „Ljudi nije fer / Čovek živi kao ker“ u trećem bloku (oko 2:00) i dalje nisu nađeni. Oni idu u tekst bez akorada i upozorenje ih nabraja. **Otvoreno:** Elvis da posluša pjevaju li se ti stihovi tu.
- **Instrumental** je pauza od najmanje dva takta. Jedan takt je cijepao stihove na običnom udahu od 2 s.
- Riječ duža od 3 s se skraćuje, jer je Whisper zna razvući preko instrumentala.

## Cijeli tok (program, grana `faza11-tekst`)
Rezultat na kopiji Smaka i Bajage, sa samo tekstom u `akordi.txt`, je u tabeli ispod.

| Pjesma | Riječi s vremenom | Ponovo poravnato (stihovi) | Akorada u tekstu | Dijelovi | dur/mol prema `ground_truth` | v4 sa starim tekstom |
|---|---|---|---|---|---|---|
| Bajaga | 187 | 5 | 193 | Intro, 3 dijela, 2 instrumentala | 77,2 % | 77,8 % |
| Smak | 146 | 3 (uz 22–23 iz trećeg bloka) | 155 | Intro, 4 dijela, 3 instrumentala | 76,9 % | 76,9 % |

- Iz teksta bez akorada dobija se isto prepoznavanje kao s tekstom u kojem su akordi. Ostaje samo greška modela v4: oko 23 % akorada Elvis ispravi u editoru.
- Vrijeme rada na ovom računaru: Whisper `medium` oko 1–2 minute po pjesmi, a priprema kandidata kao i do sada.
- Na Smaku editor javlja i „Instrumental u redu 56: tekst kaže 3,3 doba, u snimku 5“. Takt od tri akorda dijeli četiri udarca na tri jednaka dijela, pa provjera dužine odstupa. Popravlja se u editoru povlačenjem; pravilo se može doraditi kad se skupi više primjera.
