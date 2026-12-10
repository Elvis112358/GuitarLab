# Faza 11 B, dopuna: dvije gitare (Lead i Ritam)

Datum: 2026-12-10. Grana `faza11b-vrat`, nastavak speca `2026-12-09-faza11b-vokal-lead-vrat-design.md`. Ide prije spajanja faze B u `main`.

## Zašto
Na Libru sloj „Lead gitara“ miješa dvije gitare: ritam (akustični akordi) i lead (ukrasi, solo) su u istim notama na vratu i u tabu, pa gitarista ne vidi šta svira koja gitara. Elvis (2026-12-10): „Manje je bitno koja je koja, ali je bitno da je svaka za sebe.“
- **Lead gitara:** lickovi, melodija, ukrasi, aranžmani, viši tonovi na vratu.
- **Ritam gitara:** rifovi ili razloženi akordi, bliže basu, temelj pjesme.

## Ciljevi
- Na vratu i u tabu svaka gitara je svoj sloj: **Lead gitara** i **Ritam gitara**.
- Kad postoje dvije audio trake gitare, i mikser ima dvije gitare.
- Tri izvora podjele, svi u admin programu, da se uporede na istim pjesmama. Elvis poslije odlučuje šta ide korisniku.

## Ne cilj
- Vlastiti model za razdvajanje zvuka lead i ritam gitare (zapisano za kasnije u `docs/trening-modela/README.md`).
- Korisnička verzija. Ništa iz ove dopune ne ide u `--korisnik` dok Elvis ne odluči.
- Više od dvije gitare po pjesmi (treća gitara ide u bližu od dvije uloge).

## Anti-ciljevi
- Podjela koja „skače“: ista fraza pola u Lead, pola u Ritam, iz takta u takt. Bolje je cijeli dio dati jednoj gitari nego razbiti frazu.
- Zvuk ili trake korisnika na bilo kojem serveru. MVSep izuzetak važi samo za Elvisa (vidi niže).
- GP kao izvor istine.

## Kako se ocjenjuje (Elvis 2026-12-10)
1. **Elvisova ocjena je glavna:** gleda i sluša u playeru (slojevi Lead i Ritam uz sloj GP (referenca) i solo traka u mikseru) i kaže da li valja.
2. **Mjera prema GP-u je druga:** na pjesmama gdje GP ima posebne trake za lead i ritam, udio poravnatih GP nota čiju ulogu podjela pogodi. GP je izvor za učenje parametara, ne izvor istine.

Uloge GP traka su u `docs/trening-modela/gp-trake.json`. Danas samo Libar, Pink Floyd i Queen imaju oznaku `lead`. Ostale gitarske trake se pregledaju i označe kao `ritam` ili `lead` (po nazivu i sadržaju), a Elvis potvrdi oznake prije mjerenja. Pjesme s jednom GP gitarom koja svira oboje ne ulaze u mjeru uloga.

## Pristupi (Elvis je izabrao sva tri, samo admin, 2026-12-10)

| Izvor | Šta radi | Prednost | Mana |
|---|---|---|---|
| **1. Podjela nota** | Note iz jedne gitarske trake (basic-pitch) dobijaju ulogu po osobinama | Radi uvijek, lokalno, i na mono snimcima | Mikser i dalje ima jednu gitaru; teško kad obje sviraju u istom registru |
| **2. Stereo** | Kad su gitare lijevo i desno, gitarska traka se dijeli po panorami na dvije audio trake | Pravo razdvajanje zvuka, lokalno, bez modela | Radi samo na dijelu pjesama (u batch2 je 4 od 12 gitarskih traka praktično mono; Libar je skoro sav u sredini) |
| **3. MVSep** | Gitarska traka ide MVSep servisu (model „Lead/Rhythm Guitar“), vraćaju se dvije trake | Jedini postojeći model za lead/ritam | Šalje se zvuk trećoj strani; nalog, ključ i moguća cijena; kvalitet nepoznat |

**Redoslijed po pjesmi:** MVSep (ako je urađen) → stereo (ako je pjesma široka) → podjela nota. To je zadani izvor. Analiza računa sve izvore koje pjesma ima i sve ih sprema, pa admin u playeru prebacuje izvor odmah, bez nove analize (poređenje na sluh i oko je glavna ocjena). *Poziv graditelja (provjera speca): izvori se čuvaju svi, ne kao jedno podešavanje koje traži ponovnu analizu.*

## 1. Podjela nota
Ulaz su očišćene note gitare (`engine/lead.py`), akordi i udarci iz iste analize. Svaka nota dobija ulogu `lead` ili `ritam`.

Osobine po noti (za odluku):
- broj nota koje počinju zajedno s njom (hvat ≥ 3 → ritam);
- visina u odnosu na bas i na ostatak gitare u tom taktu (više → lead);
- da li je ton akorda koji tada svira (ritam je skoro uvijek ton akorda);
- ponavljanje istog obrasca iz takta u takt (rif, strumovanje → ritam);
- trajanje i razmak do susjednih nota (brze pojedinačne note → lead).

**Izglađivanje:** odluka po noti ide kroz Viterbi s dva stanja (lead/ritam) i kaznom za promjenu, tako da fraza ostane u jednoj ulozi (anti-cilj „skakanje“). Istovremeno mogu svirati obje uloge (npr. akord i ukras iznad), pa se izglađivanje radi u dvije niti: nota može pripasti lead niti, a ostale u istom trenutku ritam niti.

**Kad nema lead dionice** (npr. samo strumovanje kroz pjesmu), sve note su ritam, a sloj Lead je prazan s porukom. Ovo nije greška.

Parametri su u `AnalysisConfig` (nova grupa `split`), podešavaju se prema GP-u, pa ih Elvis potvrdi u playeru.

## 2. Stereo
- Nov korak u `tools/razdvoji.py` ili poseban alat u `.venv-sep`, poslije spremanja traka.
- **Kad:** gitarska traka je široka. Korelacija L/D ispod praga (početno 0,6) i panorama ima dva vrha. Pragovi se podešavaju na batch2 (Johnny 0,22, Parni Valjak 0,19, Hanka 0,30).
- **Kako:** STFT lijevog i desnog kanala, panorama po tačci vremena i frekvencije, dvije grupe (lijeva i desna, sa granicom između vrhova), meke maske koje u zbiru daju 1. Tako `gitara_1 + gitara_2 = guitar` bez gubitka.
- Rezultat: `stems_model/guitar_a.wav` (lijevo) i `guitar_b.wav` (desno). basic-pitch radi na svakoj.
- **Slojevi prate trake, ne note:** kod stereo izvora svaka traka je jedna gitara i sve njene note idu u njen sloj (cilj je da je svaka gitara za sebe). Naziv trake i sloja je uloga koju ima većina njenih nota po podjeli nota (Lead gitara / Ritam gitara).
- **Obje strane iste uloge** (česti rok raspored: dvije ritam gitare lijevo i desno, lead u sredini): slojevi i klizači se zovu „Ritam gitara (lijevo)“ i „Ritam gitara (desno)“. Lead iz sredine tada curi u obje trake. To je poznata mana stereo izvora: mjeri se, a Elvis za takvu pjesmu bira drugi izvor.
- *Poziv graditelja (provjera speca): samo dvije grupe (lijevo, desno), bez treće za sredinu. Treća grupa je moguća kasnije ako mjerenje pokaže da treba.*

## 3. MVSep (samo admin)
- **Izuzetak od pravila „zvuk nikad ne ide na server“:** samo Elvisov admin program, samo gitarska traka (`stems_model/guitar.wav`), samo na Elvisov klik po pjesmi. Nikad automatski, nikad u korisničkoj verziji. Upisuje se u `CLAUDE.md`.
- **Nalog i API ključ** pravi Elvis na mvsep.com. Ključ se čuva lokalno, van gita (npr. u podešavanjima admin programa na disku), nikad u logu.
- **Prije prvog slanja** Elvis provjeri MVSep uslove: koliko dugo čuvaju fajlove i cijenu. Graditelj provjeri u API-ju tačan `sep_type` za Lead/Rhythm i format izlaza.
- Rezultat: `stems_model/guitar_lead.wav` i `guitar_rhythm.wav`, uz zapis u `info.json` (izvor `mvsep`, `sep_type`, datum). Uloge su poznate iz servisa.
- Isti korak „gitara“ (`tools/note_gitare.py`) radi basic-pitch na svakoj od dvije trake.

## Format podataka
- `analysis.json`:
  - `lead` i `ritam`: liste nota `{s, e, p, c, str, fret, gp}` za zadani izvor (da player i stari kod rade jednostavno);
  - `gitare`: `{"zadano": "mvsep" | "stereo" | "note", "izvori": {"<izvor>": {"slojevi": [{"id", "naziv", "uloga", "traka", "notes"}]}}}`. Kod `note` izvora traka je `guitar` za oba sloja; kod `stereo` i `mvsep` svaki sloj ima svoju audio traku za mikser;
  - `nesigurno` dobija ključ `ritam`.
- **Stari `analysis.json`** (bez ključa `gitare`): `lead` tu znači sve note gitare. Player ga prikazuje kao „Lead gitara“ uz kratku napomenu „Stara analiza: obje gitare zajedno, analiziraj ponovo“, a sloj Ritam je prazan s istom porukom. *Poziv graditelja (provjera speca).*
- **Korisnička verzija:** njen Python nema basic-pitch, pa nema koraka „gitara“, ni nota gitare (`lead` i `ritam` prazni, bez `gitare`). Engine je isti i ništa posebno ne treba.
- Raspored na vratu: obje uloge kroz isti Viterbi kao danas, svaka posebno (ritam sa sklonošću nižim pozicijama, lead s `lead_pref`).
- `note_gitare.json`: jedna lista po audio traci gitare (`guitar`, ili dvije trake), da analiza ne mora ponovo zvati basic-pitch.

## Player
- **Slojevi:** Akordi, Vokal, Lead gitara, Ritam gitara, Bas, pa GP (referenca) samo u adminu. Boja Ritam gitare je nova, iz iste palete pojačala; prijedlog je prigušena zelena #9CCB7A (poziv graditelja, Elvis može promijeniti).
- **Mikser:** prati izabrani izvor. Kod `note` izvora jedna „Gitara“; kod `stereo` i `mvsep` dva klizača s nazivima slojeva. Backing track utiša sve gitare.
- **Admin:** izbor izvora u playeru (MVSep / Stereo / Note), prebacivanje odmah, s vratom, tabom i mikserom zajedno; i dugme „Razdvoji gitare (MVSep)“. Izbor se pamti po pjesmi lokalno.
- Stari `analysis.json` bez `ritam` i dalje radi (sloj Ritam prazan s porukom).

## Mjerenje
- Uloge prema GP-u: udio GP nota (u dobrim taktovima) čija je najbliža naša nota (±50 ms, isti ton) dobila tačnu ulogu, po pjesmi i ukupno, za svaki izvor koji pjesma ima.
- Tabela u `docs/trening-modela/note-i-vrat.md`, uz Elvisove ocjene po pjesmi (prihvaćeno / ne valja i zašto).

## Šta ostaje graditelju
- Tačne osobine i težine podjele nota, broj niti i kazna promjene (podešava se prema GP-u, potvrđuje Elvis).
- Granica dva vrha panorame i oblik maske.
- Gdje tačno u kodu žive stereo i MVSep koraci (u `tools/razdvoji.py` ili posebni alati), da prate postojeći obrazac koraka posla.

## Redoslijed rada na grani
1. Task 9 iz postojećeg plana (mjera nota prema GP-u, granice prigušivanja), jer daje funkcije mjerenja koje ova dopuna koristi.
2. Podjela nota i slojevi Lead/Ritam u playeru.
3. Stereo.
4. MVSep (čeka Elvisov nalog i ključ; bez njih se ostalo završava).
5. Task 10 (dokumentacija, testovi, završni pregled), pa Elvis odlučuje o spajanju.
