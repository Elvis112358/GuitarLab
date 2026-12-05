"""Spajanje izmijenjenog teksta (akordi.txt) s trakom: vremena i potvrde ostaju gdje se akordi nisu mijenjali."""
from engine.chart import parse_chart
from tools.chartmerge import describe_changes, merge_chart


def _old(*spec, transpose=0):
    chords = [{"c": c, "s": s, "e": e, "flag": False, "confirmed": True, "sec": 0 if c != "X" else -1}
              for c, s, e in spec]
    return {"transpose": transpose, "chords": chords}


def _shape(chords):
    return [(c["c"], c["s"], c["e"]) for c in chords]


def test_same_text_keeps_everything():
    old = _old(("X", 0, 1), ("Bm", 1, 3), ("F#", 3, 5), ("E", 5, 8))
    chords, summary = merge_chart(old, parse_chart("[S]\nBm F# E\nnovi stih\n"))
    assert _shape(chords) == _shape(old["chords"])
    assert all(c["confirmed"] for c in chords if c["c"] != "X")
    assert summary == {"zadrzano": 3, "izbrisano": 0, "dodano": 0, "promijenjeno": 0}


def test_deleted_chord_gives_time_to_previous():
    old = _old(("Bm", 0, 2), ("F#", 2, 4), ("E", 4, 6))
    chords, summary = merge_chart(old, parse_chart("Bm E\n"))
    assert _shape(chords) == [("Bm", 0, 4), ("E", 4, 6)]
    assert summary["izbrisano"] == 1


def test_deleted_first_chord_gives_time_to_next():
    old = _old(("Bm", 0, 2), ("F#", 2, 4), ("E", 4, 6))
    chords, _ = merge_chart(old, parse_chart("F# E\n"))
    assert _shape(chords) == [("F#", 0, 4), ("E", 4, 6)]


def test_added_chord_splits_previous_and_is_flagged():
    old = _old(("Bm", 0, 2), ("F#", 2, 4))
    chords, summary = merge_chart(old, parse_chart("Bm G A F#\n"))
    assert _shape(chords) == [("Bm", 0, 1), ("G", 1, 1.5), ("A", 1.5, 2), ("F#", 2, 4)]
    assert [c["flag"] and not c["confirmed"] for c in chords] == [False, True, True, False]
    assert summary["dodano"] == 2


def test_added_chord_at_start_splits_first():
    old = _old(("X", 0, 1), ("Bm", 1, 3), ("F#", 3, 5))
    chords, _ = merge_chart(old, parse_chart("G Bm F#\n"))
    assert _shape(chords) == [("X", 0, 1), ("G", 1, 2), ("Bm", 2, 3), ("F#", 3, 5)]


def test_replaced_chord_keeps_time_and_is_flagged():
    old = _old(("D", 0, 2), ("G", 2, 4), ("A", 4, 6))
    chords, summary = merge_chart(old, parse_chart("D Em A\n"))
    assert _shape(chords) == [("D", 0, 2), ("Em", 2, 4), ("A", 4, 6)]
    assert chords[1]["flag"] and not chords[1]["confirmed"]
    assert summary["promijenjeno"] == 1


def test_transposed_text_matches_recording_key():
    old = _old(("C#m", 0, 2), ("G#", 2, 4), transpose=2)   # tekst je za 2 polutona niže od snimka
    chords, summary = merge_chart(old, parse_chart("Bm F# E\n"))
    assert [c["c"] for c in chords] == ["C#m", "G#", "F#"]
    assert summary["zadrzano"] == 2 and summary["dodano"] == 1


def test_sections_follow_new_text():
    old = _old(("Bm", 0, 2), ("F#", 2, 4))
    chords, _ = merge_chart(old, parse_chart("[A]\nBm\n\n[B]\nF#\n"))
    assert [c["sec"] for c in chords] == [0, 1]


def test_outside_parts_stay():
    old = _old(("X", 0, 1), ("Bm", 1, 3), ("X", 3, 5))
    chords, _ = merge_chart(old, parse_chart("Bm\n"))
    assert _shape(chords) == _shape(old["chords"])


def test_one_change_in_a_repetitive_song_touches_only_that_chord():
    """Bajaga: ista petlja 22 puta. difflib je ovdje uzeo blok pomjeren za 6 petlji i „izgubio“ 54 akorda."""
    loop = ["D", "A", "Bm", "G", "D", "A", "D", "G", "A"]
    labels = loop * 22
    old = _old(*[(c, i, i + 1) for i, c in enumerate(labels)])
    new = list(labels)
    new[11] = "Em"             # Bm u 2. petlji (difflib: blok pomjeren za petlju)
    chords, summary = merge_chart(old, parse_chart("\n".join(" ".join(new[i:i + 9]) for i in range(0, len(new), 9))))
    assert summary == {"zadrzano": len(labels) - 1, "izbrisano": 0, "dodano": 0, "promijenjeno": 1}
    assert (chords[11]["c"], chords[11]["s"]) == ("Em", 11)
    assert [c["s"] for c in chords] == list(range(len(labels)))


def test_describe_changes_names_line_and_chord():
    old = _old(("X", 0, 1), ("D", 1, 2), ("G", 2, 3), ("A", 3, 4))
    changes = describe_changes(old, parse_chart("[S]\nD Em\nstih\nA F#m\n"))
    assert changes == [
        {"op": "promijenjen", "c": "Em", "old": "G", "line": 2},
        {"op": "dodan", "c": "F#m", "old": None, "line": 4},
    ]


def test_describe_changes_deleted_points_to_previous_line():
    old = _old(("D", 0, 1), ("G", 1, 2), ("A", 2, 3))
    changes = describe_changes(old, parse_chart("D\n\nA\n"))
    assert changes == [{"op": "izbrisan", "c": None, "old": "G", "line": 1}]


def test_describe_changes_respects_transpose():
    old = _old(("C#m", 0, 2), ("G#", 2, 4), transpose=2)
    assert describe_changes(old, parse_chart("Bm F#\n")) == []
