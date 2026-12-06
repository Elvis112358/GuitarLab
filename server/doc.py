"""Dokument verzije: akordi s tekstom po dijelovima i taktovima, bez sekundi (korisnici imaju različite snimke).

  {"format": 1, "tonalitet": "Am" | null,
   "dijelovi": [{"naziv": "Strofa 1", "instrumental": false,
                 "taktovi": [{"akordi": ["Am", "C"], "tekst": "riječi koje se pjevaju u tom taktu"}]}]}
"""
import copy
import re
import unicodedata

FORMAT = 1
MAX_BARS = 2000
MAX_CHORDS_PER_BAR = 8
MAX_TEXT = 1000
_CHORD = re.compile(r"^\S{1,12}$")
_KEYS = {"format", "tonalitet", "dijelovi"}


class DocError(ValueError):
    pass


class StaleError(Exception):
    """Prijedlog se odnosi na akorde kojih u taktu više nema (vlasnik ih je u međuvremenu promijenio)."""


def _chords(raw, where: str) -> list[str]:
    if not isinstance(raw, list) or len(raw) > MAX_CHORDS_PER_BAR:
        raise DocError(f"{where}: akordi moraju biti lista (najviše {MAX_CHORDS_PER_BAR})")
    for c in raw:
        if not isinstance(c, str) or not _CHORD.match(c):
            raise DocError(f"{where}: neispravan akord {c!r}")
    return list(raw)


def validate_doc(raw) -> dict:
    if not isinstance(raw, dict):
        raise DocError("Dokument mora biti objekat")
    extra = set(raw) - _KEYS
    if extra:
        raise DocError(f"Nepoznat ključ u dokumentu: {sorted(extra)}")
    if raw.get("format") != FORMAT:
        raise DocError(f"Nepoznat format dokumenta: {raw.get('format')!r}")
    key = raw.get("tonalitet")
    if key is not None and (not isinstance(key, str) or not _CHORD.match(key)):
        raise DocError("tonalitet mora biti oznaka akorda ili null")
    parts = raw.get("dijelovi")
    if not isinstance(parts, list) or not parts:
        raise DocError("Dokument mora imati bar jedan dio")
    out, bars = [], 0
    for i, p in enumerate(parts, start=1):
        if not isinstance(p, dict):
            raise DocError(f"Dio {i} nije objekat")
        name = p.get("naziv")
        if not isinstance(name, str) or not name.strip() or len(name) > 80:
            raise DocError(f"Dio {i}: naziv mora biti tekst (1–80 znakova)")
        inst = p.get("instrumental", False)
        if not isinstance(inst, bool):
            raise DocError(f"Dio {i}: instrumental mora biti true ili false")
        taktovi = p.get("taktovi")
        if not isinstance(taktovi, list):
            raise DocError(f"Dio {i}: taktovi moraju biti lista")
        bars += len(taktovi)
        if bars > MAX_BARS:
            raise DocError(f"Dokument ima previše taktova (najviše {MAX_BARS})")
        out_bars = []
        for j, b in enumerate(taktovi, start=1):
            if not isinstance(b, dict) or set(b) - {"akordi", "tekst"}:
                raise DocError(f"Dio {i}, takt {j}: dozvoljeni su samo akordi i tekst")
            text = b.get("tekst", "")
            if not isinstance(text, str) or len(text) > MAX_TEXT:
                raise DocError(f"Dio {i}, takt {j}: tekst mora biti tekst do {MAX_TEXT} znakova")
            out_bars.append({"akordi": _chords(b.get("akordi", []), f"Dio {i}, takt {j}"), "tekst": text})
        out.append({"naziv": name.strip(), "instrumental": inst, "taktovi": out_bars})
    return {"format": FORMAT, "tonalitet": key, "dijelovi": out}


def strip_lyrics(doc: dict) -> dict:
    out = copy.deepcopy(doc)
    for p in out["dijelovi"]:
        for b in p["taktovi"]:
            b["tekst"] = ""
    return out


def bar(doc: dict, dio: int, takt: int) -> dict:
    parts = doc["dijelovi"]
    if not isinstance(dio, int) or not 0 <= dio < len(parts):
        raise DocError(f"Nema tog dijela (dio {dio})")
    bars = parts[dio]["taktovi"]
    if not isinstance(takt, int) or not 0 <= takt < len(bars):
        raise DocError(f"Nema takta {takt} u dijelu {dio}")
    return bars[takt]


def bar_context(doc: dict, dio: int, takt: int) -> dict:
    """Gdje je takt u pjesmi: ako se dijelovi ili taktovi pomjere, isti indeks više nije isti takt."""
    part = doc["dijelovi"][dio]
    return {"dijelova": len(doc["dijelovi"]), "naziv": part["naziv"], "taktova": len(part["taktovi"]),
            "tekst": bar(doc, dio, takt).get("tekst")}


def apply_change(doc: dict, dio: int, takt: int, stari: list[str], novi: list[str],
                 kontekst: dict | None = None) -> dict:
    """Novi dokument s promijenjenim akordima jednog takta; StaleError ako u taktu više nisu `stari`
    ili se takt pomjerio (drugi `kontekst`: broj dijelova, naziv dijela, broj taktova u dijelu, tekst takta)."""
    novi = _chords(novi, "Prijedlog")
    if bar(doc, dio, takt)["akordi"] != list(stari):
        raise StaleError()
    if kontekst is not None and bar_context(doc, dio, takt) != kontekst:
        raise StaleError()
    out = copy.deepcopy(doc)
    bar(out, dio, takt)["akordi"] = novi
    return out


def _fold(s: str) -> str:
    s = s.casefold().replace("đ", "dj")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^\w]+", " ", s)
    return " ".join(s.split())


def song_key(izvodjac: str, naziv: str) -> str:
    """Ista pjesma bez obzira na velika slova, razmake, crtice i dijakritike (jedna kartica u Zajednici)."""
    return f"{_fold(izvodjac)}|{_fold(naziv)}"
