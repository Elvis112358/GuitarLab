# Faza 11 (B): Vokal, Lead gitara, raspored po mjeri ruke, GP referenca — plan implementacije

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sloj Melodija postaje Vokal, dodaje se polifona Lead gitara (basic-pitch, ONNX) s prigušenim nesigurnim notama, raspored na vratu ide Viterbijem preko položaja ruke, a GP fajlovi iz `training/batch2/` dobijaju vremena u snimku i služe kao mjera.

**Architecture:** Novi alati rade kao posebni procesi: `tools/note_gitare.py` u `.venv-sep`, a `tools/gp_citaj.py`, `tools/gp_poravnaj.py` i `tools/mjeri_note.py` u `.venv`. Engine čita njihov izlaz iz `work/<pjesma>/`, čisti note i raspoređuje ih (`engine/fretboard.py`, `engine/lead.py`). Player dobija ključeve `lead`, `nesigurno` i (samo admin) `gp`. Frontend mijenja slojeve na jednom mjestu (`app/src/lib/player/layers.ts`).

**Tech Stack:** Python 3.11 (numpy, librosa, PyGuitarPro, mir_eval, basic-pitch 0.4 preko onnxruntime), Svelte 5 + TypeScript (vitest).

**Spec:** `docs/superpowers/specs/2026-12-09-faza11b-vokal-lead-vrat-design.md`

## Global Constraints
- Radi se u worktreeju `C:\Code\GuitarLab\.claude\worktrees\faza11b-vrat` na grani `faza11b-vrat`. Python je `C:\Code\GuitarLab\.venv\Scripts\python.exe` (worktree nema svoj `.venv`), a `.venv-sep` je `C:\Code\GuitarLab\.venv-sep`.
- Testovi: `C:\Code\GuitarLab\.venv\Scripts\python -m pytest` iz worktreeja; `npm test` u `app/`, a ako worktree nema `node_modules`, privremeni junction na `C:\Code\GuitarLab\app\node_modules`, koji se na kraju briše s `cmd /c rmdir`.
- Commit se radi poslije svakog zadatka, samo na ovoj grani. Spajanje u `main` ide samo uz Elvisovo odobrenje, a push nikad.
- GP sadržaj (note, žice, pragovi, vremena taktova) ide samo u `work/` i nikad se ne commituje. U git smiju samo nazivi traka (`docs/trening-modela/gp-trake.json`) i brojke mjera.
- Sinan nikad ne ulazi u mjere ni učenje. Audio ne ide na server.
- Bez TensorFlowa u `.venv-sep`. numpy u `.venv-sep` ostaje 2.x. Rezerva je `.venv-pitch` (numpy 1.26 + onnxruntime), a puni TensorFlow (`.venv-pitch-tf`, samo admin) tek uz Elvisovo „da“.
- Model za akorde (v4) se ne mijenja. `test_latest_version_equals_defaults` mora i dalje prolaziti.
- Tekstovi u programu su na bosanskom/hrvatskom/srpskom, kao postojeći.
- Boje: Vokal `#FF8A3D`, Lead gitara `#E8C547`, Bas `#4FC3D9`. GP referenca je neutralna (`var(--muted)`).
- Lead gitara ide od E2 (40) do D6 (86), s `lead_max_fret = 22`. Vokal i Bas ostaju na `max_fret = 17`.

## Review Focus
1. **Stari `analysis.json`** bez `lead`, `c` i `nesigurno`: player radi, Lead pokazuje poruku, a sve note se crtaju kao sigurne (Task 6).
2. **Sačuvan sloj `"melodija"` u localStorage** (`guitarlab.vrat`) postaje `"vokal"`, ne `"akordi"` (Task 6).
3. **Gust polifoni događaj** (8 nota u 30 ms, ili note bez hvata u rasponu): izbacuju se najslabije, ne pada cijeli događaj, i nema izuzetka (Task 2).
4. **GP s ponavljanjima i alternativnim završecima** (Valentino, Haris): broj odsviranih taktova je tačan, a vrijeme raste monotono (Task 3).
5. **Pjesma bez basic-pitcha ili bez gitarske trake:** analiza i dalje uspije, korak `gitara` se preskoči s porukom u logu, a ne s greškom posla (Task 8).

---

### Task 1: Proba basic-pitcha (ONNX, bez TensorFlowa)

**Files:**
- Create: `docs/trening-modela/note-i-vrat.md` (sekcija „Proba basic-pitcha“)
- Create (scratch, ne commituje se): `C:\Users\Elvis\AppData\Local\Temp\claude\s\404083057317\scratchpad\bp_proba.py`

**Interfaces:**
- Produces: odluku u kojem okruženju radi basic-pitch (`.venv-sep` ili `.venv-pitch`) i potvrdu da `basic_pitch.inference.predict(path, model_or_model_path=ICASSP_2022_MODEL_PATH, onset_threshold=…, frame_threshold=…, minimum_note_length=…, minimum_frequency=…, maximum_frequency=…)` vraća `(model_output, midi_data, note_events)`, gdje je `note_events` lista `(start_s, end_s, midi, amplitude, bends)`.

- [ ] **Step 1:** Instalacija: `uv pip install -p C:\Code\GuitarLab\.venv-sep\Scripts\python.exe --no-deps basic-pitch==0.4.0`, pa `uv pip install -p … pretty_midi resampy mir_eval` (bez numpy pina). Provjeriti s `uv pip list` da je numpy i dalje 2.x i da nema tensorflowa.
- [ ] **Step 2:** U scratch skripti pokrenuti `predict` na `C:\Code\GuitarLab\work\batch2\Gibonni - Libar\stems_model\guitar.wav` s ONNX modelom. Izmjeriti vrijeme, broj nota i raspon amplitude. Očekivano: radi bez importa tensorflowa (`"tensorflow" not in sys.modules`).
- [ ] **Step 3:** Ako Step 2 padne zbog numpy 2: napraviti `C:\Code\GuitarLab\.venv-pitch` (`uv venv -p 3.11`, `uv pip install basic-pitch==0.4.0 --no-deps numpy==1.26.4 onnxruntime librosa scipy pretty_midi resampy mir_eval soundfile`) i ponoviti. Ako ni to ne radi, zaustaviti se i pitati Elvisa za TensorFlow rezervu.
- [ ] **Step 4:** Nalaz upisati u `docs/trening-modela/note-i-vrat.md`: okruženje, verzije, vrijeme na Libru, broj nota. Ako je izabran `.venv-pitch`, dodati ga u `.gitignore` i zapisati to u Task 8.
- [ ] **Step 5:** Commit: `git add docs/trening-modela/note-i-vrat.md .gitignore` i `git commit -m "proba: basic-pitch preko ONNX-a bez TensorFlowa"`.

### Task 2: Raspored na vratu Viterbijem (`engine/fretboard.py`)

**Files:**
- Modify: `engine/config.py` (`FretParams`, `_validate`)
- Modify: `engine/fretboard.py`
- Modify: `tests/test_notes_fretboard.py` (golden testovi zovu `assign_positions_greedy`)
- Create: `tests/test_fretboard_viterbi.py`

**Interfaces:**
- Produces:
  - `assign_positions_greedy(notes, pref, p) -> list[dict | None]`: dosadašnji `assign_positions`, preimenovan i nepromijenjen.
  - `assign_positions(notes: list[dict], pref: int, p: FretParams, *, max_fret: int | None = None, tuning: list[int] | None = None, fold: bool = True) -> list[dict | None]`: Viterbi. Vraća po noti `{"str", "fret", "gp"}` ili `None`, istim redom kao ulaz. Nota može imati `c` (nedostaje = 1.0), a manji `c` se prvi izbacuje. `fold=True` premješta oktave kao danas, a `fold=False` (Lead) nemoguću notu ostavlja `None`.
  - `hand_position(frets: list[int], prev: int) -> int`: najniži pritisnuti prag, ili `prev` ako su sve žice prazne.
  - Novi `FretParams` (zadane vrijednosti):
    - `span=4`, `span_high=5`, `span_high_from=12`;
    - `chord_window=0.03`;
    - `shift_weight=1.0`, `shift_rest=0.5`, `rest_factor=0.3`;
    - `stretch_weight=0.3`, `skip_weight=0.5`;
    - `hold_pref_weight=0.1`, `lead_pref=7`, `lead_max_fret=22`;
    - `max_options=40`.
    - Postojeći (`pref_weight`, `open_penalty`, `open_penalty_above`, `melody_pref`, `bass_pref`, `max_fret`, `tuning`, `bass_min_midi`) ostaju isti.

Algoritam (testovi ga ne određuju u potpunosti):
1. **Događaji:** note se sortiraju po `s` i grupišu dok je `s − s_prve ≤ chord_window`.
2. **Mogućnosti po događaju:** proizvod (žica, prag) po noti, uz različite žice i `0 ≤ prag ≤ max_fret`.
   - Raspon pritisnutih pragova je `≤ span`, a `≤ span_high` kad je najniži pritisnuti prag `≥ span_high_from`.
   - Lokalni trošak je `stretch_weight·(raspon−1) + skip_weight·rupe + open_penalty·[prazna žica i položaj > open_penalty_above] + hold_pref_weight·|položaj − pref|`.
   - Zadržava se `max_options` najjeftinijih.
   - Ako ih nema, izbaci se nota s najmanjim `c` (pa najviša) i ponovi. Izbačena nota dobija `None`.
3. **Viterbi:** prelaz je `shift_weight·|položaj − prethodni| · (rest_factor ako je pauza od kraja prethodnog događaja ≥ shift_rest, inače 1)`. Početni položaj je `pref`.

- [ ] **Step 1: Napisati testove koji padaju** u `tests/test_fretboard_viterbi.py`:
  - `test_simultaneous_notes_on_different_strings`: E-dur hvat (40, 47, 52, 56, 59, 64) u istom trenutku → 6 različitih žica.
  - `test_span_respected`: svaki događaj iz nasumičnih dvohvata unutar `max_fret` ima raspon `≤ 4` (ispod 12. praga).
  - `test_span_high_above_12`: dvohvat koji stane samo s rasponom 5 iznad 12. praga se prihvata, a ispod 12. se odbija.
  - `test_scale_stays_in_position`: A-mol pentatonika gore-dolje (45, 48, 50, 52, 55, 57, 60, 62, 64, 67, 69, 72) s `pref=5` → svi položaji 5 ± 1, najveći skok ≤ 2.
  - `test_open_string_avoided_high`: niz 69, 71, 72 (oko 9.–10. praga), pa nota 64, pa opet 69 → nota 64 nema `fret == 0` (svira se na B žici, 5. prag).
  - `test_impossible_event_drops_weakest`: 7 nota u istom trenutku s `c` 0.1–0.9 → najslabija je `None`, ostalih 6 ima pozicije.
  - `test_no_fold_drops_out_of_range`: `fold=False`, `max_fret=22`, nota 90 → `None`; nota 86 → `fret == 22` na e žici.
  - `test_other_tuning`: `tuning=[38,43,50,55,59,62]`, nota 38 → `str 0, fret 0`.
  - `test_bass_single_notes_get_positions`: niz basovskih nota poslije `fold_bass` → nijedna nije `None`.
  - `test_missing_c_counts_as_sure`.
- [ ] **Step 2:** Pokrenuti `…\python -m pytest tests/test_fretboard_viterbi.py -v`. Očekivano: FAIL (ImportError ili pogrešne pozicije).
- [ ] **Step 3:** Preimenovati stari `assign_positions` u `assign_positions_greedy`, a golden testove u `tests/test_notes_fretboard.py` prebaciti na njega. Implementirati novi `assign_positions` i `hand_position`. U `FretParams` dodati polja, a u `_validate` provjeriti:
  - `span > 0`, `span_high ≥ span`, `chord_window ≥ 0`, `max_options > 0`;
  - `lead_max_fret ≥ max_fret`;
  - težine `≥ 0`.
- [ ] **Step 4:** Pokrenuti `…\python -m pytest tests/test_fretboard_viterbi.py tests/test_notes_fretboard.py tests/test_config.py tests/test_verzije.py -v`. Očekivano: PASS.
- [ ] **Step 5:** Commit: `git commit -m "vrat: raspored Viterbijem preko položaja ruke (raspon, istovremene note, pomak)"`.

### Task 3: Čitanje GP-a s razmotavanjem (`tools/gp_citaj.py`)

**Files:**
- Create: `tools/gp_citaj.py`
- Test: `tests/test_gp_citaj.py`

**Interfaces:**
- Produces:
  - `@dataclass GpNote: s: float; e: float; p: int; str: int; fret: int`. `str` 0 je najniža žica; GP broji 1 kao najvišu, pa je `str = len(tuning) − gp_string`.
  - `@dataclass GpTrack: idx: int; name: str; tuning: list[int]` (od niske prema visokoj, s kapodasterom `offset` uračunatim u `p`, a ne u `fret`); `bass: bool` (4 ili 5 žica, ili `p` žica < 40); `drums: bool`; `notes: list[GpNote]`.
  - `@dataclass GpSong: tracks: list[GpTrack]; bars: list[float]` (početak svakog odsviranog takta u sekundama, po GP tempu); `bar_src: list[int]` (indeks takta u fajlu); `duration: float`; `warnings: list[str]`.
  - `unroll(headers) -> list[int]`: indeksi taktova redom sviranja.
  - `read_gp(path: Path) -> GpSong`.

Pravila:
- PyGuitarPro `repeatClose` je broj vraćanja (x2 → 1; gp5 čitač već oduzima 1), a `repeatAlternative` je bitmaska prolaza (bit 0 = prvi prolaz).
- Vezana nota (`NoteType.tie`) produžava prethodnu notu iste žice. Mrtva nota (`NoteType.dead`) i pauze se preskaču.
- Vrijeme je `960` tikova po četvrtini (`Duration.quarterTime`). Tempo je `song.tempo`, mijenja se na `beat.effect.mixTableChange.tempo.value` bilo koje trake u tom trenutku, i važi redom sviranja.
- GP5 sa `header.direction` / `fromDirection` (D.S., Coda) daje upozorenje u `warnings` i čita se bez skokova.

- [ ] **Step 1: Napisati testove koji padaju.** Pomoćna funkcija u testu gradi pjesmu PyGuitarPro API-jem (`guitarpro.models.Song`, jedna traka sa 6 žica, taktovi 4/4 s po jednom četvrtinom) i piše je s `guitarpro.write(song, tmp/"t.gp5")`. Testovi:
  - `test_unroll_simple_repeat`: taktovi 0–3, `isRepeatOpen` na 1, `repeatClose=1` na 2 → `[0,1,2,1,2,3]`.
  - `test_unroll_alternatives`: open na 0, takt 1 alternativa 1, takt 2 alternativa 2 s `repeatClose=1` → `[0,1,0,2]`.
  - `test_unroll_no_repeats`: `[0,1,2]`.
  - `test_times_follow_tempo`: tempo 120, četiri takta → `bars == [0,2,4,6]`, `duration == 8`.
  - `test_tempo_change`: promjena na 60 u trećem taktu → `bars[3] − bars[2] == 4`.
  - `test_note_pitch_and_string`: nota na GP žici 6, prag 3, standardni štim → `p == 43, str == 0, fret == 3`.
  - `test_tie_extends_note`.
  - `test_capo_offset_in_pitch`.
  - `test_real_files_read` (preskače se ako `training/batch2` nema fajlova): svih 12 se pročita, `bars` raste monotono, a Valentino ima više odsviranih taktova nego zapisanih.
- [ ] **Step 2:** Pokrenuti `…\python -m pytest tests/test_gp_citaj.py -v`. Očekivano: FAIL.
- [ ] **Step 3:** Implementirati `unroll` i `read_gp` u `tools/gp_citaj.py`.
- [ ] **Step 4:** Pokrenuti iste testove. Očekivano: PASS.
- [ ] **Step 5:** Commit: `git commit -m "gp: čitanje GP-a s ponavljanjima, alternativama i tempom"`.

### Task 4: GP poravnat sa snimkom (`tools/gp_poravnaj.py`)

**Files:**
- Create: `tools/gp_poravnaj.py`
- Create: `docs/trening-modela/gp-trake.json`
- Test: `tests/test_gp_poravnaj.py`

**Interfaces:**
- Consumes: `read_gp`, `GpSong`, `GpTrack` (Task 3); `engine.chords.compute_chroma`; `engine.stems.load_stems`.
- Produces:
  - `gp_chroma(song: GpSong, frame_times: np.ndarray, skip: set[int] = set()) -> np.ndarray` (12 × N): trajanje nota svih ne-bubanj traka u okviru; normirano po stupcu.
  - `best_shift(gp: np.ndarray, audio: np.ndarray) -> int`: polutonovi −6…+5. Bira rotaciju GP chrome s najvećom prosječnom kosinusnom sličnošću na DTW putu ili na globalnom profilu tona; dovoljna je globalna suma po tonu.
  - `align(gp: np.ndarray, audio: np.ndarray) -> np.ndarray`: put (K × 2, indeksi GP okvira → audio okvira) iz `librosa.sequence.dtw(C=1−cos, subseq=True, step_sizes_sigma=np.array([[1,1],[1,2],[2,1]]))`.
  - `map_time(t_gp: float, path, gp_times, audio_times) -> float`: linearna interpolacija po putu.
  - `snap_onsets(times: list[float], onsets: np.ndarray, tol=0.05) -> list[float]`.
  - `bar_quality(path, gp, audio, bars_frames) -> list[float]`: prosječna kosinusna sličnost po taktu.
  - `align_song(folder: str, training: Path, work: Path, tracks_map: dict) -> dict`: zapisuje `work/<pjesma>/gp_poravnat.json`:
    ```json
    {"verzija": 1, "pomak": 0, "uspjelo": true, "kvalitet": 0.81,
     "taktovi": [{"s": 0.0, "e": 2.1, "src": 0, "ok": true, "q": 0.84}],
     "trake": [{"idx": 0, "naziv": "Solo Guitar", "uloga": "lead", "stim": [40,45,50,55,59,64],
                "notes": [{"s": 1.02, "e": 1.3, "p": 64, "str": 5, "fret": 0}]}],
     "upozorenja": []}
    ```
    `uloga` je `vokal | lead | gitara | bas | ostalo`. Note u taktu s `ok: false` se ipak zapišu, uz `"ok": false` na noti.
  - CLI: `python -m tools.gp_poravnaj [<pjesma> ...] --training training/batch2 --work work/batch2` (bez imena znači sve).
- Konstante:
  - hop 512 i `sr` iz `AnalysisConfig()`;
  - prag takta `BAR_OK = 0.6` (početno; podesiti tako da Đurđevdan i Hanka do 1:40 imaju ≥ 80 % taktova ok, a Johnny < 50 %);
  - pjesma je uspjela ako je ≥ 50 % taktova ok.
- Onseti po ulozi: `librosa.onset.onset_detect(units="time")` na `stems_model/guitar.wav` (lead, gitara), `bass.wav` (bas) i `vocals.wav` (vokal).
- `gp-trake.json`: `{ "<pjesma>": {"<indeks trake>": "vokal|lead|gitara|bas|ostalo"} }` za svih 12 pjesama, po tabeli iz speca (sekcija 4, „Mapa traka“). Klavijature, synth, žice, timpani, hor i eho su `ostalo`.

- [ ] **Step 1: Napisati testove koji padaju:**
  - `test_dtw_recovers_stretch`: sintetička GP chroma (slijed od 8 akorada po 1 s) i audio chroma, ista ali rastegnuta 10 % s 3 s tišine na početku → `map_time` greška < 0.1 s za sve granice.
  - `test_subsequence_gp_covers_part`: GP pokriva prvu polovinu → put završava blizu sredine audija, a ne na kraju.
  - `test_best_shift_finds_two`: audio chroma = GP rotirana za +2 → `2`.
  - `test_snap_onsets`: vrijeme 1.03 i onset 1.00 → 1.00; vrijeme 1.2 bez onseta u ±50 ms → 1.2.
  - `test_bar_quality_flags_mismatch`: takt sa slučajnom audio chromom → `q < BAR_OK`, ostali `≥ BAR_OK`.
  - `test_output_never_in_git`: `align_song` piše samo pod `work/`. Provjeriti putanju i da `.gitignore` pokriva `work/`.
- [ ] **Step 2:** Pokrenuti `…\python -m pytest tests/test_gp_poravnaj.py -v`. Očekivano: FAIL.
- [ ] **Step 3:** Implementirati funkcije i CLI, napisati `gp-trake.json`.
- [ ] **Step 4:** Pokrenuti testove. Očekivano: PASS. Zatim pokrenuti na svih 12 pjesama: `…\python -m tools.gp_poravnaj --training C:\Code\GuitarLab\training\batch2 --work C:\Code\GuitarLab\work\batch2`. Tabelu (pjesma, pomak, kvalitet, % taktova ok, uspjelo) upisati u `note-i-vrat.md`. Očekivano:
  - pomak 0 osim Harisa i Parnog Valjka (+2) i Queena (+1);
  - Johnny neuspio;
  - ako nije tako, podesiti `BAR_OK` ili korake DTW-a i zapisati zašto.
- [ ] **Step 5:** Commit (bez `work/`): `git commit -m "gp: poravnanje GP-a sa snimkom (chroma DTW, pomak, onseti, kvalitet po taktu)"`.

### Task 5: Mjera rasporeda na vratu (`tools/mjeri_note.py --vrat`)

**Files:**
- Create: `tools/mjeri_note.py`
- Test: `tests/test_mjeri_note.py`

**Interfaces:**
- Consumes: `read_gp` (Task 3), `assign_positions`, `assign_positions_greedy`, `hand_position` (Task 2), `gp-trake.json` (Task 4).
- Produces:
  - `fret_metrics(gp_notes: list[GpNote], ours: list[dict | None], tuning) -> dict`, s ključevima:
    - `ista_pozicija` (udio nota s istom žicom i pragom);
    - `isti_polozaj` (udio događaja s položajem ruke ±1);
    - `skok_prosjek` i `skok_max` (u pragovima, između uzastopnih događaja);
    - `preko_raspona` (broj događaja čiji raspon prelazi `span`/`span_high`);
    - `bez_pozicije`.
  - `note_metrics(ref: list[dict], est: list[dict], octave: bool = False) -> dict`: ključevi `p`, `r`, `f1`, `n_ref`, `n_est`. Koristi `mir_eval.transcription.precision_recall_f1_overlap(..., onset_tolerance=0.05, pitch_tolerance=50.0, offset_ratio=None)`. Kod `octave=True` procijenjena nota se prije poređenja prebaci u oktavu najbliže referentne note.
  - CLI: `python -m tools.mjeri_note --vrat [--md]` (ovdje) i `--note [--md]` (Task 9).
- Za `--vrat` se uzimaju GP trake s ulogom `lead` ili `gitara`. Note idu kroz oba algoritma, s `tuning` trake, `pref=lead_pref` i `fold=False`. Bas trake: samo `skok_*` i `preko_raspona`, s `fold_bass` i gitarskim štimom. Vremena su iz GP-a (`read_gp`), bez zvuka.

- [ ] **Step 1: Napisati testove koji padaju:**
  - `test_fret_metrics_identical`: iste pozicije → `ista_pozicija == 1.0`, `skok_max == 0` za niz u jednoj poziciji.
  - `test_fret_metrics_counts_span`.
  - `test_note_metrics_onset_tolerance`: nota pomjerena 40 ms se računa, a pomjerena 60 ms ne.
  - `test_note_metrics_octave`: oktava gore je pogodak samo uz `octave=True`.
- [ ] **Step 2:** Pokrenuti `…\python -m pytest tests/test_mjeri_note.py -v`. Očekivano: FAIL.
- [ ] **Step 3:** Implementirati `fret_metrics`, `note_metrics` i `--vrat`.
- [ ] **Step 4:** Pokrenuti testove (PASS), pa `…\python -m tools.mjeri_note --vrat --md`. Tabelu staro/novo po traci i ukupno upisati u `note-i-vrat.md`.
  - Ako je Viterbi lošiji od pohlepnog na `ista_pozicija` ili `skok_max`, podesiti `FretParams` (najviše tri pokušaja, svaki zapisan u tabeli) i ponoviti Task 2 Step 4.
  - Golden se ne mijenja.
- [ ] **Step 5:** Commit: `git commit -m "mjera: raspored na vratu prema GP trakama (staro pohlepno, novo Viterbi)"`.

### Task 6: Player: slojevi Vokal, Lead gitara, GP referenca, prigušivanje

**Files:**
- Modify: `desktop/player.py` (`NOTE_KEYS`, `_notes`, `player_data`)
- Modify: `desktop/server.py:290-291` (`player_data(song(song_id), admin=not rt.korisnik)`)
- Modify: `app/src/lib/types.ts`, `app/src/lib/player/layers.ts`, `app/src/lib/player/view.ts`, `app/src/lib/player/neck.ts`, `app/src/lib/player/tab.ts`
- Modify: `app/src/components/Fretboard.svelte`, `app/src/components/Fokus.svelte`, `app/src/components/LayerSwitch.svelte`, `app/src/components/Tab.svelte`, `app/src/screens/Player.svelte`
- Test: `tests/desktop/test_songs.py` (dopuniti; tu su postojeći testovi rute `/player`), `app/src/lib/player/layers.test.ts`, `neck.test.ts`, `tab.test.ts`

**Interfaces:**
- Consumes: `work/<pjesma>/gp_poravnat.json` (Task 4); `analysis.json` ključeve `notes`, `lead`, `bass`, `nesigurno` (Task 8 ih piše; ovdje se čitaju ako postoje).
- Produces:
  - Python:
    - `NOTE_KEYS = ("s", "e", "p", "gp", "str", "fret", "c")`. `_notes` daje `c` kao float, zadano 1.0.
    - `player_data(ref, admin: bool = False)` dodaje:
      - `lead` (iz `analysis.json` `lead`);
      - `nesigurno: {"vokal": float, "lead": float}` (iz `analysis.json`, zadano 0.0 = ništa se ne prigušuje);
      - kad je `admin` i `gp_poravnat.json` ima `uspjelo: true`: `gp: [{"naziv", "uloga", "notes": [...]}]`. Note imaju `s, e, p, gp=p, str, fret, c=1`, samo note s `ok` različitim od `false`.
    - GP trake se poredaju: prvo `lead`, pa `gitara`, `vokal` i `bas`.
  - TS:
    - `Note.c: number`.
    - `Layer = "akordi" | "vokal" | "lead" | "bas" | "gp"`.
    - `PlayerData` dobija `lead: Note[]`, `nesigurno: { vokal: number; lead: number }` i `gp?: { naziv: string; uloga: string; notes: Note[] }[]`.
    - `LAYERS` redom: Akordi; Vokal (`#FF8A3D`, „Analiza nema melodiju vokala za ovu pjesmu.“); Lead gitara (`#E8C547`, „Note gitare nisu izračunate za ovu pjesmu.“); Bas. GP nije u `LAYERS`, nego se doda u `visibleLayers(data)` kad `data.gp?.length`.
    - `visibleLayers(data: PlayerData): LayerDef[]`.
    - `layerNotes(layer, data, gpTrack = 0)`.
    - `isDim(n: Note, layer: Layer, data: Pick<PlayerData, "nesigurno">): boolean` (`n.c < prag sloja`; GP i bas nikad).
    - `loadView` pretvara `"melodija"` u `"vokal"`, a `"gp"` u `"akordi"`.
    - `LAYER_WORD` dobija `vokal: "vokal"`, `lead: "lead gitara"` i `gp: "GP referenca"`.
  - Izbornik GP trake je mali `<select>` uz `LayerSwitch`, vidljiv samo kad je sloj `gp` (naziv trake), a stanje se drži u `Player.svelte`.
  - Prigušena nota se na vratu, u tabu i u Fokusu crta s `opacity: 0.35` i bez sjaja, preko klase `dim`. `TabItem` dobija `dim: boolean`.
  - `neckFrets([data.notes, data.lead, data.bass])`.

- [ ] **Step 1: Napisati testove koji padaju:**
  - Python, `tests/desktop/test_songs.py`:
    - `test_player_data_lead_and_confidence`: `analysis.json` s `lead` i `c` daje `lead` i `c`.
    - `test_old_analysis_without_lead`: bez `lead`, `c` i `nesigurno` → `lead == []`, `c == 1.0`, `nesigurno == {"vokal": 0.0, "lead": 0.0}`.
    - `test_gp_only_for_admin`: `gp_poravnat.json` s `uspjelo: true` → `gp` postoji samo uz `admin=True`; uz `uspjelo: false` nema ga ni za admina.
    - `test_gp_skips_bad_bars`.
  - Vitest:
    - `layers.test.ts`: redoslijed `["akordi","vokal","lead","bas"]`; boje; `layerNotes("lead")`; `visibleLayers` dodaje GP samo uz `gp`; poruke za prazne slojeve.
    - `"melodija"` iz localStorage → `"vokal"`, a `"gp"` → `"akordi"`.
    - `isDim` uz prag 0.5: `c` 0.3 → true, 0.7 → false; bas uvijek false.
    - `tab.test.ts`: stavka nose `dim`.
    - `neck.test.ts`: `neckFrets` s lead notom na 22. pragu → 22; `neckAria("lead", …)` počinje s „Vrat gitare, lead gitara:“.
- [ ] **Step 2:** Pokrenuti `…\python -m pytest tests/desktop/test_songs.py -v` i `npm test` u `app/`. Očekivano: FAIL.
- [ ] **Step 3:** Implementirati Python i TS izmjene. U `Fokus.svelte` boja velikog prikaza dolazi iz `layerDef(layer).boja` umjesto grananja `bas`/`accent`.
- [ ] **Step 4:** Pokrenuti `…\python -m pytest tests/desktop -q`, `npm test`, `npm run check` (ili `svelte-check`, kako je u `package.json`) i `npm run build`. Očekivano: sve prolazi.
- [ ] **Step 5: Ručna provjera u pregledniku.**
  - Pokrenuti admin program iz worktreeja na slobodnom portu, kako je rađeno u fazi A: scratch `start.cmd` s `PYTHONPATH` na worktree i `--port 47811`.
  - Otvoriti Libar i Đurđevdan. Sloj GP mora biti vidljiv, a note moraju svijetliti u ritmu snimka.
  - Napraviti snimak ekrana.
  - **Ovdje Elvis provjerava poravnanje na uho (Đurđevdan, Libar)** prije Taska 9.
- [ ] **Step 6:** Commit: `git commit -m "player: slojevi Vokal i Lead gitara, prigušene nesigurne note, GP referenca samo u adminu"`.

### Task 7: Note gitare: alat i čišćenje

**Files:**
- Modify: `engine/config.py` (`GuitarNoteParams`, polje `guitar` u `AnalysisConfig`, `_validate`)
- Create: `engine/lead.py`
- Create: `tools/note_gitare.py`
- Test: `tests/test_lead.py`, `tests/test_note_gitare.py`

**Interfaces:**
- Produces:
  - `GuitarNoteParams` (zadane vrijednosti):
    - `onset_threshold=0.5`, `frame_threshold=0.3`, `min_note_ms=80.0`;
    - `fmin_midi=40`, `fmax_midi=86`;
    - `merge_gap=0.03`, `min_amp=0.1`, `max_poly=6`;
    - `ref_percentile=95.0`, `nesigurno=0.5`.
  - `AnalysisConfig.guitar: GuitarNoteParams`. `NoteParams` dobija `nesigurno: float = 0.5` (koristi se samo za melodiju).
  - `engine/lead.py`:
    - `read_guitar_notes(path: Path) -> list[dict] | None`: čita `note_gitare.json` i vraća `[{s,e,p,a}]`, ili `None` ako fajl ne postoji.
    - `clean_notes(raw: list[dict], p: GuitarNoteParams) -> list[dict]`:
      - spaja note istog `p` kad je razmak `< merge_gap` (amplituda je maksimum);
      - odbacuje note s `a < min_amp` i van `[fmin_midi, fmax_midi]`;
      - u svakom trenutku ostavlja najviše `max_poly` najjačih nota koje zvuče zajedno;
      - `c = min(1, a / percentil(a, ref_percentile))`, zaokruženo na 3 decimale;
      - sortira po `s`.
    - `note_confidence(notes: list[dict], tr: PitchTrack) -> None`: dodaje `c` = medijan `tr.prob` na okvirima u `[s, e)`.
  - `tools/note_gitare.py`:
    - `guitar_path(work_dir: Path) -> Path | None`: `stems_model/guitar.wav`, inače `stems/guitar.wav`.
    - `transcribe(wav: Path, p: GuitarNoteParams) -> list[dict]`: basic-pitch ONNX, vraća `[{s,e,p,a}]`.
    - `main()`: CLI `python -m tools.note_gitare "<pjesma>" --training … --work … [--config …] [--progress]`. Piše `work/<pjesma>/note_gitare.json` = `{"alat": "basic-pitch", "verzija": "<verzija paketa>", "model": "onnx", "traka": "<relativna putanja>", "params": {...}, "notes": [[s,e,p,a], ...]}`. Napredak je `{"korak": "gitara", "gotovo": 0..1}`.
    - Bez gitarske trake: izlaz 0 i poruka „Nema gitarske trake“, bez fajla.
    - Bez basic-pitcha (ImportError): izlaz 3 i poruka „basic-pitch nije instaliran“.

- [ ] **Step 1: Napisati testove koji padaju:**
  - `tests/test_lead.py`:
    - `test_merge_fragments`: 64@[0,0.2] i 64@[0.22,0.5] → jedna nota [0,0.5].
    - `test_drop_weak_and_out_of_range`.
    - `test_max_poly_keeps_strongest`: 8 istovremenih → 6 najjačih.
    - `test_confidence_scaled_to_percentile`: najjača ima `c == 1.0`, a polovina ima ≈0.5.
    - `test_read_missing_file_is_none`.
    - `test_note_confidence_median_prob`.
  - `tests/test_note_gitare.py`:
    - `test_guitar_path_prefers_model_stems`.
    - `test_main_without_guitar_stem_exits_zero`.
    - `test_main_writes_json` s `transcribe` zamijenjenim lažnom funkcijom (monkeypatch); provjerava format i da je `params` iz `--config`.
    - `test_main_without_basic_pitch_exits_3` (monkeypatch import).
- [ ] **Step 2:** Pokrenuti `…\python -m pytest tests/test_lead.py tests/test_note_gitare.py -v`. Očekivano: FAIL.
- [ ] **Step 3:** Implementirati. `transcribe` uvozi `basic_pitch` tek unutar funkcije (lazy), da testovi i `.venv` rade bez njega.
- [ ] **Step 4:** Pokrenuti testove (PASS), zatim stvarno na Libru: `C:\Code\GuitarLab\.venv-sep\Scripts\python -m tools.note_gitare "Gibonni - Libar" --training C:\Code\GuitarLab\training\batch2 --work C:\Code\GuitarLab\work\batch2 --progress` (ili `.venv-pitch`, prema Tasku 1). Očekivano: `note_gitare.json` postoji i ima stotine nota.
- [ ] **Step 5:** Commit: `git commit -m "gitara: note iz basic-pitcha (ONNX) i čišćenje (spajanje, prag, najviše 6 istovremenih, sigurnost)"`.

### Task 8: Engine i posao analize: `lead`, `c`, `nesigurno`, korak `gitara`

**Files:**
- Modify: `engine/pipeline.py` (`analyze_stems`)
- Modify: `desktop/jobs.py` (`commands_for`, `make_commands`)
- Modify: `desktop/library.py` ili `desktop/jobs.py`: da li je korak `gitara` dostupan
- Modify: `app/src/lib/library/view.ts` (`COMMAND`, `STEP`: `gitara: "Note gitare"`)
- Test: `tests/test_pipeline_cli.py` (dopuniti), `tests/desktop/test_jobs.py`

**Interfaces:**
- Consumes: `assign_positions` (Task 2); `read_guitar_notes`, `clean_notes`, `note_confidence` (Task 7).
- Produces:
  - `analyze_stems(stem_dir, cfg, guitar_notes: Path | None = None)`. Kad je `None`, koristi `stem_dir.parent / "note_gitare.json"`. Rezultat dobija:
    - `notes` s `c` (Vokal, Viterbi, `melody_pref`, `fold=True`);
    - `lead` (`clean_notes`, Viterbi, `lead_pref`, `max_fret=lead_max_fret`, `fold=False`; bez pozicije ostaje u listi bez `str`/`fret`);
    - `bass` (Viterbi, `bass_pref`);
    - `nesigurno: {"vokal": cfg.melody.nesigurno, "lead": cfg.guitar.nesigurno}`.
    - Ako nema `note_gitare.json`: `lead: []`.
  - Korak posla `("gitara", [<py za basic-pitch>, "-m", "tools.note_gitare", folder, "--training", …, "--work", …, "--progress"])` između razdvajanja i `akordi` u `analiza`.
    - Python je `.venv-sep` (ili `.venv-pitch` iz Taska 1), a u korisničkom načinu `rt.sep_python()`.
    - Korak se ne dodaje kad okruženje nema basic-pitch: `basic_pitch_ready(py: Path) -> bool` gleda `Lib/site-packages/basic_pitch` pored interpretera, bez pokretanja Pythona, i rezultat se kešira.
    - `jobs.py` danas prekida posao na prvom koraku s izlaznim kodom ≠ 0 (petlja u `_run`, `if code != 0:`). Dodati `OPTIONAL_STEPS = {"gitara"}`: za takav korak greška (zadnji red stderr-a) ide u log preko `logging.getLogger(__name__).warning`, a petlja nastavlja sljedećim korakom.

- [ ] **Step 1: Napisati testove koji padaju:**
  - `test_analyze_stems_reads_guitar_notes`: sintetičke trake (`synth_stems`) + ručno napisan `note_gitare.json` → `lead` ima pozicije i `c`, `nesigurno` ima oba ključa.
  - `test_analyze_stems_without_guitar_notes`: `lead == []`.
  - `test_vocal_notes_have_confidence`.
  - `test_golden_vocal_notes_unchanged`: `segment_notes` izlaz bez `c` je i dalje jednak goldenu (postojeći test ostaje zelen).
  - `tests/desktop/test_jobs.py`:
    - `test_analiza_includes_gitara_step` (sa lažnim `basic_pitch` folderom u lažnom venvu).
    - `test_analiza_skips_gitara_without_basic_pitch`.
    - `test_gitara_failure_does_not_stop_job`.
    - `test_korisnik_analiza_uses_sep_python_for_gitara`.
- [ ] **Step 2:** Pokrenuti `…\python -m pytest tests/test_pipeline_cli.py tests/desktop/test_jobs.py -v`. Očekivano: FAIL.
- [ ] **Step 3:** Implementirati.
- [ ] **Step 4:** Pokrenuti cijeli `…\python -m pytest -q` i `npm test`. Očekivano: sve PASS. Zatim na Libru pokrenuti `…\python -m engine analyze-stems "C:\Code\GuitarLab\work\batch2\Gibonni - Libar\stems_model"`. Očekivano: `analysis.json` ima `lead`.
- [ ] **Step 5:** Commit: `git commit -m "analiza: Lead gitara i sigurnost nota u analysis.json, korak Note gitare u poslu"`.

### Task 9: Mjera nota i granice prigušivanja

**Files:**
- Modify: `tools/mjeri_note.py` (`--note`)
- Modify: `engine/config.py` (zadane `NoteParams.nesigurno` i `GuitarNoteParams.nesigurno` prema mjeri)
- Modify: `docs/trening-modela/note-i-vrat.md`
- Test: `tests/test_mjeri_note.py` (dopuniti)

**Interfaces:**
- Consumes: `note_metrics` (Task 5); `gp_poravnat.json` (Task 4); `analysis.json` (Task 8); `pitch_track`, `segment_notes`, `note_confidence`.
- Produces:
  - `--note` za svaku pjesmu s `uspjelo: true`:
    - **Vokal:** pyin note iz `analysis.json` `notes` prema GP trakama `vokal`.
    - **Lead:** `lead` prema (a) trakama `lead` i (b) uniji traka `lead` + `gitara`.
    - **Za poređenje:** pyin na `guitar.wav`, izračunat u alatu s `cfg.melody`.
    - Svaka mjera ide sa i bez tolerancije oktave, samo na GP notama i procjenama unutar taktova s `ok`.
    - Uz to `f1_sigurne` i `f1_nesigurne` po pragu sloja.
  - `threshold_sweep(ref, est, grid) -> list[tuple[float, float, float]]`: (prag, preciznost sigurnih, udio prigušenih).
  - Analizu za pjesme koje nemaju `analysis.json` alat ne pokreće, nego javi koju komandu treba pokrenuti.

- [ ] **Step 1: Napisati test koji pada:** `test_threshold_sweep_monotonic_share`: udio prigušenih raste s pragom.
- [ ] **Step 2:** Pokrenuti `…\python -m pytest tests/test_mjeri_note.py -v`. Očekivano: FAIL.
- [ ] **Step 3:** Implementirati `--note` i `threshold_sweep`.
- [ ] **Step 4:** Pokrenuti `note_gitare` i `engine analyze-stems` na svim batch2 pjesmama s uspjelim poravnanjem (u pozadini), pa `…\python -m tools.mjeri_note --note --md`.
  - Za svaki sloj izabrati granicu `nesigurno` gdje preciznost sigurnih nota raste najviše, a prigušeno je najviše 50 % nota.
  - Ako kod Vokala nijedna granica ne povećava preciznost za bar 5 poena, `NoteParams.nesigurno = 0.0`.
  - Upisati zadane vrijednosti u `engine/config.py`, a tabele i obrazloženje u `note-i-vrat.md`.
  - Testovi verzija moraju ostati zeleni.
- [ ] **Step 5:** Commit: `git commit -m "mjera: note Vokala i Lead gitare prema GP-u, granice prigušivanja"`.

### Task 10: Dokumenti, pregled i predaja

**Files:**
- Modify: `CLAUDE.md` (stavka 12 B: urađeno, putanje; „Dogovorena pravila“: slojevi Akordi, Vokal, Lead gitara ili Bas; opis Melodije u „Trenutno stanje“; boja Lead gitare u „Boje“)
- Modify: `docs/trening-modela/README.md` (sekcija „Melodija i bas kao Guitar Pro“: stanje referenca/mjera)
- Modify: `docs/superpowers/specs/2026-12-09-faza11b-vokal-lead-vrat-design.md` (sekcija „Kako je urađeno“ s odstupanjima od plana)

- [ ] **Step 1:** Upisati izmjene dokumenata.
- [ ] **Step 2:** Pokrenuti `…\python -m pytest -q`, `npm test`, `npm run build` i `git status`. Očekivano: sve zeleno, a u `git status` nema ničeg iz `work/` niti GP fajlova.
- [ ] **Step 3:** Pregled cijele grane (svjež reviewer, superpowers:requesting-code-review), pa ispravke.
- [ ] **Step 4:** Commit: `git commit -m "docs: faza 11 B urađena (slojevi Vokal i Lead gitara, raspored, GP referenca, mjere)"`.
- [ ] **Step 5:** Elvisu poslati tabele (raspored, poravnanje, note) i snimak ekrana, pa pitati za spajanje u `main`.
