# GuitarLab: kontekst za Claude Code

Komunikacija s vlasnikom (Elvis) ide na bosanskom/hrvatskom/srpskom.

## Šta je projekat
Softver za gitariste: učita se pjesma (mp3/wav), a aplikacija iz nje izvuče gitaru i bas kao zasebne trake, prepozna akorde, tonalitet i tempo, i prikaže:
- dijagrame akorada (trenutni + sljedeći),
- vrat gitare (standardno štimanje EADGBE, 0–15. prag) sa tonovima uživo: hvat akorda, tonovi akorda, melodija, bas, skala,
- tab koji teče uz muziku, s akordima iznad.

## Trenutno stanje (prototip)
Tehnologija:
- **Python 3** + `librosa`, `numpy`, `scipy`, `soundfile`; `ffmpeg` za konverziju audija.
- **Razdvajanje traka:** modelom preko `tools/razdvoji.py` (vidi Arhitektura); stari `engine/separate.py` prvo pokušava `demucs-onnx` (`htdemucs_6s`, ima gitaru i klavir). Ako to ne uspije, prelazi na `engine/separate_dsp.py`: obrada signala (HPSS, sredina/strane stereo slike, frekvencijski opsezi), bez neuronskog modela, pa je kvalitet grub.
- **Akordi:** chroma (CQT) + šabloni dur/mol/7 + bas korijen + Viterbi izglađivanje, sinhronizovano po udarcima (`engine/chords.py`).
- **Melodija:** `librosa.pyin` na vokalnoj traci (monofono, djelimično).
- **Bas i pozicije na vratu:** `engine/fretboard.py`; izbor žice i praga s minimalnim pomjeranjem ruke (melodija oko 7. praga, bas u prvoj poziciji).
- **Engine je paket** (faza 1, 2026-12-05): `python -m engine analyze|analyze-stems`, moduli `stems, beats, chords, key, notes, fretboard, pipeline`, svi parametri u `engine/config.py` (JSON preko `--config`, nepoznat ključ je greška). `eval.py` + `engine/evaluate.py` mjere tačnost prema `ground_truth/<pjesma>.json` (mir_eval: korijen, dur/mol, septakordi, taktovi; H = B). Testovi: `.venv\Scripts\python -m pytest` na Pythonu 3.11; `tests/fixtures/golden_synth.json` je izlaz starog prototipa na sintetičkoj pjesmi i čuva isto ponašanje.
- **Provjereni akordi** (faza 2, 2026-12-05): `training/<pjesma>/` (mp3 + `akordi.txt`; `akordi.txt` i `napomene.txt` s tekstom pjesme se commitaju (odlučeno 2026-12-05: tekst je javno dostupan), audio, izvorni PDF/docx i `.arhiva/` ne) → pregled u programu za računar `python -m desktop` (editor akorada, pogledi Precizno i Tekst; poravnanje `engine/align.py`, parser `engine/chart.py`, rute `desktop/review.py`) → `ground_truth/<pjesma>.json`. Pravila: oznake akorada dolaze samo iz teksta ili iz modela kad ih Elvis potvrdi u editoru (odlučeno 2026-12-09: kad je zalijepljen samo tekst, akorde predlaže model, `source: "model"`; akordi iz PDF/GP ostaju referenca), poravnanje mijenja samo vremena; dijelovi van teksta su `X` (ne mjere se), `N` samo iz `N.C.`; `reviewed: true` tek kad su svi označeni akordi potvrđeni; `eval.py` mjeri samo pregledane; u ground truth nikad ne ide tekst pjesme; `beat_grid` nije provjeren i ne mjeri se. **Solo dijelovi** (odlučeno 2026-12-05): dio bez pjevanja ima naziv `[Solo · <stari naziv>]` i nema stihova (stihovi klize u sljedeće dijelove); označava se duplim klikom na dio na traci, dužina povlačenjem ivice dijela; dupli klik na akord mijenja njegovu oznaku (upisuje se u `akordi.txt` u tonalitetu teksta); **transpozicija teksta** (odlučeno 2026-12-05): padajući meni „Tekst prema snimku“ (u tonovima, npr. Smak +1 ton, Dm → Em) važi samo za tekst i izvoz, traka i `ground_truth` ostaju u tonalitetu snimka; model (`engine/vocal.py`, `vocal` u config) samo predlaže „bez vokala?“. Oznake u `ground_truth` (`sections[].instrumental`) su podaci po kojima agent za trening uči i mjeri prepoznavanje sola: pravila koja usvajamo na pregledu postaju podaci za popravku modela.
- **Prikaz:** `web/viewer.html`; čisti HTML/CSS/JS + canvas, bez frameworka. Podaci se ubacuju kao JSON preko `build_viewer.py`. Audio korisnik učitava sam kroz file input (pjesme se ne hostuju).

Testna pjesma: Sinan Sakić i Južni Vetar, „Još uvek seća me sve na tebe“ (1986). **Odlučeno 2026-12-05: ona je stalna pjesma za mjerenje napretka i nikad ne ulazi u učenje** (agent uči na 10 pjesama u `training/`, a svaka iteracija se mjeri i na njoj). **Sinan se zasad ne potvrđuje** (Elvis, 2026-12-05): model treba sam što bolje odrediti njegove akorde; mjeri se samo na mjestima koja je Elvis potvrdio na uho (E dur), a `akordi.txt` je nacrt modela, ne referenca. Rezultat: h-mol, oko 129 BPM, akordi Bm, F#, E/E7, B7/G u uvodu (hidžaz boja), D, A.

## Planirani paketi (vidi README)
`demucs-onnx` (htdemucs_6s), `basic-pitch` (polifone note → MIDI, Python ≤ 3.11), `madmom` (beat/downbeat/akordi), `PyGuitarPro` (izvoz .gp5), `alphaTab` (prikaz taba na webu). Ciljna verzija Pythona je 3.11.

## Dizajn (u toku)
Dizajn se radi na Claude Design platnu „GuitarLab: dizajn playera“: https://claude.ai/artifact/GHKdCKYZfC1sGnsGAnpuuU
Elvis ocjenjuje u iteracijama. Prije izmjene platna pročitaj njegovo trenutno stanje, jer Elvis može mijenjati stvari ručno.

Ekrani: **Player**, **Player u drugom tonalitetu**, **Fokus mod**, **Biblioteka**, **Izvoz u PDF**, **Uredi tekst**, **Editor akorada**, **Prijava**, te **Mobitel** (biblioteka, player) i **Tablet** (player). Izgled (izmijenjeno 2026-12-05), natpisna ploča starog pojačala:
- **Boje:** podloga #121819 (tolex), paneli #1B2527, okviri #2F4044, tekst #F2EADB (krem), prigušeni tekst #A3AFAB. Jedan narandžasti akcent #FF8A3D (kontrolna lampica) za melodiju, cijan #4FC3D9 za bas, drvo vrata gitare #3A2318 (palisandar). Izvoz u PDF ostaje svijetao, za štampu.
- **Fontovi (Google Fonts):** Big Shoulders za naslove i nazive akorada, Instrument Sans za tekst, JetBrains Mono u editoru akorada.
- **Ikone:** Google Material Symbols Rounded. Dijagrami akorada, vrat gitare i tab se crtaju (SVG), nisu ikone.
- **Detalji:** naslovi sekcija mali, verzalom i razmaknuti, kao natpisi ispod potenciometara; logo „GUITARLAB“ verzalom, s narandžastom tačkom koja svijetli kao lampica.

Dogovorena pravila:
- **Vrat gitare prikazuje samo jedan sloj:** Akordi, Vokal, Lead gitara, Ritam gitara ili Bas (od faze 11 B; prije Melodija), nikad sve odjednom. Vrat se može sakriti. Boje: Vokal #FF8A3D, Lead gitara #E8C547, Ritam gitara #9CCB7A, Bas #4FC3D9.
- **Tab prati isti izbor** (akordi kao stupci brojeva, ili note izabranog sloja). Prekidač je uvijek vidljiv, i kad je vrat sakriven.
- **Tekst pjesme:** traka ispod akorda, akordi iznad riječi na kojima se mijenjaju; može se sakriti. **Boji se riječ po riječ** (ne slog). Tekst unosi korisnik (zalijepi ili uveze `.lrc`). Audio aplikacija ne hostuje.
- **Poravnanje teksta (forced alignment):** zadani tekst poravnati s izdvojenom vokalnom trakom, za svaku riječ početak i kraj (kandidati: `stable-ts`, WhisperX + wav2vec2 za hr/sr, uporediti na našim pjesmama). Akord ide iznad riječi koja se pjeva u trenutku promjene akorda. Nesigurne riječi (razvučeni slogovi, prateći vokali) se označe za provjeru. Ispravke: ekran **Uredi tekst**, kucanje razmaknice na početku stiha i povlačenje granica riječi.
- **Fokus mod** (izmijenjeno 2026-12-04): **Play svira u punom playeru**, pa se vrat gitare i tab vide uživo. Pored Play je posebno dugme **Fokus**, kojim korisnik bira fokus mod kad želi. U fokus modu ostaje samo:
  - traka koja teče, s akordima ili tonovima (melodija/bas) po izboru korisnika, uz veliki prikaz „sada / sljedeće“ i dobu u taktu,
  - plutajući tekst, s akordima iznad riječi,
  - pauza i stop. Pauza ostaje u fokusu, a stop vraća na puni player.
  Mikser, vrat gitare, tok pjesme i ostale kontrole su skriveni.
- **Drugi tonalitet:** u playeru se pjesma može isprobati u drugom tonalitetu (− / +). Ako se tonalitet razlikuje od originala, PDF izvoz nudi **samo akorde koji se koriste (s dijagramima) i tekst strofa s akordima iznad riječi**. Tab, taktovi instrumentalnih dijelova i ostalo važe samo za original. **Isto važi u playeru** (odlučeno 2026-12-04): u drugom tonalitetu vrat i tab rade samo u sloju Akordi (dijagrami i hvatovi u novom tonalitetu, zvuk pomjeren), a Melodija i Bas su sivi, uz natpis „samo u originalnom tonalitetu“. Transpozicija melodije i basa je moguća kasnije, nije u planu.
- **Navigacija** (odlučeno 2026-12-05): ista traka na svim ekranima osim Fokusa i Prijave: Moja biblioteka, Zajednica, Prijedlozi (s brojačem na čekanju), meni obavještenja (prijedlozi, komentari, završena analiza, glasovi) i avatar s menijem nalog / odjava.
- **Biblioteka:** kartice Moje, Kao kolaborator, Sačuvane iz Zajednice i Kolekcije. Uz svaku svoju pjesmu: „Objavi: privatno / javno“ i „Pozovi kolaboratora“.
- **Prijava / nalog:** jednostavan ekran (prijava, novi nalog). Nalog treba samo za Zajednicu i saradnju; vježbanje i analiza rade i bez naloga.
- **Oznaka nesigurnih akorada** (odlučeno 2026-12-05): kad analiza nije sigurna, akord dobija isprekidani okvir i „?“ na kartici akorda, iznad teksta i u tabu, uz objašnjenje i link „Provjeri ih u editoru“. Neutralna boja, ne narandžasta ni cijan. Na tabletu i mobitelu oznaka samo upozorava, ispravlja se na računaru. U editoru (Uređivanje) panel „Nesigurni akordi“ nabraja mjesta (npr. E ili E7) s Poslušaj / Potvrdi / Sljedeći; potvrđen akord gubi oznaku, a ispravka ide u referencu za alat za evaluaciju.
- **Tablet i mobitel** (odlučeno 2026-12-05): samo čitaju i sviraju već obrađene pjesme, uz korisnikov snimak na tom uređaju. Mobitel: biblioteka (stanja: snimak spreman / izaberi snimak s uređaja / analiza u toku na računaru) i player (veliki trenutni akord s hvatom, dva sljedeća, tekst s akordima, reprodukcija dolje: 5 s nazad/naprijed, brzina, A–B), bez vrata i taba. Tablet vodoravno: akordi s hvatovima, tekst, vrat gitare s izborom sloja, reprodukcija dolje i dugme Fokus. Bez miksera, uređivanja i izvoza.

Funkcije, odlučeno 2026-12-04:
- **Sada:** tekst s akordima, biblioteka pjesama (bez ponovne analize, napredak vježbe), izvoz u PDF pjesmaricu (akordi iznad teksta, dijagrami hvatova, opcioni tab, lakši hvatovi, kapodaster).
- **Kasnije:** sviranje uz ocjenu (mikrofon), štimer.
- **Prijedlozi iz reviewa, još neodlučeni:** metronom i odbrojavanje, postepeno ubrzavanje u petlji, lakši hvatovi i prijedlog kapodastera u playeru, tok pjesme spojen s trakom napretka, vrijeme u dobama umjesto sekundi, reprodukcija dolje.

### Korisnici, saradnja i zajednica (prva skica, dorađuje se)
Ekrani: **Editor akorada**, **Zajednica**, **Tvoj snimak**.

**Editor akorada** (odlučeno 2026-12-05, zamijenio ekrane Prijedlog akorda i Prijedlozi na odobrenje): jedan tekst editor, red akorda iznad reda teksta, `[Dio]` za naziv dijela i `| Bm | F# |` za instrumental takt po takt. Tri načina rada:
- **Uređivanje** (vlasnik): kuca akorde direktno i sprema; stara verzija ostaje u istoriji.
- **Predlaganje** (kolaborator): kuca isto, ali svaka izmjena postaje prijedlog (precrtan stari akord, novi istaknut), uz obrazloženje i listu svojih prijedloga sa statusom.
- **Pregled prijedloga** (vlasnik): prijedlozi stoje u tekstu gdje se odnose, usvaja ili odbija na licu mjesta; kad dva prijedloga traže isti takt, bira jedan ili zadrži original. Sa strane su kolaboratori, „Pozovi kolaboratora“ i istorija izmjena s „Vrati raniju verziju“.
Pogled **Precizno** je mreža taktova kao drugi pogled na isti sadržaj. U playeru vlasnik ulazi preko dugmeta „Uredi akorde“.

**Tvoj snimak:** kolaborator i svaki drugi korisnik mora lokalno učitati svoj snimak pjesme da bi imao šta slušati. Aplikacija u snimku nađe taktove i dijelove, uporedi ih s pjesmom vlasnika i stavi akorde i tekst uz snimak, takt po takt. Stanja ekrana:
- prazno: učitaj snimak ili nastavi bez zvuka, uz metronom,
- poravnavanje,
- poravnato: trajanje, tempo, poravnati taktovi, pomak početka,
- druga verzija (npr. uživo): dijelovi koji se razlikuju su označeni; može se koristiti tamo gdje se poklapa ili učitati drugi snimak.

Uloge:
- **Vlasnik** mijenja akorde direktno i usvaja ili odbija prijedloge. Usvojeno odmah ulazi u pjesmu, a istorija izmjena omogućava vraćanje.
- **Kolaborator** predlaže akord po taktu, uz obrazloženje i slušanje. **Kolaboratori ne glasaju o prijedlozima** (odlučeno 2026-12-04): o prijedlogu odlučuje samo vlasnik.
- **Ostali prijavljeni** komentarišu dio pjesme, glasaju za komentare i za akorde pjesme, i prave kolekcije (privatne, javne ili zajedničke). Kolaborator može komentar pretvoriti u prijedlog. **Glasanje služi samo Zajednici**: glasovi za akorde pjesme prave top listu akorda.
- Kad dva prijedloga traže isti takt, vlasnik bira jedan od njih ili zadrži original.
- Najbolje ocijenjene pjesme su prve u Zajednici.
- **Više verzija iste pjesme** (odlučeno 2026-12-04): ako više vlasnika obradi istu pjesmu, Zajednica prikazuje **jednu karticu po pjesmi**, a unutra su verzije poredane po glasovima. Pjesma se rangira po najbolje ocijenjenoj verziji. Otvara se najbolja verzija, a „još N verzija“ vodi do ostalih. Ista pjesma se prepoznaje po nazivu i izvođaču, a vlasnik to potvrđuje pri objavi. Svaka verzija zadržava svog vlasnika i kolaboratore.

**Odlučeno 2026-12-04: javno se dijele akordi s tekstom** po taktovima i dijelovima pjesme. **Audio (mp3/wav) se nikad ne šalje na server ni drugim korisnicima**: ima ga samo vlasnik lokalno, kod sebe. Kolaborator ili posjetilac koji želi slušati učita svoj snimak, a aplikacija ga poravna s pjesmom po taktovima. **Tekst ide javno bez licence** (odlučeno 2026-12-05, Elvis): rizik zahtjeva izdavača za uklanjanje je poznat, rješava se ako se neko požali. Izmjene se vežu za taktove i dijelove, ne za sekunde, jer korisnici imaju različite verzije snimka. Usvojene izmjene su ujedno provjerene ispravke za alat za evaluaciju.

## Alat za evaluaciju (poslije dizajna)
Interni alat samo za razvoj, nije dio aplikacije. Elvis u playeru ispravlja akorde, taktove i note, a ispravke se spremaju kao referenca (`ground_truth/<pjesma>.json`). Skripta `eval.py` računa tačnost akorada, ritma i nota. Svaka iteracija modela mijenja jednu stvar (madmom, htdemucs_6s, basic-pitch, pravila za hvatove) i dobija tabelu prije/poslije i A/B player, a Elvis odlučuje da li je prihvata.

## Arhitektura (odlučeno 2026-12-05, Elvis potvrdio isti dan nakon revizije)
Detaljan plan: `docs/plan-backend-desktop-trening.md` (sekcija 0 ima izmjenu).
- **Web aplikacija (hostana, za sve):** čitanje akorada s tekstom, Zajednica, prijedlozi, mobitel i tablet, sviranje uz svoj snimak. Google prijava. Analizu iz mp3 radi **samo uz instaliran program**: web stranica razgovara s programom na korisnikovom računaru (127.0.0.1), a bez njega ponudi preuzimanje (opcija „a“, Elvis 2026-12-05). Lakša analiza u pregledniku (TypeScript) je možda kasnije, nije u planu.
- **GuitarLab za računar (instalacija, opcionalna za korisnike):** korisnik učita mp3, program razdvoji trake, prepozna akorde, takt i tonalitet. Trake se čuvaju na disku (biblioteka), pa su karaoke (bez vokala) i backing track (bez gitare) odmah tu pri ponovnom otvaranju. Engine je **Python**, isti kao za trening; nema prepisivanja u TypeScript. Zvuk i trake nikad ne idu na server.
- **Elvisova admin verzija je isti program** s dodatnim dijelom: pregled i potvrda pjesama (spisak svih pjesama, bez servera po pjesmi), trening i poređenje verzija modela, odobravanje ispravki korisnika povučenih sa servera.
- **Model se ažurira odvojeno od programa:** težine i verzija engine parametara se objavljuju u `models/manifest.json` (verzija, URL, sha256) na **GitHub Releases** (odlučeno 2026-12-06, Elvis): izdanje `kanal` drži `manifest.json` i `program.json` (stalni URL-ovi, fajlovi se zamjenjuju pri objavi), izdanja `modeli-<verzija>` težine, a `v<verzija>` instalacije. Repozitorij s izdanjima mora biti javan (fajlovi privatnog se ne mogu preuzeti bez prijave), pa izdanja idu u poseban javni repozitorij ako kod ostaje privatan; program sam skine zadnji usvojeni model. Program se ažurira samo kad se mijenja kod.
- **Razdvajanje traka** (Elvis 2026-12-05): `htdemucs_6s` za cijelu pjesmu; ako je gitara glavni instrument (udio energije Demucs gitare ≥ 10 %, prag doraditi), gitaru daje **becruily MelBand-RoFormer guitar** (45 MB), a Demucs razdvaja ostatak (`tools/razdvoji.py`, trake u `work/<pjesma>/stems_model/`). becruily nema licencu: koristi se odmah kod Elvisa i za trening, korisnicima tek uz dozvolu autora (inače Demucs gitara).
- **Frontend:** Svelte + TypeScript + Vite, isti kod za web aplikaciju i program za računar.
- **Server:** FastAPI + Postgres (Alembic). **Hosting** (odlučeno 2026-12-06, Elvis prihvatio preporuku): server i Postgres na **Railwayu** (`Dockerfile` u korijenu), web na **Cloudflare Pages**, AWS tek ako zatreba; uputstvo `docs/hosting.md`. Nalozi, rezultati analize korisnika (akordi i vremena, ne audio), akordi s tekstom (revizije), `beat_map`, prijedlozi, kolaboratori, komentari, glasovi, kolekcije, obavještenja i podaci za trening. Ne prima audio i ne pokreće model.
- **Prijava:** Google (web OAuth). Server provjerava Google ID token i izdaje svoj JWT. Rezultati analize se čuvaju na nalogu (vide se na mobitelu i drugom računaru); bez prijave ostaju samo u pregledniku.
- **Ispravke korisnika su podaci za trening** (odlučeno 2026-12-05): kad korisnik ispravi akorde ili vremena, na server ide verzija s akordima, vremenima i „otiskom“ zvuka (chroma 12 brojeva + bas po okviru; iz njega se pjesma ne može vratiti), uz verziju modela koja je dala prvi prijedlog. Jedna pjesma može imati više verzija na pregledu. Sve sa servera je samo potencijalna referenca: u `ground_truth` ulazi tek kad je Elvis pregleda i potvrdi u admin programu. **TRUSTED** (izmijenjeno 2026-12-06, Elvis) zasad služi samo za poredak u listi „Iz zajednice“; kad bude dovoljno TRUSTED korisnika, možda se njihove potvrde uzimaju automatski. TRUSTED status daje Elvis. Tok i pravila: `docs/superpowers/specs/2026-12-06-zajednica-trening-sync-design.md`. Korisnik u uslovima pristaje na korištenje ispravki za trening i može to isključiti u postavkama. Otisak služi za učenje modela za akorde (ne za razdvajanje traka) i nosi verziju načina računanja.
- **YouTube link** (odlučeno 2026-12-05, Elvis): uz verziju se čuva YouTube link snimka, da se zna koja je tačno verzija. Aplikacija ne preuzima zvuk s YouTubea i **ne preporučuje konvertere** (pravni rizik i štetni sajtovi): ostaje neutralno „Učitaj svoj snimak“ (prevuci ili izaberi mp3/wav), a otisak zvuka pokaže odgovara li verziji. Mogućnost za kasnije: zvanični ugrađeni YouTube player za sviranje uz akorde bez fajla (bez analize, jer se zvuk iz njega ne može čitati).
- **Agent za trening** (samo kod Elvisa): 10 pjesama + provjereni akordi s tekstom (format editora) → poravnanje u `ground_truth/` → agent sam podešava parametre (Optuna) i fino uči mali model za akorde (transpozicija u 12 tonaliteta), mjereno uvijek na neviđenoj pjesmi (uči na 9, mjeri na 10.). Na kraju tabela prije/poslije i A/B player; Elvis prihvata ili odbija. Kod agent mijenja samo uz Elvisovo odobrenje.
- **Guitar Pro kao drugi izvor** (odlučeno 2026-12-05): Elvisova lokalna zbirka GP fajlova (mješano .gp3–5 i novije) koristi se samo interno za učenje i mjerenje, ne objavljuje se i ne dijeli; bez masovnog preuzimanja sa sajtova; prije komercijalne upotrebe modela provjeriti licencu. GP se poravna s mp3 DTW-om i puni isti `ground_truth` (akordi, taktovi, note sa žicom i pragom, `source`). Agent uči na oba izvora.

## Model: kad se mijenja (odlučeno 2026-12-05, izmijenjeno isti dan)
Cilj je dobro prepoznavanje akorada **bez** teksta i GP-a (`recognize_chords`); tekst i GP služe samo za referencu. Izmjena koja na pjesmama s referencom popravlja prepoznavanje usvaja se kao nova verzija modela: pun skup parametara u `engine/verzije/vN.json`, zadnja je podrazumijevana (`AnalysisConfig()`). Stare verzije se nikad ne brišu: `python -m tools.uporedi_verzije v1 v2` poredi verzije na pjesmama iz `ground_truth/`, a `--config engine/verzije/v1.json` vraća staru. Kad sve pjesme budu potvrđene, model se podešava na svima zajedno. Šta je pregled svake pjesme otkrio o greškama (uz tabele eksperimenata) bilježi se u `docs/trening-modela/` (`pjesme/<pjesma>.md` po pjesmi, a u `README.md` zbirni pregled i otvorene hipoteze).

## Sljedeći korak
Dizajn je gotov (prva verzija). Redom, svaka faza s vlastitim detaljnim planom prije kodiranja:
1. engine kao Python paket s konfiguracijom parametara + `eval.py`,
2. format `akordi.txt`, parser i poravnanje u `ground_truth` (Elvis daje 10 pjesama),
3. agent za trening (prvo Optuna, onda fino učenje),
4. program za računar, Elvisova admin verzija: biblioteka svih pjesama, pregled, razdvajanje traka, akordi, mikser (karaoke, backing track); zamjenjuje servere po pjesmi (prva verzija urađena 2026-12-05: `python -m desktop`, frontend u `app/`),
5. korisnička verzija istog programa: instalacija, ažuriranje programa, preuzimanje modela po manifestu (prva verzija urađena 2026-12-06 na grani `faza5-korisnicka`: `python -m desktop --korisnik`, `desktop/modeli.py`, `desktop/azuriranje.py`, `tools/paket.py` + Inno Setup, `tools/objavi_modele.py`; hosting i LGPL ffmpeg čekaju Elvisa),
6. server i web aplikacija: Google prijava, verzije i revizije, sinhronizacija, web koristi program kad je instaliran; pa prijedlozi, komentari, glasovi, kolekcije, obavještenja (6a server urađen 2026-12-06 na grani `faza6-server`: `server/`, `python -m server`, Alembic; spec `docs/superpowers/specs/2026-12-06-faza6-server-web-design.md`; 6b program ↔ server urađen isti dan: nalog preko web stranice, objava verzije iz playera, `desktop/oblak.py`, `desktop/objava.py`; 6c web urađen isti dan: `app/web/` + `app/src/web/`, `npm run dev:web` / `build:web`, Zajednica, verzija s prijedlozima i glasom, moje verzije, prijedlozi, obavještenja, Google prijava, povezivanje programa; čekaju hosting servera i weba i Google client ID),
6d. sinhronizacija zajednice i treninga (urađeno 2026-12-06 na grani `zajednica-sync`; spec `docs/superpowers/specs/2026-12-06-zajednica-trening-sync-design.md`): YouTube link obavezan i provjeren (oEmbed), admin izvoz `/api/admin/izvoz`, web stranica Nalog s prekidačem za trening, u programu „Objavi potvrđene“ (bez Sinana), ekran „Iz zajednice“ (povuci, uvezi u `training/` s `izvor.json`, odbaci) i prijedlozi zajednice po taktu u editoru,
7. vrat gitare, tab i fokus mod u playeru (urađeno 2026-12-06 na grani `faza7-vrat-fokus`; odlučeno 2026-12-06; faza 4 ih je odgodila, a nijedna kasnija faza nije preuzela): sva tri sloja (Akordi, Melodija, Bas) iz `analysis.json`, tab koji teče, Fokus s dobom u taktu; spec `docs/superpowers/specs/2026-12-06-faza7-vrat-tab-fokus-design.md`. Drugi tonalitet, kapodaster i PDF izvoz još nemaju fazu,
8. Tvoj snimak (beat_map + DTW).
9. **Sve što je dizajnirano ili planirano, a nije implementirano** (skupljeno 2026-12-09, da se ne zaboravi; svaka stavka dobija vlastiti plan prije kodiranja, a redoslijed odlučuje Elvis). Faze 3 (agent za trening) i 8 (Tvoj snimak) ostaju otvorene i nisu dio ove liste.
   - **Objava programa:** prvo izdanje na GitHub Releases (`kanal`, `modeli-<verzija>`, `v<verzija>`; zasad nema nijednog) i odluka o ffmpeg licenci (LGPL build).
   - **Drugi tonalitet (− / +) i kapodaster u playeru**, s pravilom „Melodija i Bas samo u originalnom tonalitetu“.
   - **Izvoz u PDF pjesmaricu:** akordi iznad teksta, dijagrami hvatova, opcioni tab, lakši hvatovi, kapodaster; u drugom tonalitetu samo akordi i tekst.
   - **Web: kolekcije i komentari** (server ih već ima: `/collections`, `/comments`; web ekrana nema), komentar → prijedlog.
   - **Mobitel i tablet player** po odluci od 2026-12-05 (web trenutno nema zvuk ni player).
   - **Uredi tekst:** uvoz `.lrc`, kucanje uz pjesmu, povlačenje granica riječi, poravnanje teksta s vokalom riječ po riječ (`stable-ts` / WhisperX), bojenje teksta riječ po riječ u playeru i Fokusu.
   - **Oznaka nesigurnih akorada** u playeru (isprekidani okvir i „?“) i panel „Nesigurni akordi“ u editoru (Poslušaj / Potvrdi / Sljedeći).
   - **Sitnice iz faze 7:** dim/aug/sus2/sus4/6 u `QUALITIES`; `desktop/player.py` `_notes` da jedna loša nota ne ruši player; sortiranje nota po `s`; LayerSwitch 44 px; puni player se ne crta ispod Fokusa; poruka za prazan sloj uz sakriven vrat; boje Fokusa i „bas ton“ iz teme.
   - **Takt 3/4 i 6/8** (brojač doba pretpostavlja 4/4); prva doba iz modela (madmom downbeat).
   - **Melodija i bas kao Guitar Pro:** GP referenca (DTW), mjera nota u `eval.py`, basic-pitch, učenje žice i praga, sigurnost po noti, notni prikaz (alphaTab); plan u `docs/trening-modela/README.md`.
   - **Izvoz u Guitar Pro (.gp5) i MusicXML.**
   - **Alati za vježbu, neodlučeni:** metronom i odbrojavanje, postepeno ubrzavanje u petlji, lakši hvatovi i prijedlog kapodastera, vrijeme u dobama.
   - **Trening podaci:** potvrditi preostalih 8 pjesama u `training/` i batch2 (12 GP nacrta), dorađen tajming Smaka; mjera vremena poravnanja u `eval.py`.
   - **Web: redizajn postojećih ekrana** (Elvis, kasnije: prvo razmisliti kako web treba raditi).
   - **Kasnije:** sviranje uz ocjenu (mikrofon), štimer, zvanični ugrađeni YouTube player, analiza u pregledniku.
10. **Dva programa kao .exe** (odlučeno 2026-12-09; plan `C:\Users\Elvis\.claude\plans\zelim-sljedecu-situaciju-1-bubbly-moore-of-c5fbdfaa-08a9-4845-8deb-af6fae9ff88b.md`; urađeno 2026-12-09 na grani `faza10-dva-programa`: `desktop/prozor.py`, `desktop/logovi.py`, `desktop/kod.py`, `desktop/frontend.py`, `tools/verzija.py`, `tools/ikone.py`, `tools/paket.py --admin`, `tools/objavi_program.py`; spec `docs/superpowers/specs/2026-12-09-faza10-dva-programa-design.md`; prva javna objava čeka Elvisa i LGPL ffmpeg):
   - **Oba rade istovremeno:** korisnički na portu 47800, admin na 47801, svaki u vlastitom prozoru (pywebview / WebView2), bez konzole, s vlastitom instalacijom i ikonom.
   - **Admin („GuitarLab Admin“)** je instalirani pokretač za repo: pokreće kod i `.venv` iz `C:\Code\GuitarLab`, pa uvijek ima najnoviji kod; pri startu provjeri GitHub i ponudi „Povuci najnoviji kod“ (`git pull --ff-only`, samo kad je repo čist i na `main`). **Kasnije** (Elvis 2026-12-09): kad admin verzija bude stabilna, i ona postaje samostalna instalacija (bez repoa), a ostaje samo fino podešavanje modela.
   - **Korisnički („GuitarLab“)** je nezavisna instalacija (vlastiti Python i kod), na kraju se skida s weba („Preuzmi program“ → GitHub Releases), kao kod svakog korisnika. Nova verzija se instalira preko stare (isti AppId), a program sam javlja novu verziju (`program.json`). Dok se razvija, testne instalacije se grade lokalno; svaku javnu objavu Elvis odobrava.
   - **Verzije:** jedan izvor (`desktop/__version__`), `python -m tools.verzija patch|minor` i `desktop/izmjene.json` (šta je novo); u programu „O programu“ s verzijom i izmjenama (admin i git commit). Prva nova verzija 0.2.0.
11. **Admin ekrani Projekt i Trening** (odlučeno 2026-12-09):
   - **Projekt** (samo pregled, bez uređivanja): faze i stavke sa stanjem iz `docs/projekt.json` (Claude ga ažurira na kraju svake faze) i dijagrami arhitekture i tokova (`docs/dijagrami/*.mmd`, Mermaid, crtaju se u programu bez interneta).
   - **Trening:** pjesme iz `training/` sa stanjem potvrde, tabela verzija modela × pjesme (logika iz `tools/uporedi_verzije.py`), poređenje dvije verzije i postavljanje podrazumijevane; tu se kasnije uključuje agent za trening (faza 3).
   - **Web** (iste odluke): prve nove funkcije su kolekcije i komentari (faza 9), a redizajn weba Elvis odlučuje kasnije.
12. **Tekst, slojevi vrata i više traka** (odlučeno 2026-12-09, redom A → B → C; plan `C:\Users\Elvis\.claude\plans\sad-kad-imas-kontekst-breezy-wren-of-75623af3-b436-4fe1-a3c9-88da160ee708.md`; svaka faza dobija spec i Elvisovu potvrdu prije kodiranja):
   - **A. Tekst bez akorada** (spec `docs/superpowers/specs/2026-12-09-faza11-tekst-bez-akorada-design.md`): Elvis zalijepi samo tekst; poravnanje riječi s vokalom (stable-ts, rezerva WhisperX + CLASSLA), akordi iz modela iznad riječi koja se pjeva pri promjeni, instrumentali kao `| A | D |`; izlaz je obični `akordi.txt` i postojeći editor. Prvo samo admin program. Urađeno 2026-12-09 na grani `faza11-tekst`:
     - alati `tools/tekst_pjesme.py`, `tools/poravnaj_tekst.py` (radi u `.venv-tekst`, Whisper `medium`, bez VAD-a i bez pomaka, kako je Elvis izabrao na sluh) i `tools/tekst_akordi.py`;
     - u programu: „Zalijepi tekst“ u biblioteci, pa „Pripremi pregled“ s koracima trake → vremena riječi → priprema;
     - tekst se čuva u `tekst.txt`, kandidat ima `source: "model"`;
     - nalazi su u `docs/trening-modela/tekst-poravnanje.md`.
   - **B. Vrat: slojevi Vokal i Lead gitara umjesto Melodije** (dva odvojena sloja; Bas i Akordi ostaju). Lead gitara kroz cijelu pjesmu, polifono (basic-pitch na gitarskoj traci), nesigurne note prigušene. Raspored na vratu po mjeri ruke: Viterbi preko položaja ruke (pomak, raspon prstiju, istovremene note na različitim žicama), mjereno prema Elvisovim GP fajlovima. Spec `docs/superpowers/specs/2026-12-09-faza11b-vokal-lead-vrat-design.md`, plan `docs/superpowers/plans/2026-12-09-faza11b-vokal-lead-vrat.md`, grana `faza11b-vrat`. Odlučeno 2026-12-09 (Elvis):
     - poravnanje GP-a sa snimkom (chroma DTW, kvalitet po taktu) ulazi u ovu fazu;
     - basic-pitch radi bez TensorFlowa (ONNX u `.venv-sep`); rezerva je puni TensorFlow samo za admin;
     - poravnate GP note ostaju u `work/` i nikad ne idu u git.
     - **Dvije gitare** (dopuna 2026-12-10, spec `docs/superpowers/specs/2026-12-10-faza11b-dvije-gitare-design.md`): Lead i Ritam gitara kao zasebni slojevi. Izvor „note“ dijeli note jedne gitarske trake (`engine/gitare.py`), izvor „stereo“ dijeli gitaru po panorami na lijevu i desnu traku (`tools/gitare_stereo.py`, samo kad je snimak širok). Samo admin bira izvor u playeru; mikser prati izvor. Korisnička verzija se ne mijenja. Uloge GP traka (ritam/lead) u `docs/trening-modela/gp-trake.json` služe mjeri `python -m tools.mjeri_note --uloge`.
   - **C. Više traka:** glavni i prateći vokal, bolji klavir/klavijature (BS-RoFormer SW), akustična i električna gitara (prvo proba s mjerenjem). Lead i ritam gitara nemaju javni model (lokalna podjela nota i stereo su u fazi B, MVSep je sljedeća faza; vlastiti model je ideja za kasnije, `docs/trening-modela/README.md`).
   - Model v4.1 (bas glasa i za kvintu akorda) Elvis je odbio 2026-12-09; v4 ostaje (`docs/trening-modela/README.md`).

**Nove funkcije programa za računar (za kasnije, Elvis 2026-12-09):**
- **Teorijska analiza i improvizacija.** Analiza pjesme: tonalitet po dijelovima, funkcije akorada, skale za soliranje po dijelu (npr. h-mol pentatonika, harmonijski mol za hidžaz boju). Vrat gitare prikazuje skalu i tonove akorda po pozicijama (CAGED/boksovi). Simulacija improvizacije: animirana fraza na vratu uz backing track (bez gitare), pa korisnik svira za njom. Cilj: gitarista savlada pjesmu u potpunosti i improvizuje u backing track modu. Gradi na `engine/key.py`, `engine/chords.py`, slojevima vrata (`app/src/lib/player/layers.ts`, nov sloj „Skala“) i backing tracku iz miksera.
- **Ton gitare kao na snimku.** Izdvojiti solo gitaru (becruily/Demucs) i procijeniti njen ton (pojačalo, distorzija, EQ, reverb/delay). Korisnik uključi gitaru u zvučnu karticu (npr. Focusrite) i u stvarnom vremenu dobija taj ton, pa svira uz backing track. Za istraživanje: obrada u stvarnom vremenu s malim kašnjenjem (ASIO/WASAPI exclusive, ispod ~10 ms) traži nativni dio (C++/Rust ili JUCE), ne Python; procjena tona bez čistog (DI) signala je „slijepa“ (najbliži model pojačala iz biblioteke, npr. Neural Amp Modeler, i EQ prema spektru izdvojene gitare); provjeriti licence modela pojačala.

**Web ideja (Elvis odlučuje kasnije, 2026-12-09):** korisnik pusti pjesmu na YouTubeu ili Spotifyju, a web preko mikrofona sluša i usklađuje traku akorada s pjesmom koja svira. Teški model u pregledniku tu ne treba: za objavljenu verziju server već čuva otisak zvuka (chroma + bas) i `beat_map`, pa je dovoljno chroma iz mikrofona (Web Audio) uporediti s otiskom (DTW / cross-korelacija) i naći poziciju i tempo. Redizajn postojećih web ekrana ide prije ovoga.

Kasnije: alati za vježbu, izvoz (Guitar Pro, MusicXML), Demucs 6s + basic-pitch za pravu gitarsku traku. Tablet i mobitel samo čitaju i sviraju već obrađene pjesme (rezultati s naloga); analiza radi u programu na računaru.
