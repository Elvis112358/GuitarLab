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

Ekrani: **Player**, **Biblioteka**, **Izvoz u PDF**. Izgled: tamna podloga kao pojačalo (#1C272A), jedan narandžasti akcent (#F0A541) za melodiju, plava (#7DB7E8) za bas, Barlow Condensed za naslove, IBM Plex Sans za tekst.

Dogovorena pravila:
- **Vrat gitare prikazuje samo jedan sloj:** Akordi, Melodija ili Bas, nikad sve odjednom. Vrat se može sakriti.
- **Tab prati isti izbor** (akordi kao stupci brojeva, melodija ili bas). Prekidač je uvijek vidljiv, i kad je vrat sakriven.
- **Tekst pjesme:** traka ispod akorda, akordi iznad riječi na kojima se mijenjaju, otpjevane riječi istaknute; može se sakriti. Tekst unosi korisnik (zalijepi), a mi ga vremenski poravnamo s vokalom (Whisper). Aplikacija ne hostuje tekstove ni audio, jer su zaštićeni autorskim pravom.

Funkcije, odlučeno 2026-12-04:
- **Sada:** tekst s akordima, biblioteka pjesama (bez ponovne analize, napredak vježbe), izvoz u PDF pjesmaricu (akordi iznad teksta, dijagrami hvatova, opcioni tab, lakši hvatovi, kapodaster).
- **Kasnije:** sviranje uz ocjenu (mikrofon), štimer.
- **Prijedlozi iz reviewa, još neodlučeni:** metronom i odbrojavanje, postepeno ubrzavanje u petlji, lakši hvatovi i prijedlog kapodastera u playeru, tok pjesme spojen s trakom napretka, vrijeme u dobama umjesto sekundi, reprodukcija dolje, raspored za tablet, oznaka nesigurnih akorada.

## Alat za evaluaciju (poslije dizajna)
Interni alat samo za razvoj, nije dio aplikacije. Elvis u playeru ispravlja akorde, taktove i note, a ispravke se spremaju kao referenca (`ground_truth/<pjesma>.json`). Skripta `eval.py` računa tačnost akorada, ritma i nota. Svaka iteracija modela mijenja jednu stvar (madmom, htdemucs_6s, basic-pitch, pravila za hvatove) i dobija tabelu prije/poslije i A/B player, a Elvis odlučuje da li je prihvata.

## Sljedeći korak
**Prvo dizajn.** Elvis želi sam osmisliti izgled i tok aplikacije prije daljeg kodiranja. Ne počinji velike izmjene koda dok dizajn nije dogovoren. Nakon dizajna, redom:
1. web aplikacija (FastAPI backend + frontend),
2. alati za vježbu (usporavanje, A–B petlja, transpozicija/kapodaster),
3. izvoz (Guitar Pro, MusicXML),
4. Demucs 6s + basic-pitch za pravu gitarsku traku (testirati lokalno, treba internet za modele).
