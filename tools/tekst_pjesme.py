"""Tekst pjesme bez akorada: stihovi i dijelovi. Samo standardna biblioteka, jer ga koristi i `.venv-tekst`.

Format (zalijepljen tekst): stih po red; `[Naziv]` je neobavezan naziv dijela; prazni redovi se preskaču.
Stihovi se broje od 0 redom kojim dolaze; isti brojevi vrijede u `work/<pjesma>/rijeci.json`.
"""
import hashlib
import re
from dataclasses import dataclass, field

_HEADER = re.compile(r"^\s*\[(.+?)\]\s*$")


@dataclass
class Lyrics:
    lines: list[str]
    sections: dict[int, str] = field(default_factory=dict)  # prvi stih dijela -> naziv iz teksta

    def words(self, i: int) -> list[str]:
        return self.lines[i].split()


def norm_word(s: str) -> str:
    """Riječ za poređenje: mala slova, bez interpunkcije (poravnanje s vokalom i spajanje sa stihovima nacrta)."""
    return re.sub(r"[^\w]", "", s.lower())


def read_lyrics(text: str) -> Lyrics:
    lines: list[str] = []
    sections: dict[int, str] = {}
    pending: str | None = None
    for raw in text.lstrip("﻿").splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _HEADER.match(line)
        if m:
            pending = m.group(1).strip()
            continue
        if pending is not None:
            sections[len(lines)] = pending
            pending = None
        lines.append(" ".join(line.split()))
    return Lyrics(lines, sections)


def lyrics_sha(lyrics: Lyrics) -> str:
    """Otisak stihova: poravnanje riječi vrijedi dok se stihovi ne promijene (nazivi dijelova ne utiču)."""
    return hashlib.sha256("\n".join(lyrics.lines).encode("utf-8")).hexdigest()[:16]
