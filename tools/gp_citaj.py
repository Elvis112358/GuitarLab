"""Guitar Pro fajl → note s vremenima po GP tempu, redom sviranja (ponavljanja i alternativni završeci razmotani).

Samo za interno mjerenje (faza 11 B): GP sadržaj ne ide u git ni na server. Žica 0 je najniža (kao u analysis.json);
tuning je efektivni štim od niske prema visokoj žici, s kapodasterom, pa vrijedi p = tuning[str] + fret.
"""
from dataclasses import dataclass, field
from pathlib import Path

import guitarpro as gp

QUARTER = gp.models.Duration.quarterTime  # 960 tikova


@dataclass
class GpNote:
    s: float
    e: float
    p: int
    str: int
    fret: int


@dataclass
class GpTrack:
    idx: int
    name: str
    tuning: list[int]
    bass: bool
    drums: bool
    notes: list[GpNote] = field(default_factory=list)


@dataclass
class GpSong:
    tracks: list[GpTrack]
    bars: list[float]
    bar_src: list[int]
    duration: float
    warnings: list[str] = field(default_factory=list)


def unroll(headers) -> list[int]:
    """Indeksi taktova redom sviranja. repeatClose je broj vraćanja (x2 → 1), repeatAlternative bitmaska prolaza.

    Oznaku završetka nosi samo prvi takt završetka; završetak koji se preskače traje do takta sa zatvaranjem (uključen)
    ili do sljedećeg završetka ili otvaranja. Poslije zadnjeg završetka ponavljanje je gotovo (sljedeće počinje iza)."""
    out: list[int] = []
    i, start, pass_no, jumped = 0, 0, 1, {}
    skipping = last_pass = False
    while i < len(headers):
        h = headers[i]
        if skipping and not h.repeatAlternative and not h.isRepeatOpen:
            skipping = h.repeatClose <= 0  # takt sa zatvaranjem je zadnji takt preskočenog završetka
            i += 1
            continue
        skipping = False
        if h.isRepeatOpen and i != start:
            start, pass_no, last_pass = i, 1, False
        if h.repeatAlternative:
            if not (h.repeatAlternative >> (pass_no - 1)) & 1:
                skipping = h.repeatClose <= 0
                i += 1
                continue
            if last_pass:  # zadnji završetak: ponavljanje je gotovo
                start, pass_no, last_pass = i + 1, 1, False
        out.append(i)
        if h.repeatClose > 0:
            done = jumped.get(i, 0)
            if done < h.repeatClose:
                jumped[i] = done + 1
                last_pass = done + 1 == h.repeatClose
                pass_no += 1
                i = start
                continue
            jumped[i] = 0
            start, pass_no, last_pass = i + 1, 1, False
        i += 1
    return out


def _tempo_changes(song, src: int) -> list[tuple[int, float]]:
    """(tik u taktu, tempo) iz mix tabele bilo koje trake u taktu src."""
    out = {}
    for t in song.tracks:
        for v in t.measures[src].voices:
            for b in v.beats:
                mt = b.effect.mixTableChange
                if mt is not None and mt.tempo is not None and mt.tempo.value > 0:
                    out[b.startInMeasure] = float(mt.tempo.value)
    return sorted(out.items())


class _Clock:
    """Tikovi u taktu → sekunde, uz promjene tempa redom sviranja."""

    def __init__(self, tempo: float):
        self.tempo, self.t = tempo, 0.0

    def bar(self, length: int, changes: list[tuple[int, float]]):
        start, segs, pos, tempo = self.t, [], 0, self.tempo
        for off, new in changes:
            if off > pos:
                segs.append((pos, off, tempo))
                pos = off
            tempo = new
        segs.append((pos, max(length, pos), tempo))
        self.tempo = tempo

        def sec(tick: float) -> float:
            t = start
            for a, b, tp in segs:
                if tick <= a:
                    break
                t += (min(tick, b) - a) / QUARTER * 60.0 / tp
            if tick > segs[-1][1]:  # nota preko kraja takta: zadnji tempo
                t += (tick - segs[-1][1]) / QUARTER * 60.0 / segs[-1][2]
            return t

        self.t = sec(length)
        return start, sec


def read_gp(path: Path) -> GpSong:
    song = gp.parse(str(path))
    headers = song.measureHeaders
    order = unroll(headers)
    warnings = []
    if any(getattr(h, "direction", None) or getattr(h, "fromDirection", None) for h in headers):
        warnings.append("GP ima D.S./Coda oznake; čitano bez skokova")
    tracks = []
    for ti, t in enumerate(song.tracks):
        tuning = [s.value + t.offset for s in reversed(t.strings)]
        tracks.append(GpTrack(ti, t.name.strip(), tuning, bass=len(tuning) in (4, 5) or tuning[0] < 40,
                              drums=bool(t.isPercussionTrack)))
    clock = _Clock(float(song.tempo))
    bars: list[float] = []
    last: list[dict[int, GpNote]] = [{} for _ in song.tracks]
    for src in order:
        h = headers[src]
        start, sec = clock.bar(h.length, _tempo_changes(song, src))
        bars.append(start)
        for ti, t in enumerate(song.tracks):
            tr, n_str = tracks[ti], len(t.strings)
            for v in t.measures[src].voices:
                for b in v.beats:
                    a, e = b.startInMeasure, b.startInMeasure + b.duration.time
                    for n in b.notes:
                        st = n_str - n.string
                        if n.type == gp.models.NoteType.tie:
                            if st in last[ti]:
                                last[ti][st].e = sec(e)
                            continue
                        if n.type != gp.models.NoteType.normal:
                            continue
                        note = GpNote(sec(a), sec(e), tr.tuning[st] + n.value, st, n.value)
                        tr.notes.append(note)
                        last[ti][st] = note
    for tr in tracks:
        tr.notes.sort(key=lambda n: (n.s, n.p))
    return GpSong(tracks, bars, order, clock.t, warnings)
