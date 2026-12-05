"""Priprema akordi.txt za editor na stranici za pregled: tekst je „raspisan po defaultu“.

- Dio pjesme koji ima samo akorde (npr. „Nastavak“ s petljom u jednom redu) dobija raspored redova
  akorada iz dijela s tekstom koji ima isti niz akorada, a ispod svakog reda mjesto za stih („…“).
- Red akorda bez stiha ispod dobija „…“ (osim u instrumentalnim dijelovima: Intro, Solo…).
- Stih bez reda akorda iznad dobija red „-“ (akord se drži), u koji se mogu upisati akordi.
Niz akorada se nikad ne mijenja. Prije upisa u fajl neiskorištena mjesta se brišu (strip_placeholders).
"""
import re

from engine.chart import _chord_tokens, _HEADER, line_kind
from engine.evaluate import to_mirex

PLACEHOLDER = "…"
HOLD = "-"
_INSTRUMENTAL = re.compile(r"^\s*(intro|uvod|instrumental|solo|outro|interlude|me(đ|dj)uigra|za(vr|vrš)etak)",
                           re.IGNORECASE)


def _is_slot(line: str) -> bool:
    return line.strip() in (PLACEHOLDER, HOLD)


def _kind(line: str) -> str:
    if line.strip() == PLACEHOLDER:
        return "slot"
    return line_kind(line)


def _sections(lines: list[str]) -> list[tuple[str | None, int, int]]:
    """(naziv, početak, kraj) svakog dijela; redovi prije prvog naslova su dio bez naziva."""
    out, name, start = [], None, 0
    for i, line in enumerate(lines):
        m = _HEADER.match(line)
        if m:
            if i > start or name is not None:
                out.append((name, start, i))
            name, start = m.group(1).strip(), i + 1
    out.append((name, start, len(lines)))
    return out


def _sequence(lines: list[str]) -> list[str]:
    seq: list[str] = []
    for line in lines:
        if line_kind(line) == "chords":
            for t in _chord_tokens(line):
                lab = to_mirex(t.group())
                if not seq or seq[-1] != lab:
                    seq.append(lab)
    return seq


def _instrumental(name: str | None) -> bool:
    return bool(name and _INSTRUMENTAL.match(name))


def prepare_for_editing(text: str) -> str:
    lines = text.lstrip("﻿").splitlines()
    end_nl = text.endswith("\n")
    sections = _sections(lines)
    info = []
    for name, a, b in sections:
        body = lines[a:b]
        kinds = [_kind(x) for x in body]
        info.append({
            "name": name, "a": a, "b": b, "seq": _sequence(body),
            "lyrics": kinds.count("lyric"), "slots": kinds.count("slot"),
            "bars": "bar" in kinds, "chords": kinds.count("chords"),
        })

    # 1) dijelovi samo s akordima: raspored iz dijela s tekstom i istim nizom akorada
    replace: dict[int, list[str]] = {}
    for k, s in enumerate(info):
        if s["lyrics"] or s["slots"] or s["bars"] or not s["chords"] or _instrumental(s["name"]):
            continue
        templates = [t for t in info if t["lyrics"] and not t["bars"] and t["seq"] == s["seq"]]
        if not templates:
            continue
        t = max(templates, key=lambda t: t["lyrics"])
        replace[k] = [x for x in lines[t["a"]:t["b"]] if line_kind(x) == "chords"]

    out: list[str] = []
    for k, s in enumerate(info):
        if s["a"] > 0:
            out.append(lines[s["a"] - 1])  # naslov dijela
        body = lines[s["a"]:s["b"]]
        if k in replace:
            idx = [i for i, x in enumerate(body) if line_kind(x) == "chords"]
            body = body[:idx[0]] + replace[k] + body[idx[-1] + 1:]
        instrumental = _instrumental(s["name"])
        for i, line in enumerate(body):
            kind = _kind(line)
            prev = _kind(body[i - 1]) if i else None
            nxt = _kind(body[i + 1]) if i + 1 < len(body) else None
            if kind == "lyric" and prev not in ("chords", "hold"):
                out.append(HOLD)
            out.append(line)
            if kind == "chords" and not instrumental and nxt not in ("lyric", "slot"):
                out.append(PLACEHOLDER)
    return "\n".join(out) + ("\n" if end_nl else "")


def strip_placeholders(text: str) -> str:
    """Briše neiskorištena mjesta („…“ i red „-“); sve ostalo ostaje kako je napisano."""
    return "".join(x for x in text.splitlines(keepends=True) if not _is_slot(x))


def placeholder_lines(text: str) -> list[int]:
    return [i for i, x in enumerate(text.splitlines(), start=1) if x.strip() == PLACEHOLDER]
