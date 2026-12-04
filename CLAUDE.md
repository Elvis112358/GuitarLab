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

## Sljedeći korak
**Prvo dizajn.** Elvis želi sam osmisliti izgled i tok aplikacije prije daljeg kodiranja. Ne počinji velike izmjene koda dok dizajn nije dogovoren. Nakon dizajna, redom:
1. web aplikacija (FastAPI backend + frontend),
2. alati za vježbu (usporavanje, A–B petlja, transpozicija/kapodaster),
3. izvoz (Guitar Pro, MusicXML),
4. Demucs 6s + basic-pitch za pravu gitarsku traku (testirati lokalno, treba internet za modele).
