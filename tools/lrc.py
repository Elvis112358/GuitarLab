"""Uvoz .lrc (pogled „Uz pjesmu“, plan 2B): redovi s vremenom [mm:ss.xx] i poklapanje sa stihovima pjesme.

.lrc daje samo početak stiha; riječi u stihu se procjenjuju (desktop/rijeci.set_line_starts, izvor „lrc“).
"""
import re
from difflib import SequenceMatcher

from tools.tekst_pjesme import norm_word

_TIME = re.compile(r"\[(\d{1,3}):(\d{1,2}(?:[.:]\d{1,3})?)\]")
_OFFSET = re.compile(r"^\[offset:\s*([+-]?\d+)\s*\]$", re.IGNORECASE)
_WORD_TIME = re.compile(r"<\d{1,3}:\d{1,2}(?:[.:]\d{1,3})?>")
SIMILAR = 0.6  # stih iz .lrc i stih pjesme su isti red kad se razlikuju u slovu-dva (drugi zapis riječi)


def parse_lrc(text: str) -> list[tuple[float, str]]:
    """Redovi (vrijeme u s, tekst) po vremenu; metapodaci i prazni redovi se preskaču, [offset:ms] se primijeni."""
    offset, out = 0.0, []
    for raw in text.lstrip("\ufeff").splitlines():
        line = raw.strip()
        m = _OFFSET.match(line)
        if m:
            offset = int(m.group(1)) / 1000
            continue
        times = []
        while (m := _TIME.match(line)):
            times.append(int(m.group(1)) * 60 + float(m.group(2).replace(":", ".")))
            line = line[m.end():]
        words = " ".join(_WORD_TIME.sub(" ", line).split())
        if times and words:
            out.extend((t, words) for t in times)
    if not out:
        raise ValueError("Ovo nije .lrc: nema redova s vremenom [mm:ss]")
    return sorted((round(max(0.0, t - offset), 3), w) for t, w in out)


def _norm(line: str) -> str:
    return " ".join(n for n in (norm_word(x) for x in line.split()) if n)


def match_lines(lrc: list[tuple[float, str]], lyric_lines: list[str]) -> list[tuple[int, float]]:
    """(redni broj stiha, početak) za stihove koji imaju svoj red u .lrc, redom i s rastućim vremenom."""
    a, b = [_norm(x) for _, x in lrc], [_norm(x) for x in lyric_lines]
    pairs = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            pairs.extend(zip(range(i1, i2), range(j1, j2)))
        elif tag == "replace":
            i = i1
            for j in range(j1, j2):
                for k in range(i, i2):
                    if SequenceMatcher(None, a[k], b[j]).ratio() >= SIMILAR:
                        pairs.append((k, j))
                        i = k + 1
                        break
    out, last = [], -1.0
    for i, j in pairs:
        if lrc[i][0] > last:
            out.append((j, lrc[i][0]))
            last = lrc[i][0]
    return out
