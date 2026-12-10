"""Čitanje GP-a: razmotavanje ponavljanja i alternativa, tempo, žica i ton (faza 11 B)."""
from pathlib import Path

import guitarpro as gp
import pytest

from tools.gp_citaj import read_gp, unroll

ROOT = Path(__file__).resolve().parents[1]
BATCH2 = Path("C:/Code/GuitarLab/training/batch2")


def _header(i, **kw):
    return gp.models.MeasureHeader(number=i + 1, start=960 + i * 3840, **kw)


def _song(n_bars=4, tempo=120, notes=None, headers=None, tempo_at=None, capo=0):
    """Pjesma s jednom trakom; u svakom taktu četiri četvrtine; notes: {(takt, doba): [(gp_žica, prag, tip)]}."""
    song = gp.models.Song()
    song.tempo = tempo
    song.measureHeaders = headers or [_header(i) for i in range(n_bars)]
    track = song.tracks[0]
    track.offset = capo
    track.measures = []
    for h in song.measureHeaders:
        m = gp.models.Measure(track, h)
        voice = m.voices[0]
        for b in range(4):
            beat = gp.models.Beat(voice, duration=gp.models.Duration(value=4))
            for string, fret, typ in (notes or {}).get((h.number - 1, b), []):
                beat.notes.append(gp.models.Note(beat, value=fret, string=string, type=typ))
            beat.status = gp.models.BeatStatus.normal if beat.notes else gp.models.BeatStatus.rest
            if tempo_at and (h.number - 1, b) == tempo_at[0]:
                beat.effect.mixTableChange = gp.models.MixTableChange(
                    tempo=gp.models.MixTableItem(value=tempo_at[1], duration=0))
            voice.beats.append(beat)
        track.measures.append(m)
    return song


def _write(tmp_path, song) -> Path:
    path = tmp_path / "t.gp5"
    gp.write(song, str(path))
    return path


N = gp.models.NoteType.normal


def test_unroll_simple_repeat():
    hs = [_header(0), _header(1, isRepeatOpen=True), _header(2, repeatClose=1), _header(3)]
    assert unroll(hs) == [0, 1, 2, 1, 2, 3]


def test_unroll_alternatives():
    hs = [_header(0, isRepeatOpen=True), _header(1, repeatAlternative=1, repeatClose=1),
          _header(2, repeatAlternative=2), _header(3)]
    assert unroll(hs) == [0, 1, 0, 2, 3]


def test_unroll_repeat_from_start_without_open():
    hs = [_header(0), _header(1, repeatClose=2)]
    assert unroll(hs) == [0, 1, 0, 1, 0, 1]


def test_unroll_no_repeats():
    assert unroll([_header(i) for i in range(3)]) == [0, 1, 2]


def test_times_follow_tempo(tmp_path):
    s = read_gp(_write(tmp_path, _song(4, 120, notes={(0, 0): [(6, 0, N)]})))
    assert s.bars == pytest.approx([0, 2, 4, 6])
    assert s.duration == pytest.approx(8)


def test_tempo_change(tmp_path):
    s = read_gp(_write(tmp_path, _song(4, 120, notes={(0, 0): [(6, 0, N)]}, tempo_at=((2, 0), 60))))
    assert s.bars[2] == pytest.approx(4)
    assert s.bars[3] - s.bars[2] == pytest.approx(4)


def test_note_pitch_and_string(tmp_path):
    s = read_gp(_write(tmp_path, _song(1, 120, notes={(0, 1): [(6, 3, N), (1, 5, N)]})))
    notes = sorted(s.tracks[0].notes, key=lambda n: n.p)
    assert (notes[0].p, notes[0].str, notes[0].fret) == (43, 0, 3)
    assert (notes[1].p, notes[1].str, notes[1].fret) == (69, 5, 5)
    assert notes[0].s == pytest.approx(0.5) and notes[0].e == pytest.approx(1.0)
    assert s.tracks[0].tuning == [40, 45, 50, 55, 59, 64]


def test_tie_extends_note(tmp_path):
    song = _song(1, 120, notes={(0, 0): [(3, 2, N)], (0, 1): [(3, 2, gp.models.NoteType.tie)]})
    [n] = read_gp(_write(tmp_path, song)).tracks[0].notes
    assert (n.s, n.e) == pytest.approx((0.0, 1.0))


def test_dead_note_skipped(tmp_path):
    song = _song(1, 120, notes={(0, 0): [(3, 2, gp.models.NoteType.dead)], (0, 1): [(3, 2, N)]})
    assert len(read_gp(_write(tmp_path, song)).tracks[0].notes) == 1


def test_capo_offset_in_pitch(tmp_path):
    [n] = read_gp(_write(tmp_path, _song(1, 120, notes={(0, 0): [(6, 3, N)]}, capo=2))).tracks[0].notes
    assert (n.p, n.fret) == (45, 3)


def test_repeat_plays_notes_twice(tmp_path):
    hs = [_header(0, isRepeatOpen=True), _header(1, repeatClose=1)]
    s = read_gp(_write(tmp_path, _song(headers=hs, notes={(1, 0): [(1, 0, N)]})))
    assert [round(n.s, 3) for n in s.tracks[0].notes] == [2.0, 6.0]
    assert s.bar_src == [0, 1, 0, 1]


@pytest.mark.skipif(not BATCH2.is_dir(), reason="nema training/batch2")
def test_real_files_read():
    files = sorted(BATCH2.glob("*/pjesma.gp*"))
    assert files
    for f in files:
        s = read_gp(f)
        assert all(b2 > b1 for b1, b2 in zip(s.bars, s.bars[1:])), f
        assert any(t.notes for t in s.tracks), f
    val = read_gp(next(f for f in files if "Valentino" in str(f)))
    assert len(val.bars) > len(set(val.bar_src))


def test_unroll_alternatives_then_second_repeat():
    hs = [_header(0, isRepeatOpen=True), _header(1, repeatAlternative=1, repeatClose=1),
          _header(2, repeatAlternative=2), _header(3), _header(4, repeatClose=1)]
    assert unroll(hs) == [0, 1, 0, 2, 3, 4, 3, 4]


def test_unroll_two_bar_first_ending():
    # Valentino, Haris: prvi završetak ima dva takta, oznaku nosi samo prvi, zatvaranje drugi
    hs = [_header(0, isRepeatOpen=True), _header(1), _header(2, repeatAlternative=1), _header(3, repeatClose=1),
          _header(4, repeatAlternative=2), _header(5)]
    assert unroll(hs) == [0, 1, 2, 3, 0, 1, 4, 5]
