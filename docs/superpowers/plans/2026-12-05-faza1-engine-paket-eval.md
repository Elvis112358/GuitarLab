# Faza 1: engine kao paket + eval.py, plan implementacije

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Cilj:** Skripte `engine/analyze.py` i `engine/fretboard.py` postaju Python paket s funkcijama i jednom konfiguracijom parametara, a `eval.py` mjeri tačnost akorada i taktova prema `ground_truth/<pjesma>.json`. Izlaz analize ostaje isti kao kod starih skripti.

**Arhitektura:** Prvo se stare skripte pokrenu na sintetičkoj pjesmi (sinusni akordi, bas, melodija, klikovi) i njihov izlaz se spremi kao „zlatni“ JSON. Onda se kod razbije na module (`stems`, `beats`, `chords`, `key`, `notes`, `fretboard`, `pipeline`), svaki sa svojim parametrima iz `engine/config.py`, a testovi traže isti izlaz kao zlatni JSON. `engine/evaluate.py` koristi `mir_eval`.

**Tehnologija:** Python 3.11, numpy, scipy, librosa, soundfile, mir_eval, pytest.

**Spec:** `docs/plan-backend-desktop-trening.md` (dio 3 „Engine postaje paket…“, dio 4 „Mjerenje (eval.py)“, Redoslijed tačka 1).

## Globalna ograničenja
- Python 3.11 u `.venv` (madmom i basic-pitch ne rade na 3.14). Na ovom računaru je samo 3.14, pa: `py install 3.11`.
- Svi tvrdo upisani brojevi iz `engine/analyze.py` i `engine/fretboard.py` prelaze u `engine/config.py` sa **istim zadanim vrijednostima**. Zadana konfiguracija mora dati izlaz jednak starim skriptama (oznake akorada i note tačno, vremena ±0,001 s).
- Format izlaza ostaje kao `analysis_g.json` (ključevi `tempo, key, duration, beats, chords, notes, contour, bass`), da `build_viewer.py` i `web/viewer.html` rade bez izmjena. Novi ključ `engine` (verzija + konfiguracija) se dodaje.
- Audio fajlovi se ne commitaju (`.gitignore` već ima `*.wav`, `*.mp3`, `work/`).
- Poruke korisniku na bosanskom; imena u kodu na engleskom.
- CLI ispisuje UTF-8 (`sys.stdout.reconfigure(encoding="utf-8")`), jer nazivi pjesama imaju č, ć, š, ž, đ.

## Fokus pregleda
1. **Oznake akorada izvan našeg rječnika u ground truth** (Emaj7, E/G#, Bm7, sus4, dim, „H“ i „Hm“ kako se piše kod nas): moraju se pretvoriti u mir_eval oznake; nepoznata oznaka daje grešku s nazivom oznake i pjesme, ne tihu nulu. „H“ znači B. „B“ ostaje B (engleski zapis, kao u aplikaciji). Testovi u Tasku 2.
2. **Folder sa 4 trake** (DSP rezerva: vocals, bass, drums, other, bez guitar/piano) mora raditi; folder bez `vocals.wav` ili `bass.wav` daje jasnu grešku koja imenuje traku. Testovi u Tasku 4.
3. **Nazivi s našim slovima** (`ground_truth/Još uvek seća me sve na tebe.json`, isti folder u `work/`) na Windowsu: čitanje, ispis tabele i CLI bez grešaka kodiranja. Test u Tasku 7.
4. **Različito trajanje** referentnih i prepoznatih akorada (analiza duža ili kraća od ground truth): metrika se računa bez pada, a višak se ne broji kao tačan. Test u Tasku 2.
5. **Pogrešna konfiguracija** (nepoznat ključ, npr. `chords.bass_weigth`, ili pogrešan tip): jasna greška s nazivom ključa, nikad tiho zanemarivanje, jer će agent pisati konfiguracije. Testovi u Tasku 3.
Dodatno: tišina od 2 s (nema udaraca) ne smije srušiti analizu (Task 5).

---

## Struktura fajlova
| Fajl | Odgovornost |
|---|---|
| `pyproject.toml` | pytest postavke (`testpaths = ["tests"]`, `pythonpath = ["."]`) |
| `requirements-core.txt` | numpy, scipy, librosa, soundfile, mir_eval (dovoljno za fazu 1) |
| `requirements.txt` | `-r requirements-core.txt` + demucs-onnx, onnxruntime, basic-pitch, madmom, PyGuitarPro |
| `requirements-dev.txt` | `-r requirements-core.txt` + pytest |
| `tests/legacy/analyze_legacy.py`, `tests/legacy/fretboard_legacy.py` | nepromijenjene kopije starih skripti, samo za zlatni izlaz i poređenje |
| `tests/synth.py` | sintetičke trake s poznatim akordima |
| `tests/make_golden.py` | pokreće stare skripte na sintetičkim trakama → `tests/fixtures/golden_synth.json` |
| `tests/compare_legacy.py` | ručno: stari i novi engine na pravoj pjesmi, ispis razlika |
| `engine/__init__.py`, `engine/__main__.py` | paket i CLI |
| `engine/config.py` | svi parametri |
| `engine/stems.py` | učitavanje traka |
| `engine/beats.py` | tempo i udarci |
| `engine/chords.py` | chroma, šabloni, Viterbi, segmenti akorada |
| `engine/key.py` | tonalitet (Krumhansl) |
| `engine/notes.py` | pyin, segmentacija nota, kontura |
| `engine/fretboard.py` | (prepisan) žica/prag za note |
| `engine/pipeline.py` | spaja sve; `analyze_stems`, `analyze_song` |
| `engine/separate.py`, `engine/separate_dsp.py` | DSP postaje funkcija `separate_dsp(src, out)`; `separate.py` je zove direktno |
| `engine/evaluate.py` | mir_eval metrike, tabela, poređenje |
| `eval.py` | CLI za evaluaciju |

---

### Task 1: Okruženje, sintetička pjesma i zlatni izlaz starih skripti

**Fajlovi:**
- Create: `pyproject.toml`, `requirements-core.txt`, `requirements-dev.txt`, `tests/__init__.py`, `tests/synth.py`, `tests/conftest.py`, `tests/make_golden.py`, `tests/test_synth.py`, `tests/fixtures/golden_synth.json` (generisan)
- Create (kopija, bez izmjena): `tests/legacy/analyze_legacy.py` ← `engine/analyze.py`, `tests/legacy/fretboard_legacy.py` ← `engine/fretboard.py`
- Modify: `requirements.txt` (dodati `-r requirements-core.txt`, ukloniti duplikate)

**Interfejsi:**
- Produces: `make_stems(out_dir: Path, *, six_stems: bool = False, seconds: float = 16.0, sr: int = 22050) -> list[dict]`: piše mono WAV-ove; vraća tačne akorde `[{"c": "Bm", "s": 0.0, "e": 2.0}, …]`.
  - Progresija `Bm, F#, E, D`, svaki 2 s, dvaput (16 s), tempo 120 BPM.
  - `other.wav`: akord kao zbir sinusa (osnovni + 2 harmonika) za tonove trozvuka u oktavi 3–4.
  - `bass.wav`: korijen u oktavi 2.
  - `vocals.wav`: jedna nota po pola sekunde iz akorda (oktava 4), s 0,1 s tišine između.
  - `drums.wav`: kratki šum (20 ms, `np.random.default_rng(0)`) na svakom udarcu.
  - `six_stems=True`: akord ide u `guitar.wav`, a `other.wav` i `piano.wav` su tišina.
- Produces: fixture `synth_stems(tmp_path_factory) -> tuple[Path, list[dict]]` (folder `…/work/stems` i tačni akordi).
- Produces: `tests/fixtures/golden_synth.json` = `analysis_g.json` starih skripti na `make_stems(..., six_stems=False)`.

- [ ] **Step 1:** `py install 3.11`, zatim `py -3.11 -m venv .venv`, `.venv\Scripts\pip install -r requirements-dev.txt`. Očekivano: `python -c "import librosa, mir_eval"` bez greške.
- [ ] **Step 2: test koji pada**, `tests/test_synth.py::test_make_stems_writes_four_tracks`: nakon `make_stems(tmp)` postoje `vocals, bass, drums, other .wav`, trajanje 16 s ±0,01, vraćeno 8 akorada, prvi `{"c":"Bm","s":0.0,"e":2.0}`. Isto za `six_stems=True` sa 6 fajlova.
- [ ] **Step 3:** `pytest tests/test_synth.py -v` → FAIL (`ModuleNotFoundError: tests.synth`).
- [ ] **Step 4:** implementirati `make_stems` u `tests/synth.py`.
- [ ] **Step 5:** `pytest tests/test_synth.py -v` → PASS.
- [ ] **Step 6:** kopirati stare skripte u `tests/legacy/`. Napisati `tests/make_golden.py`: napravi `tmp/work/stems` sa `make_stems`, pokrene `python tests/legacy/analyze_legacy.py tmp/work/stems` pa `python tests/legacy/fretboard_legacy.py tmp/work`, kopira `tmp/work/analysis_g.json` u `tests/fixtures/golden_synth.json`. Pokrenuti ga. Očekivano: fajl postoji, `chords` nije prazan.
- [ ] **Step 7: commit** `git add pyproject.toml requirements*.txt tests; git commit -m "Testovi: sintetička pjesma i zlatni izlaz starih skripti"`

### Task 2: `engine/evaluate.py` i oznake akorada

**Fajlovi:** Create `engine/__init__.py` (prazan, `__version__ = "0.1.0"`), `engine/evaluate.py`, `tests/test_evaluate.py`

**Interfejsi:**
- Produces:
  - `to_mirex(label: str) -> str`: `"Bm"→"B:min"`, `"F#"→"F#:maj"`, `"E7"→"E:7"`, `"N"→"N"`, `"Emaj7"→"E:maj7"`, `"Bm7"→"B:min7"`, `"E/G#"→"E:maj/3"`, `"Asus4"→"A:sus4"`, `"Bdim"→"B:dim"`, `"Hm"→"B:min"`, `"Bb"→"Bb:maj"`. Podržani kvaliteti: `"" m 7 maj7 m7 dim dim7 aug sus2 sus4 6 m6 9 add9`. Ostalo → `ValueError("Nepoznat akord: 'X'")`.
  - `evaluate_chords(ref: list[dict], est: list[dict]) -> dict[str, float]`: ključevi `root`, `majmin`, `sevenths` (mir_eval, težinski po trajanju; `est` se poravna na raspon `ref` kroz `mir_eval.util.adjust_intervals`).
  - `evaluate_beats(ref: list[float], est: list[float]) -> float`: `mir_eval.beat.f_measure`.
  - `evaluate_song(gt: dict, analysis: dict) -> dict[str, float]`: akordi uvijek; `beats` samo ako `gt` ima `"beats"`.
  - `evaluate_dir(gt_dir: Path, pred_dir: Path) -> dict[str, dict[str, float]]`: za svaki `gt_dir/<pjesma>.json` čita `pred_dir/<pjesma>/analysis.json`; dodaje red `"PROSJEK"`. Pjesma bez analize → `FileNotFoundError` s nazivom pjesme.
  - `format_table(results: dict[str, dict[str, float]]) -> str`: kolone `Pjesma | Korijen | Dur/mol | Septakordi | Taktovi`, postoci s jednom decimalom.
  - `compare(before: dict, after: dict) -> str`: ista tabela s „prije → poslije (±Δ)“ po ćeliji.
- Format `ground_truth/<pjesma>.json`: `{"song": str, "chords": [{"c": str, "s": float, "e": float}], "beats": [float] (opcionalno)}`.

- [ ] **Step 1: testovi koji padaju** u `tests/test_evaluate.py`:
  - `test_to_mirex_table`: svi parovi iz interfejsa iznad.
  - `test_to_mirex_unknown_raises`: `to_mirex("Xyz")` → `ValueError` koji sadrži `'Xyz'`.
  - `test_perfect_prediction`: `evaluate_chords(ref, ref)` → svi ključevi `== 1.0`.
  - `test_half_wrong`: ref `Bm 0–2, F# 2–4`, est `Bm 0–2, C 2–4` → `majmin == 0.5`.
  - `test_root_vs_quality`: ref `E7 0–2`, est `E 0–2` → `root == 1.0`, `majmin == 1.0`, `sevenths == 0.0`.
  - `test_duration_mismatch`: ref 0–4 s, est `Bm 0–6` (ref je Bm 0–4) → `majmin == 1.0`; est `Bm 0–2` → `majmin == 0.5`.
  - `test_compare_shows_delta`: `compare({"a":{"majmin":0.5}}, {"a":{"majmin":0.75}})` sadrži `"50.0 → 75.0 (+25.0)"`.
- [ ] **Step 2:** `pytest tests/test_evaluate.py -v` → FAIL (import).
- [ ] **Step 3:** implementirati `engine/evaluate.py` (parsiranje: regex `^([A-H])([#b]?)(.*?)(?:/([A-H][#b]?))?$`, `H`→`B`; bas iza `/` u interval od korijena preko `mir_eval.chord.pitch_class_to_semitone`).
- [ ] **Step 4:** `pytest tests/test_evaluate.py -v` → PASS.
- [ ] **Step 5: commit** `git commit -m "engine.evaluate: mir_eval metrike za akorde i taktove"`

### Task 3: `engine/config.py`

**Fajlovi:** Create `engine/config.py`, `tests/test_config.py`

**Interfejsi (dataclasses, zadane vrijednosti = stari kod):**
- `BeatParams`: `start_bpm=125.0`
- `ChordParams`: `bins_per_octave=36`, `bass_mix=0.5` (udio basa u chromi), `bass_fmin="E1"`, `bass_octaves=3`, `qualities={"": [0,4,7], "m": [0,3,7], "7": [0,4,7,10]}`, `root_boost=0.5`, `bass_weight=0.25`, `seventh_penalty=0.04`, `softmax_scale=12.0`, `self_transition=0.85`, `silence_ratio=0.05`
- `NoteParams`: `fmin, fmax, hop, frame_length, min_prob, pitch_tol, max_gap, min_dur, follow_pitch: bool` (melodija prati medijan visine, bas zadržava prvu)
  - melodija: `110, 900, 512, 2048, 0.25, 0.6, 0.06, 0.08, True`
  - bas: `35, 260, 256, 4096, 0.2, 0.7, 0.05, 0.07, False`
- `FretParams`: `tuning=[40,45,50,55,59,64]`, `max_fret=17`, `melody_pref=7`, `bass_pref=2`, `open_penalty=0.6`, `open_penalty_above=4`, `pref_weight=0.5`, `bass_min_midi=28`
- `AnalysisConfig`: `sr=22050`, `hop=512`, `contour_step=2`, `beats`, `chords`, `melody: NoteParams`, `bass: NoteParams`, `fret`
- `AnalysisConfig.from_dict(d: dict) -> AnalysisConfig` (djelimično: samo navedeni ključevi mijenjaju zadane), `to_dict() -> dict`, `load_config(path: Path | None) -> AnalysisConfig` (`None` → zadana).

- [ ] **Step 1: testovi koji padaju:**
  - `test_defaults_match_legacy`: `AnalysisConfig().chords.self_transition == 0.85`, `.melody.min_prob == 0.25`, `.bass.hop == 256`, `.fret.tuning == [40,45,50,55,59,64]`.
  - `test_partial_override`: `from_dict({"chords": {"bass_weight": 0.4}})` → `bass_weight == 0.4`, `self_transition == 0.85`.
  - `test_roundtrip`: `AnalysisConfig.from_dict(cfg.to_dict()) == cfg`.
  - `test_unknown_key_raises`: `from_dict({"chords": {"bass_weigth": 1}})` → `ValueError` koji sadrži `"chords.bass_weigth"`.
  - `test_wrong_type_raises`: `from_dict({"chords": {"self_transition": "visoko"}})` → `ValueError` koji sadrži `"chords.self_transition"`.
- [ ] **Step 2:** `pytest tests/test_config.py -v` → FAIL.
- [ ] **Step 3:** implementirati (provjera tipa prema `dataclasses.fields`; int je dozvoljen za float).
- [ ] **Step 4:** `pytest tests/test_config.py -v` → PASS.
- [ ] **Step 5: commit** `git commit -m "engine.config: parametri analize na jednom mjestu"`

### Task 4: `engine/stems.py` i `engine/beats.py`

**Fajlovi:** Create `engine/stems.py`, `engine/beats.py`, `tests/test_stems_beats.py`

**Interfejsi:**
- Consumes: `AnalysisConfig`, `BeatParams` (Task 3), `make_stems` (Task 1).
- Produces:
  - `@dataclass Stems: vocals, bass, drums, other, mix: np.ndarray; sr: int; duration: float`. `other` = other + guitar + piano (koje postoje), sve skraćeno na najkraću od četiri obavezne; `mix` = zbir.
  - `load_stems(stem_dir: Path, sr: int) -> Stems`; nedostaje `vocals/bass/drums/other` → `FileNotFoundError` s nazivom trake (npr. `"Nedostaje traka: vocals.wav"`).
  - `@dataclass Beats: tempo: float; frames: np.ndarray; times: np.ndarray`
  - `track_beats(mix: np.ndarray, sr: int, hop: int, p: BeatParams) -> Beats`

- [ ] **Step 1: testovi koji padaju:**
  - `test_load_four_stems` i `test_load_six_stems`: `duration` 16 ±0,05; za šest traka `other` nije tišina (akord iz `guitar.wav` je pripojen).
  - `test_missing_vocals`: obrisati `vocals.wav` → `FileNotFoundError` koji sadrži `"vocals.wav"`.
  - `test_tempo_synth`: `track_beats` na sintetičkoj → `tempo` između 115 i 125, `times` jednak `golden["beats"]` ±0,001.
- [ ] **Step 2:** pytest → FAIL. **Step 3:** implementirati (logika iz `tests/legacy/analyze_legacy.py` redovi 4–13). **Step 4:** pytest → PASS.
- [ ] **Step 5: commit** `git commit -m "engine: učitavanje traka i udarci kao funkcije"`

### Task 5: `engine/chords.py` i `engine/key.py`

**Fajlovi:** Create `engine/chords.py`, `engine/key.py`, `tests/test_chords.py`

**Interfejsi:**
- Consumes: `Stems`, `Beats` (Task 4), `ChordParams` (Task 3), `evaluate_chords` (Task 2).
- Produces:
  - `compute_chroma(st: Stems, hop: int, p: ChordParams) -> tuple[np.ndarray, np.ndarray]` (chroma, bas chroma). Odvojeno da agent u fazi 3 može keširati chromu i mijenjati samo parametre prepoznavanja.
  - `chord_templates(p: ChordParams) -> tuple[np.ndarray, list[tuple[str, int]]]` (šabloni, (oznaka, korijen)); kazna za septakord ide na kvalitet `"7"`, ne na svaki treći red.
  - `recognize_chords(chroma: np.ndarray, bass_chroma: np.ndarray, beats: Beats, duration: float, p: ChordParams) -> list[dict]` (`{"c","s","e"}`, vremena zaokružena na 3 decimale).
  - `estimate_key(chroma: np.ndarray) -> str` (npr. `"Bm"`).

- [ ] **Step 1: testovi koji padaju:**
  - `test_matches_golden`: akordi sa zadanom konfiguracijom == `golden["chords"]` (oznake tačno, vremena ±0,001); `estimate_key == golden["key"]`.
  - `test_synth_accuracy`: `evaluate_chords(truth, recognized)["majmin"] >= 0.9`.
  - `test_silence_no_crash`: 2 s tišine u sve četiri trake → `recognize_chords` vraća listu (prazna ili samo `"N"`), bez izuzetka.
  - `test_param_changes_output`: `self_transition=0.2` daje drugačiji ili jednak broj segmenata bez greške (parametar zaista stiže do Viterbija: broj segmenata `>=` onog sa 0,85).
- [ ] **Step 2:** FAIL. **Step 3:** implementirati (logika iz legacy redova 14–42). **Step 4:** PASS.
- [ ] **Step 5: commit** `git commit -m "engine: akordi i tonalitet kao funkcije s parametrima"`

### Task 6: `engine/notes.py` i `engine/fretboard.py`

**Fajlovi:** Create `engine/notes.py`; Modify (prepisati) `engine/fretboard.py`; Test `tests/test_notes_fretboard.py`

**Interfejsi:**
- Consumes: `NoteParams`, `FretParams` (Task 3).
- Produces:
  - `@dataclass PitchTrack: times, midi, voiced, prob: np.ndarray`
  - `pitch_track(y: np.ndarray, sr: int, p: NoteParams) -> PitchTrack` (librosa.pyin)
  - `segment_notes(tr: PitchTrack, sr: int, p: NoteParams) -> list[dict]` (`{"s","e","p"}`; `e` += `p.hop/sr`; `follow_pitch` bira da li se centar note ažurira medijanom)
  - `contour(tr: PitchTrack, p: NoteParams, step: int) -> list[list]` (`[t, midi ili None]`)
  - `fold_bass(notes: list[dict], min_midi: int) -> None` (podiže za oktavu dok je ispod)
  - `assign_positions(notes: list[dict], pref: int, p: FretParams) -> list[dict | None]` (`{"str","fret","gp"}`)
  - Stara `onset_detect` u fretboard skripti se nigdje ne koristi i ne prenosi se.

- [ ] **Step 1: testovi koji padaju:**
  - `test_melody_matches_golden`: note i kontura s vokala == `golden["notes"]` (bez `str/fret/gp`) i `golden["contour"]`.
  - `test_bass_matches_golden`: bas note poslije `fold_bass` + `assign_positions(pref=2)` == `golden["bass"]`.
  - `test_positions_matches_golden`: `assign_positions(melodija, pref=7)` daje `str/fret/gp` iz `golden["notes"]`.
  - `test_out_of_range_note`: nota MIDI 100 → pozicija unutar `max_fret`, ili `None`, bez izuzetka.
- [ ] **Step 2:** FAIL. **Step 3:** implementirati (legacy analyze redovi 44–63, fretboard redovi 5–41). **Step 4:** PASS.
- [ ] **Step 5: commit** `git commit -m "engine: note, kontura i pozicije na vratu kao funkcije"`

### Task 7: `pipeline`, CLI, `separate_dsp` kao funkcija, `eval.py`, dokumentacija

**Fajlovi:**
- Create `engine/pipeline.py`, `engine/__main__.py`, `eval.py`, `tests/test_pipeline_cli.py`, `tests/compare_legacy.py`
- Modify `engine/separate_dsp.py` (sav kod u `separate_dsp(src: Path, out: Path) -> dict[str, Path]`, s `if __name__ == "__main__"`), `engine/separate.py` (zove `separate_dsp` direktno, bez subprocess-a i preimenovanja; DSP piše odmah engleske nazive), Delete `engine/analyze.py`
- Modify `README.md` (odjeljak „Pokretanje“), `CLAUDE.md` (kratko: paket, `python -m engine`, `eval.py`, format ground truth)

**Interfejsi:**
- Consumes: sve iz Taskova 2–6.
- Produces:
  - `analyze_stems(stem_dir: Path, cfg: AnalysisConfig) -> dict`: isti ključevi kao `analysis_g.json` + `"engine": {"version": __version__, "config": cfg.to_dict()}`.
  - `analyze_song(song: Path, work: Path, cfg: AnalysisConfig) -> Path`: razdvajanje u `work/stems` (preskače ako trake već postoje), pa `work/analysis.json`.
  - CLI: `python -m engine analyze <pjesma.mp3> --work <folder> [--config cfg.json]` i `python -m engine analyze-stems <stems> [--config cfg.json]` (piše `<stems>/../analysis.json`).
  - CLI: `python eval.py --gt ground_truth --pred work [--save rez.json]` ispisuje `format_table`; `python eval.py compare prije.json poslije.json` ispisuje `compare`.

- [ ] **Step 1: testovi koji padaju:**
  - `test_analyze_stems_matches_golden`: `analyze_stems` bez ključa `engine` == golden (oznake tačno, vremena ±0,001).
  - `test_engine_key_has_config`: `result["engine"]["config"]["chords"]["self_transition"] == 0.85`.
  - `test_cli_unicode`: folder `tmp/Još uvek seća me/stems` sa sintetičkim trakama; `subprocess.run([sys.executable, "-m", "engine", "analyze-stems", …])` → returncode 0, `analysis.json` postoji. Zatim `ground_truth/Još uvek seća me.json` iz `truth` i `python eval.py --gt … --pred …` → returncode 0, izlaz sadrži `"Još uvek seća me"` i `"PROSJEK"`.
  - `test_cli_bad_config`: `--config` s nepoznatim ključem → returncode ≠ 0, stderr sadrži naziv ključa.
- [ ] **Step 2:** FAIL. **Step 3:** implementirati. **Step 4:** `pytest -v` (svi testovi) → PASS.
- [ ] **Step 5:** `tests/compare_legacy.py <stems_folder>`: pokrene legacy skripte i `analyze_stems` na istom folderu i ispiše razlike (ili „Isto“). Pokrenuti na pravoj pjesmi „Još uvek seća me sve na tebe“ (Elvis daje putanju do `work/stems` ili mp3). Očekivano: „Isto“.
- [ ] **Step 6:** `python build_viewer.py work/analysis.json out/index.html` → stranica radi s novim izlazom (otvoriti, učitati mp3, akordi i vrat se kreću).
- [ ] **Step 7: commit** `git commit -m "engine kao paket: pipeline, CLI, eval.py"`

---

## Provjera na kraju faze
- `pytest -v` zeleno na Pythonu 3.11.
- `tests/compare_legacy.py` na pravoj pjesmi ispiše „Isto“.
- `python eval.py --gt ground_truth --pred work` s jednim ručno napisanim `ground_truth` (npr. prvih 30 s testne pjesme) ispiše tabelu.
