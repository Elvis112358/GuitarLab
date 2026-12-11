# Dodaj tekst poslije analize (admin)

Elvis, 2026-12-11. Kratak dizajn (mala izmjena). Mockupi: `.superpowers/mockups/tekst-*.png` (lokalno, nisu u gitu).

## Zašto

Pjesma je analizirana, a tekst se dodaje kasnije. Elvis hoće da zalijepi tekst, da program sam poravna riječi s vokalom i da tekst odmah teče u playeru (boji se riječ po riječ, akordi iznad riječi), uz Karaoke u mikseru. Danas to traži editor i klik na „Spremi nacrt“, jer player čita tekst samo iz `ground_truth`.

## Ciljevi

- Dugme „Dodaj tekst“ uz ostale dodatke u playeru i na kartici pjesme bez teksta.
- Tekst se lijepi u malom prozoru na licu mjesta, ne u editoru.
- Jedan posao: vremena riječi, pa akordi iznad riječi; faze i procjena na kartici kao kod analize.
- Kad posao završi, tekst teče u playeru bez spremljenog nacrta.

## Šta nije cilj

- Korisnička verzija (Whisper u instalaciji, bez editora): kasnije, kao slika admina.
- Promjena poravnanja (Whisper `medium`, bez VAD-a) ili editora.

## Pristupi

1. **Player čita prijedlog kad nema nacrta.** Izabrano (Elvis). `ground_truth` se ne dira dok Elvis ne spremi nacrt; pravilo da se mjeri samo potvrđeno ostaje.
2. Program sam spremi nepregledan nacrt. Odbijeno: mijenja `ground_truth` bez Elvisovog klika.
3. Samo vremena riječi, akorde iznad riječi računa player. Odbijeno: dvije logike za istu stvar.

## Dizajn

- **Player:** `player_data` uzima `pregled_kandidat.json` kad nema nacrta (`ground_truth` + `akordi.txt`), ali kandidat ima stihove. Tada `chords_source = "prijedlog"`, a `lines`, `sections`, `chords` i `words` dolaze iz kandidata kao iz nacrta. Nacrt uvijek ima prednost.
- **Prozor teksta:** kad je izvor prijedlog, iznad stihova stoji obavještenje (stil postojećeg `.notice`): „Tekst i akordi iznad riječi su prijedlog programa, još ih nisi pregledao.“, s linkom „Pregledaj u editoru“. Nema „U redu“; nestaje kad se nacrt spremi.
- **Dugme „Dodaj tekst“** (ikona `lyrics`):
  - u playeru u redu dodataka ispod miksera, kad pjesma nema stihova (ni nacrt ni prijedlog), a trake su gotove;
  - na kartici umjesto današnjeg linka „Zalijepi tekst“ (koji vodi u editor), za pjesmu bez `akordi.txt`.
- **Prozor „Dodaj tekst“:** naslov, rečenica „Zalijepi tekst stih po stih. Program nađe kad se pjeva svaka riječ i stavi akorde iznad riječi. Traje nekoliko minuta.“, polje za tekst, [Otkaži] [Poravnaj s vokalom]. Esc i Otkaži zatvaraju bez promjene.
- **Posao:** postojeća ruta `review/tekst` (zalijepljen tekst postaje `akordi.txt` bez akorada), pa posao `priprema` (već ima korake `rijeci` → `priprema`; bez vokalne trake i `trake`). Faze na kartici: „Vremena riječi“, „Akordi iznad riječi“ (nazivi koraka u `desktop/trajanja.py` i na kartici).
- Pjesma koja već ima nacrt akorada, a nema stihova: ostaje postojeći put u editoru („Uz pjesmu“ → Zalijepi tekst), jer tad tekst ide uz Elvisove akorde.
- **Kartica:** čipovi ostaju kakvi su danas („Bez akordi.txt“, pa „Akordi: nacrt“).

## Uz aktivnu analizu

Prijedlog pravi trake aktivne analize (plan `2026-12-11-aktivna-analiza.md`, Task 4); pravilo „akordi se uređuju samo na startnoj“ važi i za prijedlog: prva priprema postavi startnu analizu.

## Ostavljeno izvršiocu

- Kako player zna da je kandidat iz zalijepljenog teksta (npr. kandidat ima `lines`), i čitanje kandidata preko postojećeg `load_draft` ili nove funkcije.
- Gdje živi prozor (nova komponenta ili `Dialog` koji već postoji), uz 44 px dugmad i fokus na polju.
