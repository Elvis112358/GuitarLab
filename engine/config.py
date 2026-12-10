"""Svi parametri analize na jednom mjestu. Zadane vrijednosti su iste kao u prvom prototipu."""
import dataclasses
import json
import typing
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class BeatParams:
    start_bpm: float = 125.0


@dataclass
class ChordParams:
    bins_per_octave: int = 36
    bass_mix: float = 0.5           # udio bas trake u harmonskoj chromi
    bass_fmin: str = "E1"
    bass_octaves: int = 3
    qualities: dict[str, list[int]] = field(default_factory=lambda: {"": [0, 4, 7], "m": [0, 3, 7], "7": [0, 4, 7, 10]})
    root_boost: float = 0.5
    bass_weight: float = 0.25
    seventh_penalty: float = 0.04
    softmax_scale: float = 20.0       # v1: 12
    self_transition: float = 0.85
    key_penalty: float = 0.1          # v1: 0; akordi van tonaliteta pjesme (iz ocjena akorada) gube ovoliko
    key_third_gate: float = 0.125     # v2: 0; akord van tonaliteta kome se terca jasno čuje (vlastita − tuđa terca,
                                      # u odnosu na korijen, kroz pjesmu) ne gubi ništa (Sinanov E dur)
    silence_ratio: float = 0.05
    tuning_from_mix: bool = True      # v1–v3: False (štim akordne chrome iz same akordne trake); v4: iz cijelog mixa,
                                      # jer pratnja zna zavarati procjenu (Hanka: −0,29 umjesto +0,2 polutona, C → Cm)


@dataclass
class NoteParams:
    fmin: float = 110.0
    fmax: float = 900.0
    hop: int = 512
    frame_length: int = 2048
    min_prob: float = 0.25
    pitch_tol: float = 0.6
    max_gap: float = 0.06
    min_dur: float = 0.08
    follow_pitch: bool = True       # centar note prati medijan (melodija) ili ostaje prva visina (bas)
    nesigurno: float = 0.4          # player prigušuje notu kojoj je sigurnost c ispod ovoga (samo vokal; Elvis 2026-12-10: 0,5 → 0,4)


def _bass_notes() -> NoteParams:
    return NoteParams(fmin=35.0, fmax=260.0, hop=256, frame_length=4096, min_prob=0.2,
                      pitch_tol=0.7, max_gap=0.05, min_dur=0.07, follow_pitch=False)


@dataclass
class FretParams:
    tuning: list[int] = field(default_factory=lambda: [40, 45, 50, 55, 59, 64])  # E2 A2 D3 G3 B3 E4
    max_fret: int = 17
    melody_pref: int = 7
    bass_pref: int = 2
    open_penalty: float = 0.6
    open_penalty_above: int = 4
    pref_weight: float = 0.5        # samo stari pohlepni raspored (assign_positions_greedy)
    bass_min_midi: int = 28
    # raspored Viterbijem preko položaja ruke (faza 11 B)
    span: int = 4                   # najveći raspon pritisnutih pragova u hvatu
    span_high: int = 5              # isto, kad je hvat od span_high_from praga naviše
    span_high_from: int = 12
    chord_window: float = 0.03      # note čiji su počeci ovoliko blizu zvuče zajedno (jedan hvat)
    shift_weight: float = 1.0       # trošak pomaka ruke po pragu
    shift_rest: float = 0.5         # pauza (s) poslije koje se ruka premješta jeftinije
    rest_factor: float = 0.3
    stretch_weight: float = 0.3     # trošak raspona hvata
    skip_weight: float = 0.5        # trošak preskočene žice unutar hvata
    hold_pref_weight: float = 0.2   # sklonost položaju pref (lead: niske pozicije; mjereno na GP trakama)
    lead_pref: int = 1              # GP gitare: 1 → 85,8 % iste žice i praga (7 → 61,5 %)
    ritam_pref: int = 1             # Ritam gitara: hvatovi su najčešće u prvoj poziciji
    lead_max_fret: int = 22
    max_options: int = 40           # najviše hvatova po događaju


@dataclass
class VocalParams:
    """Prijedlog instrumentalnih dijelova (solo) iz vokalne trake; podešava ga agent za trening."""
    hop: int = 2048
    ref_percentile: float = 90.0   # glasnoća pjevanja u pjesmi: ovaj percentil dB vokalne trake
    quiet_db: float = 15.0         # medijan dijela bar ovoliko ispod glasnoće pjevanja
    active_db: float = 12.0        # okvir „pjeva se“ kad je najviše ovoliko ispod glasnoće pjevanja
    max_active: float = 0.3        # i takvih okvira u dijelu ima manje od ovog udjela


@dataclass
class GuitarNoteParams:
    """Note gitare (sloj Lead gitara): basic-pitch na gitarskoj traci (tools/note_gitare.py), pa čišćenje (engine/lead.py)."""
    onset_threshold: float = 0.5   # basic-pitch: prag početka note
    frame_threshold: float = 0.3   # basic-pitch: prag okvira note
    min_note_ms: float = 80.0      # basic-pitch: najkraća nota
    fmin_midi: int = 40            # E2, najniža nota gitare
    fmax_midi: int = 86            # D6, 22. prag visoke e žice
    merge_gap: float = 0.03        # dvije note istog tona s manjim razmakom postaju jedna
    min_amp: float = 0.1           # slabije note se odbacuju
    max_poly: int = 6              # najviše toliko istovremenih nota (šest žica)
    ref_percentile: float = 95.0   # sigurnost c = amplituda / ovaj percentil amplituda pjesme
    nesigurno: float = 0.5         # player prigušuje notu kojoj je c ispod ovoga


@dataclass
class SplitParams:
    """Podjela nota gitare na Lead i Ritam (engine/gitare.py): osobine po noti, pa Viterbi po frazama."""
    chord_window: float = 0.03     # note koje počnu ovoliko zajedno su jedan događaj (hvat)
    ritam_poly: int = 3            # hvat s ovoliko ili više nota je ritam
    top_gap: int = 5               # najviša nota hvata može biti lead kad je bar ovoliko polutonova iznad druge
    fraza_gap: float = 0.6         # veći razmak između događaja je nova fraza (promjena uloge jeftinija)
    switch_cost: float = 3.0       # cijena promjene uloge unutar fraze
    w_poly: float = 2.0
    w_height: float = 1.0
    w_chord_tone: float = 1.0
    w_repeat: float = 1.0
    w_fast: float = 1.0
    fast_ioi: float = 0.18         # brze pojedinačne note (razmak ispod ovoga) su lead
    min_lead_share: float = 0.05   # manje lead nota od ovog udjela: pjesma nema lead dionicu, sve je ritam


@dataclass
class StereoParams:
    """Stereo razdvajanje gitara po panorami (tools/gitare_stereo.py): samo kad su gitare lijevo i desno."""
    max_corr: float = 0.6          # korelacija lijevog i desnog kanala ispod ovoga: snimak je širok
    min_peak_gap: float = 0.4      # dva vrha panorame (skala −1 lijevo … 1 desno) bar ovoliko razmaknuta
    min_side_share: float = 0.1    # svaka strana nosi bar ovoliki udio energije gitare (Elvis 2026-12-10: 0,15 → 0,1)
    n_fft: int = 2048
    hop: int = 512
    steepness: float = 10.0        # strmina meke maske oko granice panorame


@dataclass
class AnalysisConfig:
    sr: int = 22050
    hop: int = 512
    contour_step: int = 2
    beats: BeatParams = field(default_factory=BeatParams)
    chords: ChordParams = field(default_factory=ChordParams)
    melody: NoteParams = field(default_factory=NoteParams)
    bass: NoteParams = field(default_factory=_bass_notes)
    fret: FretParams = field(default_factory=FretParams)
    vocal: VocalParams = field(default_factory=VocalParams)
    guitar: GuitarNoteParams = field(default_factory=GuitarNoteParams)
    split: SplitParams = field(default_factory=SplitParams)
    stereo: StereoParams = field(default_factory=StereoParams)

    @classmethod
    def from_dict(cls, d: dict) -> "AnalysisConfig":
        cfg = cls()
        _apply(cfg, d, "")
        _validate(cfg)
        return cfg

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


def load_config(path: Path | None) -> AnalysisConfig:
    if path is None:
        return AnalysisConfig()
    from engine.jsonio import read_json

    return AnalysisConfig.from_dict(read_json(path))


def _type_ok(value, tp) -> bool:
    if tp is float:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if tp is int:
        return isinstance(value, int) and not isinstance(value, bool)
    origin, args = typing.get_origin(tp), typing.get_args(tp)
    if origin is list:
        return isinstance(value, list) and all(_type_ok(v, args[0]) for v in value)
    if origin is dict:
        return isinstance(value, dict) and all(_type_ok(k, args[0]) and _type_ok(v, args[1]) for k, v in value.items())
    return isinstance(value, tp)


def _check(ok: bool, name: str, rule: str) -> None:
    if not ok:
        raise ValueError(f"Parametar '{name}' {rule}")


def _validate(cfg: "AnalysisConfig") -> None:
    import librosa

    for name in ("sr", "hop", "contour_step"):
        _check(getattr(cfg, name) > 0, name, "mora biti veći od 0")
    c = cfg.chords
    for name in ("self_transition", "silence_ratio"):
        _check(0 <= getattr(c, name) <= 1, f"chords.{name}", "mora biti između 0 i 1")
    for name in ("bins_per_octave", "bass_octaves", "softmax_scale"):
        _check(getattr(c, name) > 0, f"chords.{name}", "mora biti veći od 0")
    _check(c.key_penalty >= 0, "chords.key_penalty", "ne smije biti manji od 0")
    _check(c.key_third_gate >= 0, "chords.key_third_gate", "ne smije biti manji od 0")
    _check(bool(c.qualities), "chords.qualities", "ne smije biti prazan")
    try:
        librosa.note_to_hz(c.bass_fmin)
    except Exception:
        raise ValueError(f"Parametar 'chords.bass_fmin' nije naziv note: {c.bass_fmin!r}") from None
    for part in ("melody", "bass"):
        n = getattr(cfg, part)
        _check(0 <= n.min_prob <= 1, f"{part}.min_prob", "mora biti između 0 i 1")
        _check(0 < n.fmin < n.fmax, f"{part}.fmin", f"mora biti veći od 0 i manji od {part}.fmax")
        for name in ("hop", "frame_length"):
            _check(getattr(n, name) > 0, f"{part}.{name}", "mora biti veći od 0")
    v = cfg.vocal
    _check(v.hop > 0, "vocal.hop", "mora biti veći od 0")
    _check(0 < v.ref_percentile <= 100, "vocal.ref_percentile", "mora biti između 0 i 100")
    _check(0 <= v.max_active <= 1, "vocal.max_active", "mora biti između 0 i 1")
    f = cfg.fret
    _check(len(f.tuning) > 0, "fret.tuning", "ne smije biti prazan")
    _check(f.max_fret > 0, "fret.max_fret", "mora biti veći od 0")
    _check(f.span > 0, "fret.span", "mora biti veći od 0")
    _check(f.span_high >= f.span, "fret.span_high", "ne smije biti manji od fret.span")
    _check(f.chord_window >= 0, "fret.chord_window", "ne smije biti manji od 0")
    _check(f.max_options > 0, "fret.max_options", "mora biti veći od 0")
    _check(f.lead_max_fret >= f.max_fret, "fret.lead_max_fret", "ne smije biti manji od fret.max_fret")
    for name in ("shift_weight", "shift_rest", "rest_factor", "stretch_weight", "skip_weight", "hold_pref_weight",
                 "open_penalty"):
        _check(getattr(f, name) >= 0, f"fret.{name}", "ne smije biti manji od 0")
    g = cfg.guitar
    for name in ("onset_threshold", "frame_threshold", "nesigurno"):
        _check(0 <= getattr(g, name) <= 1, f"guitar.{name}", "mora biti između 0 i 1")
    _check(0 <= cfg.melody.nesigurno <= 1, "melody.nesigurno", "mora biti između 0 i 1")
    _check(g.min_note_ms >= 0, "guitar.min_note_ms", "ne smije biti manji od 0")
    _check(0 < g.fmin_midi < g.fmax_midi, "guitar.fmin_midi", "mora biti veći od 0 i manji od guitar.fmax_midi")
    _check(g.merge_gap >= 0 and g.min_amp >= 0, "guitar.merge_gap", "merge_gap i min_amp ne smiju biti manji od 0")
    _check(g.max_poly > 0, "guitar.max_poly", "mora biti veći od 0")
    _check(0 < g.ref_percentile <= 100, "guitar.ref_percentile", "mora biti između 0 i 100")
    s = cfg.split
    _check(s.ritam_poly >= 2, "split.ritam_poly", "mora biti bar 2")
    _check(0 <= s.min_lead_share <= 1, "split.min_lead_share", "mora biti između 0 i 1")
    for name in ("chord_window", "fraza_gap", "switch_cost", "w_poly", "w_height", "w_chord_tone", "w_repeat",
                 "w_fast", "fast_ioi"):
        _check(getattr(s, name) >= 0, f"split.{name}", "ne smije biti manji od 0")
    so = cfg.stereo
    _check(-1 <= so.max_corr <= 1, "stereo.max_corr", "mora biti između −1 i 1")
    _check(0 < so.min_peak_gap <= 2, "stereo.min_peak_gap", "mora biti između 0 i 2")
    _check(0 <= so.min_side_share <= 0.5, "stereo.min_side_share", "mora biti između 0 i 0,5")
    _check(so.n_fft > 0 and so.hop > 0 and so.steepness > 0, "stereo", "n_fft, hop i steepness moraju biti veći od 0")


def _apply(obj, d: dict, prefix: str) -> None:
    if not isinstance(d, dict):
        raise ValueError(f"Konfiguracija '{prefix.rstrip('.') or '(korijen)'}' mora biti objekat")
    hints = typing.get_type_hints(type(obj))
    for key, value in d.items():
        name = prefix + key
        if key not in hints:
            raise ValueError(f"Nepoznat parametar: '{name}'")
        tp = hints[key]
        if dataclasses.is_dataclass(tp):
            _apply(getattr(obj, key), value, name + ".")
        elif not _type_ok(value, tp):
            raise ValueError(f"Parametar '{name}' mora biti {getattr(tp, '__name__', tp)}, a dobio je {value!r}")
        else:
            setattr(obj, key, float(value) if tp is float else value)
