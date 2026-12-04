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

Ekrani: **Player**, **Fokus mod**, **Biblioteka**, **Izvoz u PDF**, **Uredi tekst**. Izgled: tamna podloga kao pojačalo (#1C272A), jedan narandžasti akcent (#F0A541) za melodiju, plava (#7DB7E8) za bas, Barlow Condensed za naslove, IBM Plex Sans za tekst.

Dogovorena pravila:
- **Vrat gitare prikazuje samo jedan sloj:** Akordi, Melodija ili Bas, nikad sve odjednom. Vrat se može sakriti.
- **Tab prati isti izbor** (akordi kao stupci brojeva, melodija ili bas). Prekidač je uvijek vidljiv, i kad je vrat sakriven.
- **Tekst pjesme:** traka ispod akorda, akordi iznad riječi na kojima se mijenjaju; može se sakriti. **Boji se riječ po riječ** (ne slog). Tekst unosi korisnik (zalijepi ili uveze `.lrc`). Aplikacija ne hostuje tekstove ni audio, jer su zaštićeni autorskim pravom.
- **Poravnanje teksta (forced alignment):** zadani tekst poravnati s izdvojenom vokalnom trakom, za svaku riječ početak i kraj (kandidati: `stable-ts`, WhisperX + wav2vec2 za hr/sr, uporediti na našim pjesmama). Akord ide iznad riječi koja se pjeva u trenutku promjene akorda. Nesigurne riječi (razvučeni slogovi, prateći vokali) se označe za provjeru. Ispravke: ekran **Uredi tekst**, kucanje razmaknice na početku stiha i povlačenje granica riječi.
- **Fokus mod:** pokretanjem pjesme (Sviraj) player prelazi u fokus mod. Ostaje samo:
  - traka koja teče, s akordima ili tonovima (melodija/bas) po izboru korisnika, uz veliki prikaz „sada / sljedeće“ i dobu u taktu,
  - plutajući tekst, s akordima iznad riječi,
  - pauza i stop. Pauza ostaje u fokusu, a stop vraća na puni player.
  Mikser, vrat gitare, tok pjesme i ostale kontrole su skriveni.
- **Drugi tonalitet:** u playeru se pjesma može isprobati u drugom tonalitetu (− / +). Ako se tonalitet razlikuje od originala, PDF izvoz nudi **samo akorde koji se koriste (s dijagramima) i tekst strofa s akordima iznad riječi**. Tab, taktovi instrumentalnih dijelova i ostalo važe samo za original.

Funkcije, odlučeno 2026-12-04:
- **Sada:** tekst s akordima, biblioteka pjesama (bez ponovne analize, napredak vježbe), izvoz u PDF pjesmaricu (akordi iznad teksta, dijagrami hvatova, opcioni tab, lakši hvatovi, kapodaster).
- **Kasnije:** sviranje uz ocjenu (mikrofon), štimer.
- **Prijedlozi iz reviewa, još neodlučeni:** metronom i odbrojavanje, postepeno ubrzavanje u petlji, lakši hvatovi i prijedlog kapodastera u playeru, tok pjesme spojen s trakom napretka, vrijeme u dobama umjesto sekundi, reprodukcija dolje, raspored za tablet, oznaka nesigurnih akorada.

### Korisnici, saradnja i zajednica (prva skica, dorađuje se)
Ekrani: **Prijedlog akorda** (kolaborator), **Prijedlozi na odobrenje** (vlasnik), **Zajednica**, **Tvoj snimak**.

**Tvoj snimak:** kolaborator i svaki drugi korisnik mora lokalno učitati svoj snimak pjesme da bi imao šta slušati. Aplikacija u snimku nađe taktove i dijelove, uporedi ih s pjesmom vlasnika i stavi akorde i tekst uz snimak, takt po takt. Stanja ekrana:
- prazno: učitaj snimak ili nastavi bez zvuka, uz metronom,
- poravnavanje,
- poravnato: trajanje, tempo, poravnati taktovi, pomak početka,
- druga verzija (npr. uživo): dijelovi koji se razlikuju su označeni; može se koristiti tamo gdje se poklapa ili učitati drugi snimak.

Uloge:
- **Vlasnik** mijenja akorde direktno i usvaja ili odbija prijedloge. Usvojeno odmah ulazi u pjesmu, a istorija izmjena omogućava vraćanje.
- **Kolaborator** predlaže akord po taktu, uz obrazloženje i slušanje, i glasa o tuđim prijedlozima.
- **Ostali prijavljeni** komentarišu dio pjesme, glasaju za komentare i za akorde pjesme, i prave kolekcije (privatne, javne ili zajedničke). Kolaborator može komentar pretvoriti u prijedlog.
- Kad dva prijedloga traže isti takt, vlasnik bira jedan od njih ili zadrži original.
- Najbolje ocijenjene pjesme su prve u Zajednici.

**Odlučeno 2026-12-04: javno se dijele akordi s tekstom** po taktovima i dijelovima pjesme. **Audio (mp3/wav) se nikad ne šalje na server ni drugim korisnicima**: ima ga samo vlasnik lokalno, kod sebe. Kolaborator ili posjetilac koji želi slušati učita svoj snimak, a aplikacija ga poravna s pjesmom po taktovima. **Uslov prije javnog pokretanja:** tekstovi pjesama su zaštićeni autorskim pravom, pa javno prikazivanje traži licencu (npr. LyricFind, Musixmatch ili dogovor s izdavačem). Za pjesme koje licenca ne pokriva, javno idu samo akordi, a tekst ostaje privatan. Izmjene se vežu za taktove i dijelove, ne za sekunde, jer korisnici imaju različite verzije snimka. Usvojene izmjene su ujedno provjerene ispravke za alat za evaluaciju.

## Alat za evaluaciju (poslije dizajna)
Interni alat samo za razvoj, nije dio aplikacije. Elvis u playeru ispravlja akorde, taktove i note, a ispravke se spremaju kao referenca (`ground_truth/<pjesma>.json`). Skripta `eval.py` računa tačnost akorada, ritma i nota. Svaka iteracija modela mijenja jednu stvar (madmom, htdemucs_6s, basic-pitch, pravila za hvatove) i dobija tabelu prije/poslije i A/B player, a Elvis odlučuje da li je prihvata.

## Sljedeći korak
**Prvo dizajn.** Elvis želi sam osmisliti izgled i tok aplikacije prije daljeg kodiranja. Ne počinji velike izmjene koda dok dizajn nije dogovoren. Nakon dizajna, redom:
1. web aplikacija (FastAPI backend + frontend),
2. alati za vježbu (usporavanje, A–B petlja, transpozicija/kapodaster),
3. izvoz (Guitar Pro, MusicXML),
4. Demucs 6s + basic-pitch za pravu gitarsku traku (testirati lokalno, treba internet za modele).
