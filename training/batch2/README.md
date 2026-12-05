# Batch 2

Nove pjesme za učenje i mjerenje (2026-12-05).

Elvis ovdje ubacuje Guitar Pro fajlove (.gp3/.gp4/.gp5/.gpx), a mp3 naknadno. Claude za svaku pjesmu pravi folder `training/batch2/<Izvođač - Naziv>/` (`pjesma.gpX`, `audio.mp3`, `akordi.txt`, `napomene.txt`) i nacrt `akordi.txt` iz GP-a. Elvis ga zatim potvrđuje u pregledu:

    .venv\Scripts\python -m tools.pregled "<Izvođač - Naziv>" --training training/batch2 --work work/batch2

`--work work/batch2` je bitan: tamo su Demucs trake (`work/batch2/<pjesma>/stems/`), na kojima je model mjeren. Bez njega pregled pravi nove, grublje DSP trake u `work/<pjesma>/`.

Pravila:
- GP fajlovi i audio se ne commitaju (`.gitignore`). GP se koristi samo interno, ne objavljuje se i ne dijeli.
- Mp3 mora biti ista verzija pjesme kao GP (studijska, ne uživo).
