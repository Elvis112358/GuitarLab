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
- **Razdvajanje traka:** `engine/separate.py` prvo pokušava `demucs-onnx` (`htdemucs_6s`, ima gitaru i klavir). Ako to ne uspije, prelazi na `engine/separate_dsp.py`: obrada signala (HPSS, sredina/strane stereo slike, frekvencijski opsezi), bez neuronskog modela, pa je kvalitet grub.
- **Akordi:** chroma (CQT) + šabloni dur/mol/7 + bas korijen + Viterbi izglađivanje, sinhronizovano po udarcima (`engine/analyze.py`).
- **Melodija:** `librosa.pyin` na vokalnoj traci (monofono, djelimično).
- **Bas i pozicije na vratu:** `engine/fretboard.py`; izbor žice i praga s minimalnim pomjeranjem ruke (melodija oko 7. praga, bas u prvoj poziciji).
- **Prikaz:** `web/viewer.html`; čisti HTML/CSS/JS + canvas, bez frameworka. Podaci se ubacuju kao JSON preko `build_viewer.py`. Audio korisnik učitava sam kroz file input (pjesme se ne hostuju).

Testna pjesma: Sinan Sakić i Južni Vetar, „Još uvek seća me sve na tebe“ (1986). Rezultat: h-mol, oko 129 BPM, akordi Bm, F#, E/E7, B7/G u uvodu (hidžaz boja), D, A.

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
- **Vrat gitare prikazuje samo jedan sloj:** Akordi, Melodija ili Bas, nikad sve odjednom. Vrat se može sakriti.
- **Tab prati isti izbor** (akordi kao stupci brojeva, melodija ili bas). Prekidač je uvijek vidljiv, i kad je vrat sakriven.
- **Tekst pjesme:** traka ispod akorda, akordi iznad riječi na kojima se mijenjaju; može se sakriti. **Boji se riječ po riječ** (ne slog). Tekst unosi korisnik (zalijepi ili uveze `.lrc`). Aplikacija ne hostuje tekstove ni audio, jer su zaštićeni autorskim pravom.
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

**Odlučeno 2026-12-04: javno se dijele akordi s tekstom** po taktovima i dijelovima pjesme. **Audio (mp3/wav) se nikad ne šalje na server ni drugim korisnicima**: ima ga samo vlasnik lokalno, kod sebe. Kolaborator ili posjetilac koji želi slušati učita svoj snimak, a aplikacija ga poravna s pjesmom po taktovima. **Uslov prije javnog pokretanja:** tekstovi pjesama su zaštićeni autorskim pravom, pa javno prikazivanje traži licencu (npr. LyricFind, Musixmatch ili dogovor s izdavačem). Za pjesme koje licenca ne pokriva, javno idu samo akordi, a tekst ostaje privatan. Izmjene se vežu za taktove i dijelove, ne za sekunde, jer korisnici imaju različite verzije snimka. Usvojene izmjene su ujedno provjerene ispravke za alat za evaluaciju.

## Alat za evaluaciju (poslije dizajna)
Interni alat samo za razvoj, nije dio aplikacije. Elvis u playeru ispravlja akorde, taktove i note, a ispravke se spremaju kao referenca (`ground_truth/<pjesma>.json`). Skripta `eval.py` računa tačnost akorada, ritma i nota. Svaka iteracija modela mijenja jednu stvar (madmom, htdemucs_6s, basic-pitch, pravila za hvatove) i dobija tabelu prije/poslije i A/B player, a Elvis odlučuje da li je prihvata.

## Sljedeći korak
**Prvo dizajn.** Elvis želi sam osmisliti izgled i tok aplikacije prije daljeg kodiranja. Ne počinji velike izmjene koda dok dizajn nije dogovoren. Nakon dizajna, redom:
1. **aplikacija za računar** (odlučeno 2026-12-04): postojeći Python engine + web prikaz u prozoru (npr. Tauri ili pywebview). Sva analiza (razdvajanje traka, akordi, poravnanje teksta i tuđeg snimka) radi lokalno, jer audio nikad ne napušta računar. Server služi samo za naloge, akorde s tekstom, prijedloge, komentare i Zajednicu. Tablet i mobitel kasnije samo čitaju i sviraju već obrađene pjesme, uz korisnikov fajl. Analiza u pregledniku (ONNX/WebGPU) je moguća kasnije, nije u planu,
2. alati za vježbu (usporavanje, A–B petlja, transpozicija/kapodaster),
3. izvoz (Guitar Pro, MusicXML),
4. Demucs 6s + basic-pitch za pravu gitarsku traku (testirati lokalno, treba internet za modele).
