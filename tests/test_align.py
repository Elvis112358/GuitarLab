import numpy as np
import pytest

from engine.align import align_chart, transpose_label
from engine.beats import track_beats
from engine.chart import parse_chart
from engine.chords import beat_bass, beat_loudness, beat_sync, compute_chroma
from engine.config import AnalysisConfig
from engine.stems import load_stems
from tests.synth import chart_text, make_stems


def _features(stem_dir):
    cfg = AnalysisConfig()
    st = load_stems(stem_dir, cfg.sr)
    beats = track_beats(st.mix, cfg.sr, cfg.hop, cfg.beats)
    chroma, bchroma = compute_chroma(st, cfg.hop, cfg.chords)
    return (*beat_sync(chroma, bchroma, beats, st.duration), cfg.chords, beat_loudness(st, cfg.hop, beats))


@pytest.fixture(scope="module")
def synth_features(synth_stems):
    return _features(synth_stems[0])


def _no_x(res):
    return [c for c in res.chords if c["c"] != "X"]


def test_beat_sync_shapes(synth_features):
    C, B, times, _, loud = synth_features
    assert len(loud) == C.shape[1]
    assert C.shape[0] == 12 and B.shape[1] == C.shape[1]
    assert len(times) == C.shape[1] + 1


def test_beat_bass_matches_beats(synth_stems, synth_features):
    cfg = AnalysisConfig()
    st = load_stems(synth_stems[0], cfg.sr)
    bass = beat_bass(st, cfg.hop, track_beats(st.mix, cfg.sr, cfg.hop, cfg.beats))
    assert len(bass) == synth_features[0].shape[1] and (bass > 0).all()


def test_aligns_synth(synth_stems, synth_features):
    _, truth = synth_stems
    res = align_chart(parse_chart(chart_text()), *synth_features)
    got = _no_x(res)
    assert [c["c"] for c in got] == [c["c"] for c in truth]
    for g, t in zip(got[1:], truth[1:]):
        assert abs(g["s"] - t["s"]) <= 0.3
    assert res.transpose == 0
    assert [s["name"] for s in res.sections] == ["Strofa 1", "Strofa 2"]


def test_detects_transposition(synth_stems, synth_features):
    _, truth = synth_stems
    res = align_chart(parse_chart(chart_text(transpose=-2)), *synth_features)
    assert res.transpose == 2
    assert [c["c"] for c in _no_x(res)] == [c["c"] for c in truth]


def test_unlisted_intro_is_x(tmp_path):
    make_stems(tmp_path, intro_seconds=4.0)
    res = align_chart(parse_chart(chart_text()), *_features(tmp_path))
    assert res.chords[0]["c"] == "X"
    assert 3.5 <= res.chords[0]["e"] <= 4.5


def test_too_many_chords_errors(synth_features):
    chart = parse_chart("\n".join(["Bm F#"] * 500))
    with pytest.raises(ValueError, match="više akorada"):
        align_chart(chart, *synth_features)


@pytest.mark.parametrize("label,semis,expected", [
    ("Bm", 2, "C#m"), ("E/G#", 1, "F/A"), ("Hm7", 1, "Cm7"), ("X", 3, "X"), ("N", 5, "N"), ("A7sus4", -2, "G7sus4"),
])
def test_transpose_label(label, semis, expected):
    assert transpose_label(label, semis) == expected


def test_played_intro_is_x(tmp_path):
    """Uvod koji tekst ne bilježi, a svira se (C pa F, nijedan ton zajednički s Bm), ostaje X."""
    import soundfile as sf
    from tests.synth import _tone
    sr, seg = 22050, 2 * 22050
    make_stems(tmp_path, intro_seconds=4.0)
    o, _ = sf.read(str(tmp_path / "other.wav"))
    b, _ = sf.read(str(tmp_path / "bass.wav"))
    for i, (tri, root) in enumerate((([60, 64, 67], 48), ([53, 57, 60], 41))):
        o[i * seg:(i + 1) * seg] = sum(_tone(p, seg, sr, 0.15) for p in tri)
        b[i * seg:(i + 1) * seg] = _tone(root, seg, sr, 0.3)
    sf.write(str(tmp_path / "other.wav"), o.astype(np.float32), sr)
    sf.write(str(tmp_path / "bass.wav"), b.astype(np.float32), sr)
    res = align_chart(parse_chart(chart_text()), *_features(tmp_path))
    assert res.chords[0]["c"] == "X"
    assert 3.5 <= res.chords[0]["e"] <= 4.5


def test_silent_nc_is_n(tmp_path):
    import soundfile as sf
    sr = 22050
    make_stems(tmp_path, seconds=16.0)
    for n in ("other", "bass", "vocals"):
        x, _ = sf.read(str(tmp_path / f"{n}.wav"))
        x[8 * sr:10 * sr] = 0
        sf.write(str(tmp_path / f"{n}.wav"), x.astype(np.float32), sr)
    res = align_chart(parse_chart("[S]\nBm  F#  E  D\nt\nN.C.\n\nF#  E  D\nt\n"), *_features(tmp_path))
    n = next(c for c in res.chords if c["c"] == "N")
    assert abs(n["s"] - 8.0) <= 0.5 and abs(n["e"] - 10.0) <= 0.5


def test_sigurnost_akorda_se_cuva(synth_features):
    """Broj sigurnosti (conf) ide uz svaki akord; X i N ga nemaju; „?“ zbog zvuka znači i nizak broj."""
    res = align_chart(parse_chart(chart_text()), *synth_features)
    for c in res.chords:
        if c["c"] in ("X", "N"):
            assert c["conf"] is None
        else:
            assert isinstance(c["conf"], float)
    flagged = [c["conf"] for c in res.chords if c["conf"] is not None and c["flag"]]
    sure = [c["conf"] for c in res.chords if c["conf"] is not None and not c["flag"]]
    assert flagged and max(flagged) <= min(sure) + 0.001  # „?“ ima najniži broj (sintetika nema mjesta bez pratnje)
