"""Dokument verzije (akordi s tekstom po dijelovima i taktovima): provjera, tekst, prijedlozi, ključ pjesme."""
import pytest

from server.doc import DocError, StaleError, apply_change, song_key, strip_lyrics, validate_doc


def doc():
    return {"format": 1, "tonalitet": "Am", "dijelovi": [
        {"naziv": "Uvod", "instrumental": True, "taktovi": [{"akordi": ["Am"], "tekst": ""}, {"akordi": ["C", "G"], "tekst": ""}]},
        {"naziv": "Strofa 1", "instrumental": False, "taktovi": [{"akordi": ["Am"], "tekst": "Godine prolaze"}]},
    ]}


def test_valid_doc_passes_and_is_normalized():
    d = doc()
    del d["dijelovi"][0]["taktovi"][0]["tekst"]  # tekst je opcionalan
    out = validate_doc(d)
    assert out["dijelovi"][0]["taktovi"][0] == {"akordi": ["Am"], "tekst": ""}
    assert out["tonalitet"] == "Am"


@pytest.mark.parametrize("change, msg", [
    (lambda d: d.update(format=2), "format"),
    (lambda d: d.update(dijelovi=[]), "dio"),
    (lambda d: d["dijelovi"][0].update(naziv=""), "naziv"),
    (lambda d: d["dijelovi"][0].update(taktovi="x"), "taktovi"),
    (lambda d: d["dijelovi"][0]["taktovi"][0].update(akordi=["A m"]), "akord"),
    (lambda d: d["dijelovi"][0]["taktovi"][0].update(akordi=["A" * 20]), "akord"),
    (lambda d: d["dijelovi"][0]["taktovi"][0].update(akordi=[1]), "akord"),
    (lambda d: d["dijelovi"][1]["taktovi"][0].update(tekst="x" * 1001), "tekst"),
    (lambda d: d["dijelovi"][0].update(instrumental="da"), "instrumental"),
    (lambda d: d.update(sekunde=[1, 2]), "ključ"),
    (lambda d: d["dijelovi"][0]["taktovi"].extend([{"akordi": ["C"]}] * 3000), "taktova"),
])
def test_invalid_doc(change, msg):
    d = doc()
    change(d)
    with pytest.raises(DocError, match=msg):
        validate_doc(d)


def test_strip_lyrics_keeps_chords():
    out = strip_lyrics(validate_doc(doc()))
    assert out["dijelovi"][1]["taktovi"][0] == {"akordi": ["Am"], "tekst": ""}
    assert doc()["dijelovi"][1]["taktovi"][0]["tekst"] == "Godine prolaze"


def test_apply_change_replaces_bar_chords():
    d = validate_doc(doc())
    out = apply_change(d, 0, 1, ["C", "G"], ["C", "Em"])
    assert out["dijelovi"][0]["taktovi"][1]["akordi"] == ["C", "Em"]
    assert d["dijelovi"][0]["taktovi"][1]["akordi"] == ["C", "G"]  # original netaknut


def test_apply_change_on_changed_bar_is_stale():
    with pytest.raises(StaleError):
        apply_change(validate_doc(doc()), 0, 1, ["C"], ["D"])


def test_apply_change_outside_doc():
    with pytest.raises(DocError, match="takt"):
        apply_change(validate_doc(doc()), 0, 9, ["C"], ["D"])
    with pytest.raises(DocError, match="dio"):
        apply_change(validate_doc(doc()), 5, 0, ["C"], ["D"])
    with pytest.raises(DocError, match="akord"):
        apply_change(validate_doc(doc()), 0, 0, ["Am"], ["A m"])


def test_song_key_ignores_case_spacing_dashes_and_diacritics():
    k = song_key("Smak", "Ljudi nije fer")
    assert song_key("  smak ", "ljudi  nije FER ") == k
    assert song_key("Bijelo Dugme", "Đurđevdan") == song_key("bijelo dugme", "Djurdjevdan")
    assert song_key("Sinan Sakić", "Još uvek") == song_key("Sinan Sakic", "Jos uvek")
    assert song_key("Smak", "Ljudi nije fer") != song_key("Smak", "Ljudi")
