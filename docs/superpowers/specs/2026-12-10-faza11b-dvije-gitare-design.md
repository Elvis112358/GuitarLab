# Faza 11 B, dopuna: dvije gitare (Lead i Ritam)

Datum: 2026-12-10. Grana `faza11b-vrat`, nastavak speca `2026-12-09-faza11b-vokal-lead-vrat-design.md`. Ide prije spajanja faze B u `main`.

## Zašto
Na Libru sloj „Lead gitara“ miješa dvije gitare: ritam (akustični akordi) i lead (ukrasi, solo) su u istim notama na vratu i u tabu, pa gitarista ne vidi šta svira koja gitara. Elvis (2026-12-10): „Manje je bitno koja je koja, ali je bitno da je svaka za sebe.“
- **Lead gitara:** lickovi, melodija, ukrasi, aranžmani, viši tonovi na vratu.
- **Ritam gitara:** rifovi ili razloženi akordi, bliže basu, temelj pjesme.

## Ciljevi
- Na vratu i u tabu svaka gitara je svoj sloj: **Lead gitara** i **Ritam gitara**.
- Kad postoje dvije audio trake gitare, i mikser ima dvije gitare.
- Dva lokalna izvora podjele (podjela nota i stereo), u admin programu, da se uporede na istim pjesmama. Elvis poslije odlučuje šta ide korisniku.
- MVSep je treći izvor, ali **sljedeća faza** (Elvis 2026-12-10, vidi zadnju sekciju). Format i player se ovdje prave tako da ga kasnije samo dodamo.

## Ne cilj
- Vlastiti model za razdvajanje zvuka lead i ritam gitare (zapisano za kasnije u `docs/trening-modela/README.md`).
- Korisnička verzija. Ništa iz ove dopune ne ide u `--korisnik` dok Elvis ne odluči.
- Više od dvije gitare po pjesmi (treća gitara ide u bližu od dvije uloge).

## Anti-ciljevi
- Podjela koja „skače“: ista fraza pola u Lead, pola u Ritam, iz takta u takt. Bolje je cijeli dio dati jednoj gitari nego razbiti frazu.
- Zvuk ili trake na bilo kojem serveru. U ovoj fazi ništa ne ide van računara.
- GP kao izvor istine.

## Kako se ocjenjuje (Elvis 2026-12-10)
1. **Elvisova ocjena je glavna:** gleda i sluša u playeru (slojevi Lead i Ritam uz sloj GP (referenca) i solo traka u mikseru) i kaže da li valja.
2. **Mjera prema GP-u je druga:** na pjesmama gdje GP ima posebne trake za lead i ritam, udio poravnatih GP nota čiju ulogu podjela pogodi. GP je izvor za učenje parametara, ne izvor istine.

Uloge GP traka su u `docs/trening-modela/gp-trake.json`. Danas samo Libar, Pink Floyd i Queen imaju oznaku `lead`. Ostale gitarske trake se pregledaju i označe kao `ritam` ili `lead` (po nazivu i sadržaju), a Elvis potvrdi oznake prije mjerenja. Pjesme s jednom GP gitarom koja svira oboje ne ulaze u mjeru uloga.

## Pristupi (Elvis je izabrao sva tri, samo admin, 2026-12-10; MVSep poslije, isti dan)

| Izvor | Šta radi | Prednost | Mana |
|---|---|---|---|
| **1. Podjela nota** | Note iz jedne gitarske trake (basic-pitch) dobijaju ulogu po osobinama | Radi uvijek, lokalno, i na mono snimcima | Mikser i dalje ima jednu gitaru; teško kad obje sviraju u istom registru |
| **2. Stereo** | Kad su gitare lijevo i desno, gitarska traka se dijeli po panorami na dvije audio trake | Pravo razdvajanje zvuka, lokalno, bez modela | Radi samo na dijelu pjesama (u batch2 je 4 od 12 gitarskih traka praktično mono; Libar je skoro sav u sredini) |
| **3. MVSep** | Gitarska traka ide MVSep servisu (model „Lead/Rhythm Guitar“), vraćaju se dvije trake | Jedini postojeći model za lead/ritam | Šalje se zvuk trećoj strani; nalog, ključ i moguća cijena; kvalitet nepoznat |

**Redoslijed po pjesmi:** stereo (ako je pjesma široka) → podjela nota; u sljedećoj fazi MVSep ide ispred oba. To je zadani izvor. Analiza računa sve izvore koje pjesma ima i sve ih sprema, pa admin u playeru prebacuje izvor odmah, bez nove analize (poređenje na sluh i oko je glavna ocjena). *Poziv graditelja (provjera speca): izvori se čuvaju svi, ne kao jedno podešavanje koje traži ponovnu analizu.*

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

## Format podataka
- `analysis.json`:
  - `lead` i `ritam`: liste nota `{s, e, p, c, str, fret, gp}` za zadani izvor (da player i stari kod rade jednostavno);
  - `gitare`: `{"zadano": "stereo" | "note" (kasnije i "mvsep"), "izvori": {"<izvor>": {"slojevi": [{"id", "naziv", "uloga", "traka", "notes"}]}}}`. Kod `note` izvora traka je `guitar` za oba sloja; kod `stereo` (i kasnije `mvsep`) svaki sloj ima svoju audio traku za mikser;
  - `nesigurno` dobija ključ `ritam`.
- **Stari `analysis.json`** (bez ključa `gitare`): `lead` tu znači sve note gitare. Player ga prikazuje kao „Lead gitara“ uz kratku napomenu „Stara analiza: obje gitare zajedno, analiziraj ponovo“, a sloj Ritam je prazan s istom porukom. *Poziv graditelja (provjera speca).*
- **Korisnička verzija:** njen Python nema basic-pitch, pa nema koraka „gitara“, ni nota gitare (`lead` i `ritam` prazni, bez `gitare`). Engine je isti i ništa posebno ne treba.
- Raspored na vratu: obje uloge kroz isti Viterbi kao danas, svaka posebno (ritam sa sklonošću nižim pozicijama, lead s `lead_pref`).
- `note_gitare.json`: jedna lista po audio traci gitare (`guitar`, ili dvije trake), da analiza ne mora ponovo zvati basic-pitch.

## Player
- **Slojevi:** Akordi, Vokal, Lead gitara, Ritam gitara, Bas, pa GP (referenca) samo u adminu. Boja Ritam gitare je nova, iz iste palete pojačala; prijedlog je prigušena zelena #9CCB7A (poziv graditelja, Elvis može promijeniti).
- **Mikser:** prati izabrani izvor. Kod `note` izvora jedna „Gitara“; kod `stereo` dva klizača s nazivima slojeva. Backing track utiša sve gitare.
- **Admin:** izbor izvora u playeru (Stereo / Note), prebacivanje odmah, s vratom, tabom i mikserom zajedno. Izbor se pamti po pjesmi lokalno. Izbor se prikazuje samo kad pjesma ima više od jednog izvora.
- Stari `analysis.json` bez `ritam` i dalje radi (sloj Ritam prazan s porukom).

## Mjerenje
- Uloge prema GP-u: udio GP nota (u dobrim taktovima) čija je najbliža naša nota (±50 ms, isti ton) dobila tačnu ulogu, po pjesmi i ukupno, za svaki izvor koji pjesma ima.
- Tabela u `docs/trening-modela/note-i-vrat.md`, uz Elvisove ocjene po pjesmi (prihvaćeno / ne valja i zašto).

## Šta ostaje graditelju
- Tačne osobine i težine podjele nota, broj niti i kazna promjene (podešava se prema GP-u, potvrđuje Elvis).
- Granica dva vrha panorame i oblik maske.
- Gdje tačno u kodu živi stereo korak (u `tools/razdvoji.py` ili poseban alat), da prati postojeći obrazac koraka posla.

## Redoslijed rada na grani
1. Task 9 iz postojećeg plana (mjera nota prema GP-u, granice prigušivanja), jer daje funkcije mjerenja koje ova dopuna koristi.
2. Podjela nota i slojevi Lead/Ritam u playeru.
3. Stereo.
4. Task 10 (dokumentacija, testovi, završni pregled), pa Elvis odlučuje o spajanju.

## Sljedeća faza: MVSep (samo admin)
Elvis 2026-12-10: MVSep ide u fazu odmah poslije ove. Dogovor do sada:
- **Izuzetak od pravila „zvuk nikad ne ide na server“:** samo Elvisov admin program, samo gitarska traka (`stems_model/guitar.wav`), samo na Elvisov klik po pjesmi. Nikad automatski, nikad u korisničkoj verziji. Upisuje se u `CLAUDE.md`.
- **Nalog i API ključ** pravi Elvis na mvsep.com. Ključ se čuva lokalno, van gita (npr. u podešavanjima admin programa na disku), nikad u logu.
- **Prije prvog slanja** Elvis provjeri MVSep uslove: koliko dugo čuvaju fajlove i cijenu. Graditelj provjeri u API-ju tačan `sep_type` za Lead/Rhythm i format izlaza.
- Rezultat: `stems_model/guitar_lead.wav` i `guitar_rhythm.wav`, uz zapis u `info.json` (izvor `mvsep`, `sep_type`, datum). Uloge su poznate iz servisa.
- Isti korak „gitara“ (`tools/note_gitare.py`) radi basic-pitch na svakoj od dvije trake.

- **Šta znamo (provjereno 2026-12-10):** mvsep.com/en/algorithms je katalog modela na njihovom serveru, ne težine za preuzimanje. Unos „MVSep Lead/Rhythm Guitar (lead-guitar, rhythm-guitar)“ se pojavio u pretrazi, ali ga u katalogu (stranice 1–3) nismo našli, a težine nisu objavljene. API: `POST https://www.mvsep.com/api/separation/create` (`api_token`, `sep_type` ili `preset_id`), lista tipova u API-ju; primjeri u `github.com/ZFTurbo/MVSep-API-Examples`.
- **Za fazu C:** otvoreni „MVSep Mega 53 Stems“ (ZFTurbo, release v1.0.21, BS-RoFormer) ima akustičnu (SDR 5,1) i električnu gitaru (SDR 8,2), ne lead/ritam; traži ≥ 16 GB grafičke memorije; licenca nije navedena.

## Kako je urađeno (2026-12-10, grana `faza11b-vrat`)

Mjere i tabele su u `docs/trening-modela/note-i-vrat.md`.

- **Podjela nota** (`engine/gitare.py`, `SplitParams`, svi parametri zadani):
  - Hvat od 3 ili više nota je ritam. Njegova najviša nota može biti lead kad je bar 5 polutonova iznad druge najviše.
  - Ostali događaji idu kroz Viterbi s dva stanja. Promjena uloge unutar fraze košta 3, a poslije pauze duže od 0,6 s četvrtinu toga.
  - Kad je lead nota manje od 5 %, sve note su ritam. Lead tada pokazuje poruku „Analiza nije našla lead gitaru u ovoj pjesmi.“, a ne grešku.
  - Prema GP ulogama (oznake Elvis potvrdio): lead je tačan u 52 %, ritam u 77 %, prosjek 64,7 %, a slijepa podjela daje 50 %. Tri probe parametara su ostale unutar šuma, pa zadane vrijednosti ostaju.
- **Stereo** (`tools/gitare_stereo.py`, `StereoParams`):
  - Meka maska oko granice između dva vrha panorame. Desna traka je ostatak (gitara minus lijeva), pa dvije trake zajedno daju tačno gitarsku traku.
  - Snimak je širok kad je korelacija ispod 0,6, panorama ima dva vrha razmaknuta bar 0,4 i svaka strana nosi bar 10 % energije. Prag je bio 15 %; Elvis ga je spustio na 0,1 zbog Parnog Valjka.
  - Kad snimak nije širok, stare `guitar_a.wav` i `guitar_b.wav` se brišu.
- **Izvor stereo:** uloga trake je većina uloga njenih nota u podjeli cijele gitare (par: isti ton, početak ±50 ms). Kad su obje trake iste uloge, nazivi nose stranu, npr. „Ritam gitara (lijevo)“.
- **Posao analize** (admin): koraci su razdvajanje, stereo, gitara, akordi. Stereo se radi samo kad se računaju i note gitare, a smije pasti kao i gitara. Korisnička verzija je ista kao prije.
- **Player:**
  - Ako zapamćeni izvor više ne postoji ili mu fale trake, uzima se zadani, a zatim prvi koji ima sve trake.
  - Stara analiza (`lead` bez `gitare`) dobija napomenu iznad vrata, a Ritam je prazan s istom porukom.
  - Mikser utiša gitarske trake drugog izvora, a Backing utiša sve gitare.
