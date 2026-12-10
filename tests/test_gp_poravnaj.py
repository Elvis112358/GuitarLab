"""Poravnanje GP-a sa snimkom: chroma DTW, pomak tona, onseti, kvalitet po taktu (faza 11 B)."""
import json
from pathlib import Path

import numpy as np
import pytest

from tools.gp_citaj import GpNote, GpSong, GpTrack
from tools.gp_poravnaj import (BAR_OK, DT, align, bar_quality, best_shift, choose_shift, gp_chroma, map_time,
                               output_path, snap_onsets)

ROOT = Path(__file__).resolve().parents[1]
CHORDS = [[0, 4, 7], [5, 9, 0], [7, 11, 2], [9, 0, 4], [2, 5, 9], [4, 8, 11], [0, 4, 7], [7, 11, 2]]


def _chroma(seq, seconds_each, lead=0.0):
    frames = int(round(lead / DT)) + int(round(len(seq) * seconds_each / DT))
    c = np.zeros((12, frames))
    off = int(round(lead / DT))
    for k, ch in enumerate(seq):
        a, b = off + int(round(k * seconds_each / DT)), off + int(round((k + 1) * seconds_each / DT))
        c[ch, a:b] = 1.0
    return c


def test_gp_chroma_from_notes():
    tr = GpTrack(0, "g", [40, 45, 50, 55, 59, 64], False, False, [GpNote(0.0, 0.5, 60, 4, 1), GpNote(0.5, 1.0, 64, 5, 0)])
    drums = GpTrack(1, "d", [40] * 6, False, True, [GpNote(0.0, 1.0, 38, 0, 0)])
    song = GpSong([tr, drums], [0.0], [0], 1.0)
    c = gp_chroma(song, np.arange(0, 1.0, DT))
    assert c.shape == (12, 10)
    assert c[0, 2] > 0.9 and c[4, 2] == 0 and c[4, 7] > 0.9
    assert c[2].sum() == 0  # bubnjevi se ne broje


def test_dtw_recovers_stretch():
    gp = _chroma(CHORDS, 1.0)
    audio = _chroma(CHORDS, 1.1, lead=3.0)
    path = align(gp, audio)
    gp_t, au_t = np.arange(gp.shape[1]) * DT, np.arange(audio.shape[1]) * DT
    for k in range(1, len(CHORDS)):
        assert map_time(float(k), path, gp_t, au_t) == pytest.approx(3.0 + 1.1 * k, abs=0.15)


def test_subsequence_gp_covers_part():
    gp = _chroma(CHORDS[:4], 1.0)
    audio = _chroma(CHORDS, 1.0)
    path = align(gp, audio)
    assert path[:, 1].max() * DT < 4.5


def test_gp_longer_than_audio():
    # librosa s podnizom zamijeni ose kad je upit duži od reference; put mora ostati (GP, snimak)
    gp = _chroma(CHORDS, 1.0)
    audio = _chroma(CHORDS[:5], 1.0)
    path = align(gp, audio)
    assert path[:, 0].max() < gp.shape[1] and path[:, 1].max() < audio.shape[1]
    gp_t, au_t = np.arange(gp.shape[1]) * DT, np.arange(audio.shape[1]) * DT
    assert map_time(2.0, path, gp_t, au_t) == pytest.approx(2.0, abs=0.15)


def test_best_shift_finds_two():
    gp = _chroma(CHORDS, 1.0)
    assert best_shift(gp, np.roll(gp, 2, axis=0)) == 2
    assert best_shift(gp, np.roll(gp, -1, axis=0)) == -1
    assert best_shift(gp, gp) == 0


def test_choose_shift_by_alignment():
    # profil tonova kaže +5 (pojačan ton), a poravnanje akord po akord kaže 0
    gp = _chroma(CHORDS, 1.0)
    audio = gp.copy()
    audio[5] += 3.0
    assert best_shift(gp, audio) != 0
    assert choose_shift(gp, audio) == 0


def test_snap_onsets():
    onsets = np.array([1.0, 2.0])
    assert snap_onsets([1.03, 1.2, 1.97], onsets) == pytest.approx([1.0, 1.2, 2.0])


def test_bar_quality_flags_mismatch():
    gp = _chroma(CHORDS, 1.0)
    audio = gp.copy()
    rnd = np.random.default_rng(0)
    audio[:, 30:40] = rnd.random((12, 10))
    path = np.stack([np.arange(gp.shape[1]), np.arange(gp.shape[1])], axis=1)
    q = bar_quality(path, gp, audio, [(k * 10, (k + 1) * 10) for k in range(8)])
    assert q[3] < BAR_OK
    assert all(x >= BAR_OK for i, x in enumerate(q) if i != 3)


def test_output_never_in_git(tmp_path):
    out = output_path(tmp_path / "work" / "batch2", "Pjesma")
    assert out == tmp_path / "work" / "batch2" / "Pjesma" / "gp_poravnat.json"
    assert "work/" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_tracks_map_is_names_only():
    m = json.loads((ROOT / "docs" / "trening-modela" / "gp-trake.json").read_text(encoding="utf-8"))
    assert len(m) == 12
    roles = {r for song in m.values() for r in song.values()}
    assert roles <= {"vokal", "lead", "ritam", "gitara", "bas", "ostalo"}
    assert all(k.isdigit() for song in m.values() for k in song)


def test_shifted_note_keeps_string_and_moves_fret():
    from tools.gp_poravnaj import shift_position

    std = [40, 45, 50, 55, 59, 64]
    assert shift_position(2, 5, 2, std) == (2, 7)  # D žica, 5. prag + 2 polutona
    assert shift_position(2, 0, -1, std) == (1, 4)  # prazna D − 1 = C#: A žica, 4. prag
    assert shift_position(0, 0, -1, std) is None  # ispod najniže žice: nema pozicije
    assert 50 + 7 == std[2] + shift_position(2, 5, 2, std)[1]
