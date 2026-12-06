# Faza 6a: server (plan)

> Inline (superpowers:executing-plans), TDD po zadatku. Spec: `docs/superpowers/specs/2026-12-06-faza6-server-web-design.md`.
> Testovi: `.venv\Scripts\python -m pytest -q tests/server` (SQLite u memoriji, lažna Google provjera).

## Globalna pravila
- Server ne prima audio; tijelo zahtjeva najviše 5 MB; JSON svuda; greške `{"error": "…"}`.
- Tuđe privatne stvari su 404. Samo vlasnik mijenja dokument, usvaja i odbija prijedloge.
- Prijava samo Bearer tokenom (bez kolačića, pa nema CSRF-a); CORS samo za `WEB_ORIGIN`.
- Sve tajne i adrese iz okruženja; ništa tajno u repozitoriju.

## Fokus pregleda
- Prijedlog za takt koji se u međuvremenu promijenio (zastario) → 409, ne pregaziti noviju izmjenu.
- Dva prijedloga za isti takt: usvajanje jednog odbija drugi.
- Ponovna upotreba već iskorištenog refresh tokena → poništi sve tokene tog korisnika.
- Verzija s `tekst_javno: false`: tekst se ne vidi nikom osim vlasnika i kolaboratora.
- Ista pjesma napisana drugačije („Smak – Ljudi nije fer“, „smak - ljudi nije fer “) je jedna kartica.

## Zadaci
1. `server/config.py`, `server/db.py` (modeli), `server/doc.py` (provjera dokumenta, primjena prijedloga).
2. `server/auth.py`: Google provjera (zamjenjiva), access JWT, refresh tokeni s rotacijom; rute `/api/auth/*`, `/api/me`.
3. Pjesme i verzije: `/api/songs`, `/api/versions` (+ `/doc`, `/revisions`, `/revert`), pravila vidljivosti.
4. Saradnja: kolaboratori (poziv po emailu, prihvatanje), prijedlozi (slanje, usvajanje, odbijanje, sukobi).
5. Zajednica: glasovi, komentari, kolekcije, obavještenja.
6. Ispravke za trening: `/api/ispravke`, admin pregled, TRUSTED.
7. Alembic (prva migracija), `python -m server`, README i CLAUDE.md.
