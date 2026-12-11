# Faza 11 C: glavni i prateći vokal, SW klavir — plan izvođenja

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Admin program na dugme dodaje pjesmi glavni i prateći vokal (anvuew karaoke) i klavir iz SW modela; mikser ih prikazuje, Karaoke utiša oba vokala, sloj Vokal se računa iz glavnog vokala.

**Architecture:** Dva nova koraka u `tools/razdvoji.py` (`karaoke`, `klavir_sw`), pokretana sama na postojećem `stems_model/` (`--samo`), s kešom u `sep/`. Dvije nove vrste posla u `desktop/jobs.py` (`vokali`, `klavir`, samo admin). Engine čita opcionalni `vocals_lead.wav` samo za pyin; akordi i `mix` se ne mijenjaju.

**Tech Stack:** Python 3.11 (`.venv`, `.venv-sep` s audio-separatorom), Svelte 5 + TypeScript (vitest).

**Spec:** `docs/superpowers/specs/2026-12-10-faza11c-vise-traka-design.md`

## Global Constraints
- Model akorada v4 se ne mijenja; `engine/stems.py` `mix` i `OPTIONAL` ostaju isti (cijeli `vocals.wav` ostaje u analizi).
- Modeli: anvuew `bs_roformer_karaoke_anvuew.ckpt` + `config_bs_roformer_karaoke_anvuew.yaml`; SW `BS-Roformer-SW.ckpt` + `BS-Roformer-SW.yaml`, oba u `MODELS` (`.venv-sep/models`). Samo admin.
- Postavke modela kao u probama: `segment_size` 256, `overlap` 2, `batch_size` 1; izlazi se ne normalizuju.
- Korisnička verzija (`--korisnik`) se ne mijenja: nove vrste posla se odbijaju, nema novih dugmadi.
- Nove trake: `vocals_lead.wav`, `vocals_back.wav` (= `vocals` − `vocals_lead`); `piano.wav`/`other.wav` iz SW koraka (`other` = Demucs other + Demucs piano − SW piano).
- `info.json`: `"vokali": "anvuew"` i `"klavir": "sw"` kad su koraci urađeni.
- Sinan ne ulazi u mjerenja; audio ne ide na server; `work/` ne ide u git.

## Review Focus
- Pjesma s `vocals_lead.wav`, a bez `vocals_back.wav` (prekinut korak): player šalje `vocals`, ne pola vokala → test u Task 4.
- Ponovno razdvajanje pjesme koja ima SW klavir / glavni vokal: izbor ostaje (primjena iz keša), ne vraća se tiho Demucs → test u Task 2.
- Sačuvan mikser sa starom trakom `vocals` i preset Karaoke: nove trake utišane, bez greške → test u Task 5.
- `--samo` na pjesmi bez `stems_model/`: jasna greška u stderr, ne prazan folder → test u Task 1.
- Prekinut karaoke korak (`.nedovrseno` u `sep/karaoke_anvuew`): ponavlja se, ne uzima se pola izlaza → pokriva postojeći `_run` (test u Task 1 koristi isti `_run`).

---

### Task 1: razdvoji — korak `karaoke` i `--samo karaoke`

**Files:**
- Modify: `tools/razdvoji.py`
- Test: `tests/test_razdvoji.py`

**Interfaces:**
- Produces:
  - `KARAOKE_CKPT, KARAOKE_YAML = "bs_roformer_karaoke_anvuew.ckpt", "config_bs_roformer_karaoke_anvuew.yaml"`
  - `has_karaoke_model() -> bool`
  - `split_vocals(vocals: np.ndarray, lead: np.ndarray) -> dict[str, np.ndarray]` → `{"vocals_lead", "vocals_back"}`, dužina = `len(vocals)` (lead skraćen ili dopunjen nulama)
  - `add_step(song: str, training: Path, work: Path, step: str, progress=None) -> dict` — `step` ∈ `{"karaoke", "klavir"}`; vraća novi `info`
  - CLI: `--samo {karaoke,klavir}`
  - `_separator(out, local, params: dict | None = None)` — `params` ide u `mdxc_params`; za karaoke i SW `{"segment_size": 256, "override_model_segment_size": False, "batch_size": 1, "overlap": 2, "pitch_shift": 0}`; `Separator(..., normalization_threshold=<vrijednost koja ne skalira>)`.

- [ ] **Step 1: Write the failing tests**

```python
def test_split_vocals_back_is_rest_and_sum_is_vocals():
    voc = np.random.default_rng(0).normal(size=(1000, 2)).astype("float32")
    lead = voc[:990] * 0.5
    out = razdvoji.split_vocals(voc, lead)
    assert out["vocals_lead"].shape == voc.shape
    np.testing.assert_allclose(out["vocals_lead"] + out["vocals_back"], voc, atol=1e-6)

def test_add_step_karaoke_writes_lead_back_and_info(tmp_path, fake_sep):
    # fake_sep: separate_song pa add_step(..., "karaoke"); _FakeSep za karaoke piše (Vocals) i (Instrumental)
    out = ...  # stems_model
    assert (out / "vocals_lead.wav").is_file() and (out / "vocals_back.wav").is_file()
    assert json.loads((out / "info.json").read_text())["vokali"] == "anvuew"
    assert (out / "vocals.wav") unchanged (isti bajtovi kao prije koraka)
    assert (tmp_path / "work" / SONG / "sep" / "karaoke_anvuew").is_dir()

def test_add_step_without_stems_is_an_error(tmp_path, fake_sep, capsys):
    assert razdvoji.main([SONG, "--training", ..., "--work", ..., "--samo", "karaoke"]) == 1
    assert "razdvoji trake" in capsys.readouterr().err.lower()

def test_add_step_without_karaoke_model_is_an_error(...)   # has_karaoke_model() False → 1, poruka o modelu
def test_progress_karaoke_step(...)                         # --progress: koraci ["karaoke", "spremanje"]
```
`_FakeSep` se proširi: kad `local[0]` je karaoke ckpt, piše `audio_(Vocals)_x.wav` i `audio_(Instrumental)_x.wav`; kad je SW, šest traka (`bass, drums, other, vocals, guitar, piano`).

- [ ] **Step 2: Run tests, expect FAIL** — `C:\Code\GuitarLab\.venv\Scripts\python -m pytest tests/test_razdvoji.py -q` (AttributeError `split_vocals`/`add_step`).

- [ ] **Step 3: Implement** u `tools/razdvoji.py`: `split_vocals`, `has_karaoke_model`, `add_step` (karaoke grana: provjeri `stems_ready` stems_model, `_run(sep/"karaoke_anvuew", audio, (KARAOKE_CKPT, KARAOKE_YAML), params)`, pročitaj `vocals`, piši dvije trake uz MARKER kao `save()`, dopiši `info["vokali"] = "anvuew"`), `--samo` u `main`. Lead iz modela se uzima trakom `"vocals"` (`stem_name` daje `vocals`).

- [ ] **Step 4: Run tests, expect PASS** (isti command; cijeli `tests/test_razdvoji.py`).

- [ ] **Step 5: Commit** — `git commit -m "razdvoji: korak karaoke (glavni i prateći vokal), --samo"`

### Task 2: razdvoji — korak `klavir` (SW) i čuvanje izbora pri ponovnom razdvajanju

**Files:** Modify `tools/razdvoji.py`; Test `tests/test_razdvoji.py`

**Interfaces:**
- Consumes: `add_step`, `_separator(..., params)`, `split_vocals` (Task 1).
- Produces: `SW_CKPT, SW_YAML = "BS-Roformer-SW.ckpt", "BS-Roformer-SW.yaml"`; `has_sw_model() -> bool`; `swap_piano(other: np.ndarray, piano: np.ndarray, sw_piano: np.ndarray) -> dict[str, np.ndarray]` → `{"piano": sw_piano, "other": other + piano - sw_piano}` (sve na dužinu `other`).

- [ ] **Step 1: Failing tests**

```python
def test_swap_piano_keeps_sum():
    o, p, s = (np.full((10, 2), v, "float32") for v in (0.3, 0.1, 0.25))
    out = razdvoji.swap_piano(o, p, s)
    np.testing.assert_allclose(out["piano"] + out["other"], o + p, atol=1e-6)

def test_add_step_klavir_replaces_piano_and_other(tmp_path, fake_sep):
    # poslije koraka: piano.wav = SW piano, info["klavir"] == "sw", zbir svih traka (bez bez_*) == zbir prije (atol 1e-4)

def test_reseparation_keeps_sw_piano_and_lead_vocal_from_cache(tmp_path, fake_sep):
    # separate_song → add_step karaoke → add_step klavir → separate_song ponovo:
    # info ima "vokali" i "klavir", vocals_lead.wav i piano (SW) postoje, _FakeSep nije ponovo pozvan za karaoke ni SW
```

- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement** `swap_piano`, `has_sw_model` i klavir granu `add_step`: `_run(sep/"sw", audio, (SW_CKPT, SW_YAML), params)`, uzima SW `piano`; Demucs `piano`/`other` čita iz `stems_model` (tamo su još Demucsovi, jer je dugme skriveno kad je `info["klavir"] == "sw"`; ako je već `sw`, korak ne radi ništa). U `separate_song`, poslije sastavljanja `stems` iz Demucs/becruily keša, a prije `save()`: ako je stari `info["klavir"] == "sw"` i `sep/sw` gotov, `stems.update(swap_piano(...))`; ako je stari `info["vokali"] == "anvuew"` i `sep/karaoke_anvuew` gotov, `stems.update(split_vocals(...))`; `info` zadržava oba ključa. `save()` piše `vocals_lead/back` kad su u `stems`, a inače ih briše; `mixes()`: `bez_vokala` = sve osim `vocals`, `vocals_lead`, `vocals_back`; `bez_gitare` ne sabira `vocals_lead/back` (već su u `vocals`).
- [ ] **Step 4: Run `tests/test_razdvoji.py`, expect PASS.**
- [ ] **Step 5: Commit** — `"razdvoji: SW klavir (--samo klavir), ponovno razdvajanje čuva vokale i klavir"`

### Task 3: engine — sloj Vokal iz glavnog vokala

**Files:** Modify `engine/stems.py`, `engine/pipeline.py`; Test `tests/test_stems_beats.py`, `tests/test_pipeline_cli.py`

**Interfaces:**
- Produces: `Stems.lead_vocal: np.ndarray | None` (default `None`, zadnje polje); `load_stems` ga puni iz `vocals_lead.wav` (mono, ista dužina kao ostale) kad fajl postoji; `analyze_stems` pušta `pitch_track` na `st.lead_vocal if st.lead_vocal is not None else st.vocals`.

- [ ] **Step 1: Failing tests**

```python
def test_load_stems_reads_optional_lead_vocal(tmp_path):   # s vocals_lead.wav → st.lead_vocal.shape == st.vocals.shape
def test_load_stems_without_lead_vocal_is_none(tmp_path):  # bez fajla → None; st.mix isti kao prije (vocals_lead ne ulazi u mix)
def test_analyze_stems_melody_uses_lead_vocal(tmp_path, monkeypatch):
    # monkeypatch engine.pipeline.pitch_track da zapamti ulaz; vocals_lead = ton 440 Hz, vocals = tišina → ulaz je lead
```
- [ ] **Step 2: Run** `C:\Code\GuitarLab\.venv\Scripts\python -m pytest tests/test_stems_beats.py tests/test_pipeline_cli.py -q`, expect FAIL.
- [ ] **Step 3: Implement** (polje, čitanje, izbor u `analyze_stems`).
- [ ] **Step 4: Run, expect PASS**; zatim `tests/fixtures/golden_synth.json` test (cijeli `pytest -q`) mora ostati zelen.
- [ ] **Step 5: Commit** — `"engine: sloj Vokal iz glavnog vokala kad postoji"`

### Task 4: program — trake, stanje i poslovi `vokali` / `klavir`

**Files:** Modify `desktop/player.py`, `desktop/library.py`, `desktop/jobs.py`, `desktop/server.py` (samo ako vrste posla provjerava); Test `tests/desktop/` (postojeći testovi playera, biblioteke i poslova)

**Interfaces:**
- Consumes: `has_karaoke_model`, `has_sw_model` (Task 1–2), `info["vokali"]`, `info["klavir"]`.
- Produces:
  - `MIX_STEMS = ("guitar", "guitar_a", "guitar_b", "vocals", "vocals_lead", "vocals_back", "bass", "drums", "piano", "other")`
  - `player_data(...)["stems"]`: ako postoje oba `vocals_lead.wav` i `vocals_back.wav`, nema `vocals`; inače nema `vocals_lead`/`vocals_back`.
  - `player_data(..., admin=True)["dodaci"] = {"vokali": bool, "klavir": bool}` — `True` kad su trake gotove, korak još nije urađen i model postoji; korisnik: `{"vokali": False, "klavir": False}`.
  - `song_state(...)` dobija `"vokali": info.get("vokali")`, `"klavir": info.get("klavir")`.
  - `KINDS = ("razdvajanje", "analiza", "priprema", "vokali", "klavir")`, `LANE` za obje `"teski"`.
  - `commands_for("vokali")` = `[("karaoke", [sep_py, "-m", "tools.razdvoji", folder, "--training", ..., "--work", ..., "--samo", "karaoke", "--progress"]), ("akordi", <isto kao analiza>)]`; `commands_for("klavir")` = `[("klavir_sw", [... "--samo", "klavir", "--progress"])]`.
  - Korisnička `make_commands`: `vokali`/`klavir` → `ValueError("… nije dio korisničke verzije")`.

- [ ] **Step 1: Failing tests**

```python
def test_player_sends_lead_and_back_instead_of_vocals(...)      # oba fajla → imena: … "vocals_lead", "vocals_back" …, bez "vocals"
def test_player_half_vocals_falls_back_to_vocals(...)           # samo vocals_lead.wav → "vocals", bez "vocals_lead"
def test_player_dodaci_admin_and_user(...)                      # admin s modelima i bez info["vokali"] → True; korisnik → False
def test_commands_vokali_and_klavir(...)                        # nazivi koraka ["karaoke", "akordi"] i ["klavir_sw"], "--samo" u komandi
def test_user_commands_refuse_vokali_and_klavir(...)
def test_song_state_reports_vokali_and_klavir(...)
```
- [ ] **Step 2: Run** `C:\Code\GuitarLab\.venv\Scripts\python -m pytest tests/desktop -q`, expect FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** — `"program: trake glavnog i pratećeg vokala, poslovi vokali i klavir (admin)"`

### Task 5: frontend — mikser, oznake koraka, dugmad

**Files:** Modify `app/src/lib/audio/mixer.ts`, `app/src/components/Mixer.svelte`, `app/src/lib/library/view.ts`, `app/src/lib/types.ts`, `app/src/lib/api.ts` (tip), `app/src/screens/Player.svelte`; Test `app/src/lib/audio/mixer.test.ts`, `app/src/lib/library/view.test.ts`

**Interfaces:**
- Consumes: `player_data.stems`, `player_data.dodaci` (Task 4).
- Produces: `TRACKS` kao `MIX_STEMS`; `isVocal(t) = t === "vocals" || t.startsWith("vocals_")`; `SILENT.karaoke = isVocal`; `BASE.vocals_lead = "Glavni vokal"`, `BASE.vocals_back = "Prateći vokal"`; `STEP.karaoke = "glavni vokal (karaoke)"`, `STEP.klavir_sw = "klavir (SW)"`; `COMMAND.karaoke = "Glavni i prateći vokal"`, `COMMAND.klavir_sw = "Klavir (SW)"`; `Job["kind"]` + `"vokali" | "klavir"`; `PlayerData.dodaci?: { vokali: boolean; klavir: boolean }`.
- Player: u sekciji miksera (admin, kad `data.dodaci?.vokali` / `?.klavir`) dugmad „Dodaj glavni i prateći vokal (~7× dužine pjesme)“ i „Izdvoji klavir (SW, ~8× dužine pjesme)“, pokreću `api.startJob(id, "vokali" | "klavir")` s porukom kao postojeći `job()`.

- [ ] **Step 1: Failing tests**

```ts
it("karaoke utiša oba vokala", () => {
  const m = preset("karaoke", ["vocals_lead", "vocals_back", "bass"]);
  expect(m.volume).toEqual({ vocals_lead: 0, vocals_back: 0, bass: 1 });
});
it("stari sačuvani mikser s trakom vocals se učita bez nje", () => { /* load(id, ["vocals_lead","vocals_back"], storage s {volume:{vocals:0.2}, solo:["vocals"]}) → solo prazan, volume bez vocals */ });
it("oznake koraka vokali i klavir", () => { /* jobLabel({command:"karaoke", step:"karaoke"...}) === "Glavni i prateći vokal" */ });
```
- [ ] **Step 2: Run** `cd app; npx vitest run`, expect FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `npx vitest run` i `npm run check`, expect PASS i 0 grešaka.
- [ ] **Step 5: Commit** — `"mikser: glavni i prateći vokal, Karaoke utiša oba; dugmad za vokale i klavir"`

### Task 6: objavi_modele, dokumentacija, provjera u programu

**Files:** Modify `tools/objavi_modele.py`, `tests/test_objavi_modele.py`, `docs/trening-modela/razdvajanje-traka.md`, `CLAUDE.md` (stavka 12 C), `docs/projekt.json`

- [ ] **Step 1: Failing test** — `test_refuses_admin_only_models`: za svako ime iz `("becruily_guitar.ckpt", "bs_roformer_karaoke_anvuew.ckpt", "BS-Roformer-SW.ckpt", "mvsep_mega_model_bs_roformer_53_stems_v1.ckpt")` objava diže `ValueError`.
- [ ] **Step 2: Run, FAIL. Step 3:** `ADMIN_ONLY = ("becruily", "karaoke", "roformer-sw", "mvsep_mega")` (poređenje malim slovima). **Step 4: PASS.**
- [ ] **Step 5: Dokumentacija** — u `razdvajanje-traka.md` nova sekcija „Faza 11 C“: tabele iz speca (modeli, vokali, klavir, Mega), komande proba (`proba.py`/`lokalni.py` postavke, rezanje glava Mege), zaključak o akustičnoj/električnoj; u `CLAUDE.md` stavka C „urađeno 2026-12-11 na grani `faza11c-trake`“ s kratkim opisom; `docs/projekt.json` stanje faze.
- [ ] **Step 6: Provjera u programu** — na Bajagi: keš `sep/kara_anvuew_o2_mix` kopirati u `sep/karaoke_anvuew` (isti izlaz, bez 50 min čekanja), pokrenuti posao `vokali` iz admin programa (`python -m desktop`), u playeru provjeriti mikser (Glavni vokal, Prateći vokal, bez Vokal) i da Karaoke utiša oba; `vocals_lead + vocals_back == vocals` (max razlika < 1e-4); `python -m tools.mjeri_note --note` za Vokal prije/poslije na Đurđevdanu (koraci `vokali` iz keša `sep/kara_anvuew_o2_mix`).
- [ ] **Step 7: Commit** — `"docs: faza 11 C urađena; objavi_modele odbija modele samo za admina"`
