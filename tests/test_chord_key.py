"""Tonalitet iz ocjena akorada i prednost akordima iz tonaliteta (model v2)."""
import dataclasses

import numpy as np

from engine.beats import Beats
from engine.chords import NAMES, chord_key, chord_templates, diatonic_chords, recognize_chords
from engine.config import ChordParams


def test_diatonic_chords_major_key_with_harmonic_v():
    ok = diatonic_chords("F")
    assert {"F", "Gm", "Am", "A#", "C", "Dm", "C7"} <= ok
    assert {"A", "A7"} <= ok  # V relativnog mola (harmonijski mol)
    assert not {"D", "G", "Fm", "Cm"} & ok


def test_chord_key_picks_key_that_explains_beats():
    p = ChordParams()
    _, labels = chord_templates(p)
    score = np.zeros((len(labels), 4))
    idx = {name: i for i, (name, _) in enumerate(labels)}
    for b, name in enumerate(["F", "A#", "Gm", "C"]):  # A# isključuje C dur
        score[idx[name], b] = 1.0
    assert chord_key(score, labels) == "F"


def _chroma(pcs: dict[str, float]) -> np.ndarray:
    v = np.full(12, 0.02)
    for n, x in pcs.items():
        v[NAMES.index(n)] = x
    return v


def _run(frames: list[np.ndarray], p: ChordParams) -> list[str]:
    reps = 20  # okvira po udarcu
    chroma = np.repeat(np.stack(frames, axis=1), reps, axis=1)
    bass = np.zeros_like(chroma)
    for i, f in enumerate(frames):
        bass[int(np.argmax(f)), i * reps:(i + 1) * reps] = 1.0
    n = chroma.shape[1]
    bframes = np.arange(reps, n, reps)
    beats = Beats(tempo=120.0, frames=bframes, times=bframes * 0.025)
    segs = recognize_chords(chroma, bass, beats, n * 0.025, p)
    return [s["c"] for s in segs]


# F dur: F, A#, C jasni; na D se terca ne čuje (kvintni akord, F i F# jednako slabi)
PROGRESSION = [_chroma({"F": 1, "A": .8, "C": .9})] * 2 + [_chroma({"A#": 1, "D": .8, "F": .9})] * 2 \
    + [_chroma({"C": 1, "E": .8, "G": .9})] * 2 + [_chroma({"D": 1, "A": .9, "F": .3, "F#": .32})] * 2


def test_ambiguous_third_without_key_penalty_is_major():
    p = dataclasses.replace(ChordParams(), key_penalty=0.0)
    assert _run(PROGRESSION, p)[-1] == "D"


def test_key_penalty_makes_ambiguous_third_diatonic():
    p = dataclasses.replace(ChordParams(), key_penalty=0.1)
    assert _run(PROGRESSION, p) == ["F", "A#", "C", "Dm"]


def test_clear_non_diatonic_chord_survives_key_penalty():
    clear_d = [_chroma({"D": 1, "A": .9, "F#": .8, "F": .05})] * 2
    p = dataclasses.replace(ChordParams(), key_penalty=0.1)
    assert _run(PROGRESSION[:6] + clear_d, p)[-1] == "D"


# D dur (Sinan): D, G, A, Bm jasni; E dur van tonaliteta, ali mu se velika terca (G#) jasno čuje iznad male (G)
SINAN = [_chroma({"D": 1, "F#": .7, "A": .9})] * 3 + [_chroma({"G": 1, "B": .7, "D": .9})] * 3 \
    + [_chroma({"A": 1, "C#": .7, "E": .9})] * 3 + [_chroma({"B": 1, "D": .7, "F#": .9})] * 3 \
    + [_chroma({"E": 1, "B": .9, "G#": .3, "G": .12})] * 6


def test_key_penalty_without_third_gate_turns_clear_major_into_minor():
    p = dataclasses.replace(ChordParams(), key_penalty=0.1, key_third_gate=0.0)  # v2
    assert _run(SINAN, p)[-1] == "Em"


def test_third_gate_keeps_chord_whose_third_is_heard():
    p = dataclasses.replace(ChordParams(), key_penalty=0.1, key_third_gate=0.125)
    assert _run(SINAN, p)[-1] == "E"


def test_third_gate_still_decides_power_chords_by_key():
    p = dataclasses.replace(ChordParams(), key_penalty=0.1, key_third_gate=0.125)
    assert _run(PROGRESSION, p) == ["F", "A#", "C", "Dm"]
