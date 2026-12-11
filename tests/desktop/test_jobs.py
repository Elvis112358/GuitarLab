"""Red poslova: redoslijed, dvije trake, napredak, greške, otkazivanje cijelog stabla procesa."""
import subprocess
import sys
import time
from urllib.parse import quote

import pytest

from desktop.envs import venv_python
from desktop.jobs import JobQueue, commands_for
from desktop.library import resolve
from tests.desktop.conftest import DJ, QUEEN, SMAK, make_client, make_library

PY = sys.executable


def wait_for(cond, timeout=15.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


def script(code: str) -> list[str]:
    return [PY, "-c", code]


def waits_for(flag) -> str:
    return f"import time,pathlib\nwhile not pathlib.Path(r'{flag}').exists(): time.sleep(0.05)\n"


@pytest.fixture
def lib(tmp_path):
    return make_library(tmp_path), tmp_path


def queue(tmp_path, table):
    """table: (kind, song_id) → [(naziv, komanda)]."""
    q = JobQueue(tmp_path, commands=lambda kind, ref, root: table[(kind, ref.id)])
    return q


def test_jobs_run_in_order_one_at_a_time(lib):
    s, root = lib
    a, b = resolve(s, f"training:{SMAK}"), resolve(s, f"training:{DJ}")
    q = queue(root, {("razdvajanje", a.id): [("razdvajanje", script(waits_for(root / "f1")))],
                     ("razdvajanje", b.id): [("razdvajanje", script("pass"))]})
    try:
        j1, j2 = q.submit("razdvajanje", a), q.submit("razdvajanje", b)
        assert wait_for(lambda: j1.state == "radi")
        time.sleep(0.3)
        assert j2.state == "ceka"
        (root / "f1").write_text("")
        assert wait_for(lambda: j1.state == "gotovo" and j2.state == "gotovo")
    finally:
        q.shutdown()


def test_light_lane_runs_beside_heavy(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    q = queue(root, {("analiza", a.id): [("akordi", script(waits_for(root / "f1")))],
                     ("priprema", a.id): [("priprema", script("pass"))]})
    try:
        heavy, light = q.submit("analiza", a), q.submit("priprema", a)
        assert (heavy.lane, light.lane) == ("teski", "laki")
        assert wait_for(lambda: light.state == "gotovo")
        assert heavy.state == "radi"
    finally:
        (root / "f1").write_text("")
        q.shutdown()


def test_progress_lines_update_job(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    code = ("import json,sys,time,pathlib\nprint('nije json');print(json.dumps({'korak':'demucs6s','gotovo':0.5}),flush=True)\n"
            + waits_for(root / "f1"))
    q = queue(root, {("razdvajanje", a.id): [("razdvajanje", script(code))]})
    try:
        j = q.submit("razdvajanje", a)
        assert wait_for(lambda: j.step == "demucs6s")
        assert j.progress == 0.5 and j.command == "razdvajanje"
        (root / "f1").write_text("")
        assert wait_for(lambda: j.state == "gotovo")
    finally:
        q.shutdown()


def test_error_keeps_last_stderr_line(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    code = "import sys\nsys.stderr.write('x\\nGreška: nema fajla\\n\\n');sys.exit(1)"
    q = queue(root, {("analiza", a.id): [("razdvajanje", script(code)), ("akordi", script("open('ne_smije','w')"))]})
    try:
        j = q.submit("analiza", a)
        assert wait_for(lambda: j.state == "greska")
        assert j.error == "Greška: nema fajla"
        assert not (root / "ne_smije").exists()
    finally:
        q.shutdown()


def _alive(pid: int) -> bool:
    if sys.platform == "win32":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    import os
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def test_cancel_kills_grandchild(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    pidfile = root / "pid.txt"
    child = f"import os,time;open(r'{pidfile}','w').write(str(os.getpid()));time.sleep(60)"
    code = f"import subprocess,sys,time\nsubprocess.Popen([sys.executable,'-c',{child!r}])\ntime.sleep(60)"
    q = queue(root, {("razdvajanje", a.id): [("razdvajanje", script(code))]})
    try:
        j = q.submit("razdvajanje", a)
        assert wait_for(lambda: pidfile.exists() and pidfile.read_text())
        pid = int(pidfile.read_text())
        assert _alive(pid)
        q.cancel(j.id)
        assert wait_for(lambda: j.state == "otkazano")
        assert wait_for(lambda: not _alive(pid), 5)
    finally:
        q.shutdown()


def test_cancel_removes_unfinished_steps(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    step = a.work_dir / "sep" / "demucs6s"
    done = a.work_dir / "sep" / "gotov"
    code = (f"import pathlib,time\np=pathlib.Path(r'{step}');p.mkdir(parents=True);(p/'.nedovrseno').write_text('')\n"
            f"pathlib.Path(r'{done}').mkdir(parents=True)\ntime.sleep(60)")
    q = queue(root, {("razdvajanje", a.id): [("razdvajanje", script(code))]})
    try:
        j = q.submit("razdvajanje", a)
        assert wait_for(lambda: (step / ".nedovrseno").exists())
        q.cancel(j.id)
        assert wait_for(lambda: j.state == "otkazano")
        assert not step.exists() and done.exists()
    finally:
        q.shutdown()


def test_cancel_waiting_job(lib):
    s, root = lib
    a, b = resolve(s, f"training:{SMAK}"), resolve(s, f"training:{DJ}")
    q = queue(root, {("razdvajanje", a.id): [("razdvajanje", script(waits_for(root / "f1")))],
                     ("razdvajanje", b.id): [("razdvajanje", script("open('ne_smije','w')"))]})
    try:
        j1, j2 = q.submit("razdvajanje", a), q.submit("razdvajanje", b)
        q.cancel(j2.id)
        assert j2.state == "otkazano"
        (root / "f1").write_text("")
        assert wait_for(lambda: j1.state == "gotovo")
        time.sleep(0.3)
        assert not (root / "ne_smije").exists()
    finally:
        q.shutdown()


def test_same_job_not_duplicated(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    q = queue(root, {("analiza", a.id): [("akordi", script(waits_for(root / "f1")))]})
    try:
        assert q.submit("analiza", a).id == q.submit("analiza", a).id
        assert q.for_song(a.id).kind == "analiza"
    finally:
        (root / "f1").write_text("")
        q.shutdown()


def test_venv_python_both_layouts(tmp_path):
    with pytest.raises(FileNotFoundError):
        venv_python(tmp_path, ".venv-sep")
    (tmp_path / ".venv-sep" / "bin").mkdir(parents=True)
    (tmp_path / ".venv-sep" / "bin" / "python").write_text("")
    assert venv_python(tmp_path, ".venv-sep") == tmp_path / ".venv-sep" / "bin" / "python"
    (tmp_path / ".venv-sep" / "Scripts").mkdir()
    (tmp_path / ".venv-sep" / "Scripts" / "python.exe").write_text("")
    assert venv_python(tmp_path, ".venv-sep") == tmp_path / ".venv-sep" / "Scripts" / "python.exe"


def test_commands_for_real_kinds(lib):
    s, root = lib
    (root / ".venv-sep" / "Scripts").mkdir(parents=True)
    (root / ".venv-sep" / "Scripts" / "python.exe").write_text("")
    q = resolve(s, f"batch2:{QUEEN}")
    (name, cmd), = commands_for("razdvajanje", q, root)
    assert name == "razdvajanje" and cmd[1:4] == ["-m", "tools.razdvoji", QUEEN]
    assert cmd[cmd.index("--training") + 1] == str(root / "training" / "batch2") and cmd[-1] == "--progress"
    names = [n for n, _ in commands_for("analiza", q, root)]
    assert names == ["razdvajanje", "akordi"]
    (n, cmd), = commands_for("priprema", q, root)
    assert cmd[1:4] == ["-m", "desktop.priprema", QUEEN] and cmd[cmd.index("--gt") + 1] == str(root / "ground_truth")
    with pytest.raises(ValueError):
        commands_for("nesto", q, root)


def test_priprema_for_lyrics_only_aligns_words_first(lib):
    s, root = lib
    for venv in (".venv-sep", ".venv-tekst"):
        (root / venv / "Scripts").mkdir(parents=True)
        (root / venv / "Scripts" / "python.exe").write_text("")
    q = resolve(s, f"batch2:{QUEEN}")
    (q.dir / "akordi.txt").write_text("[Strofa]\nprvi red\ndrugi red\n", encoding="utf-8")
    steps = commands_for("priprema", q, root)
    assert [n for n, _ in steps] == ["trake", "rijeci", "priprema"]  # nema vokala: prvo DSP trake
    assert steps[0][1][-1] == "--trake"
    rij = steps[1][1]
    assert rij[0] == str(root / ".venv-tekst" / "Scripts" / "python.exe")
    assert rij[1:4] == ["-m", "tools.poravnaj_tekst", QUEEN]
    (q.work_dir / "stems_model").mkdir(parents=True)
    (q.work_dir / "stems_model" / "vocals.wav").write_text("")
    assert [n for n, _ in commands_for("priprema", q, root)] == ["rijeci", "priprema"]


def test_jobs_routes(lib):
    s, root = lib
    sid = f"training:{SMAK}"
    q = queue(root, {("razdvajanje", sid): [("razdvajanje", script("pass"))]})
    with make_client(s, dist=root / "nema", jobs=q) as c:
        r = c.post(f"/api/songs/{quote(sid, safe='')}/jobs", json={"vrsta": "razdvajanje"})
        assert r.status_code == 200 and r.json()["kind"] == "razdvajanje"
        jid = r.json()["id"]
        assert wait_for(lambda: c.get("/api/jobs").json()["jobs"][0]["state"] == "gotovo")
        song = next(x for x in c.get("/api/songs").json()["songs"] if x["id"] == sid)
        assert song["posao"]["id"] == jid
        assert c.post(f"/api/songs/{quote(sid, safe='')}/jobs", json={"vrsta": "brisanje"}).status_code == 400
        assert c.post("/api/jobs/nema/cancel", json={}).status_code == 404
        assert c.post(f"/api/jobs/{jid}/cancel", json={}).json()["state"] == "gotovo"


def test_upload_starts_analysis(lib):
    s, root = lib
    q = JobQueue(root, commands=lambda kind, ref, r: [("akordi", script("pass"))])
    with make_client(s, dist=root / "nema", jobs=q) as c:
        r = c.post("/api/songs/upload", params={"name": "Nova.mp3"}, content=b"ID3" + bytes(10),
                   headers={"Content-Type": "audio/mpeg"})
        assert r.json()["job"]["kind"] == "analiza"


def test_model_download_waits_for_running_analysis():
    # Novi modeli se ne smiju skidati dok razdvajanje koristi stare (Windows ne da zamijeniti otvoren fajl).
    from desktop.jobs import LANE
    assert LANE["modeli"] == LANE["razdvajanje"] == LANE["analiza"]


def _venv(root, name=".venv-sep", basic_pitch=True):
    (root / name / "Scripts").mkdir(parents=True)
    (root / name / "Scripts" / "python.exe").write_text("")
    if basic_pitch:
        (root / name / "Lib" / "site-packages" / "basic_pitch").mkdir(parents=True)
    return root / name / "Scripts" / "python.exe"


def test_analiza_includes_gitara_step(lib):
    s, root = lib
    py = _venv(root)
    q = resolve(s, f"batch2:{QUEEN}")
    steps = commands_for("analiza", q, root)
    assert [n for n, _ in steps] == ["razdvajanje", "stereo", "gitara", "akordi"]
    cmd = steps[2][1]
    assert cmd[0] == str(py) and cmd[1:4] == ["-m", "tools.note_gitare", QUEEN]
    assert cmd[cmd.index("--training") + 1] == str(root / "training" / "batch2") and cmd[-1] == "--progress"


def test_analiza_skips_gitara_without_basic_pitch(lib):
    s, root = lib
    _venv(root, basic_pitch=False)
    q = resolve(s, f"batch2:{QUEEN}")
    assert [n for n, _ in commands_for("analiza", q, root)] == ["razdvajanje", "akordi"]  # ni stereo bez nota


def test_basic_pitch_ready_layouts(tmp_path):
    from desktop.jobs import basic_pitch_ready

    py = _venv(tmp_path, basic_pitch=False)
    assert basic_pitch_ready(py) is False
    (tmp_path / "py" / "Lib" / "site-packages" / "basic_pitch").mkdir(parents=True)  # ugrađeni Python
    (tmp_path / "py" / "python.exe").write_text("")
    assert basic_pitch_ready(tmp_path / "py" / "python.exe") is True


def test_gitara_failure_does_not_stop_job(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    fail = "import sys\nsys.stderr.write('basic-pitch pao\\n');sys.exit(3)"
    q = queue(root, {("analiza", a.id): [("gitara", script(fail)), ("akordi", script("open('stigao','w')"))]})
    try:
        j = q.submit("analiza", a)
        assert wait_for(lambda: j.state in ("gotovo", "greska"))
        assert j.state == "gotovo" and j.error is None
        assert (root / "stigao").exists()
    finally:
        q.shutdown()


def test_korisnik_analiza_uses_sep_python_for_gitara(lib, monkeypatch, tmp_path):
    from types import SimpleNamespace

    import desktop.modeli
    from desktop.jobs import make_commands

    s, root = lib
    py = tmp_path / "py" / "python.exe"
    py.parent.mkdir()
    py.write_text("")
    (tmp_path / "py" / "Lib" / "site-packages" / "basic_pitch").mkdir(parents=True)
    cfg = tmp_path / "v4.json"
    cfg.write_text("{}")
    monkeypatch.setattr(desktop.modeli, "engine_config", lambda d: cfg)
    rt = SimpleNamespace(korisnik=True, sep_python=lambda: py, models=tmp_path / "modeli")
    q = resolve(s, f"batch2:{QUEEN}")
    steps = make_commands(rt)("analiza", q, root)
    assert [n for n, _ in steps] == ["razdvajanje", "gitara", "akordi"]
    cmd = steps[1][1]
    assert cmd[0] == str(py) and cmd[cmd.index("--config") + 1] == str(cfg)


def test_analiza_admin_has_stereo_step_before_gitara(lib):
    import sys

    from desktop.jobs import OPTIONAL_STEPS

    s, root = lib
    _venv(root)
    q = resolve(s, f"batch2:{QUEEN}")
    steps = dict(commands_for("analiza", q, root))
    cmd = steps["stereo"]
    assert cmd[0] == sys.executable and cmd[1:4] == ["-m", "tools.gitare_stereo", QUEEN] and cmd[-1] == "--progress"
    assert "stereo" in OPTIONAL_STEPS


def test_commands_vokali_and_klavir(lib):
    s, root = lib
    (root / ".venv-sep" / "Scripts").mkdir(parents=True)
    (root / ".venv-sep" / "Scripts" / "python.exe").write_text("")
    q = resolve(s, f"batch2:{QUEEN}")
    steps = commands_for("vokali", q, root)
    assert [n for n, _ in steps] == ["karaoke", "akordi"]
    cmd = steps[0][1]
    assert cmd[1:4] == ["-m", "tools.razdvoji", QUEEN] and cmd[cmd.index("--samo") + 1] == "karaoke"
    assert cmd[-1] == "--progress" and steps[1][1][1:4] == ["-m", "engine", "analyze-stems"]
    (n, cmd), = commands_for("klavir", q, root)
    assert n == "klavir_sw" and cmd[cmd.index("--samo") + 1] == "klavir"


def test_user_commands_refuse_vokali_and_klavir(lib, monkeypatch, tmp_path):
    from types import SimpleNamespace

    import desktop.modeli
    from desktop.jobs import make_commands

    s, root = lib
    monkeypatch.setattr(desktop.modeli, "engine_config", lambda d: tmp_path / "v4.json")
    rt = SimpleNamespace(korisnik=True, sep_python=lambda: tmp_path / "python.exe", models=tmp_path / "modeli")
    q = resolve(s, f"batch2:{QUEEN}")
    for kind in ("vokali", "klavir", "rijeci"):
        with pytest.raises(ValueError, match="korisničke verzije"):
            make_commands(rt)(kind, q, root)


def test_commands_rijeci(lib):
    """Poravnaj s vokalom iz pogleda Uz pjesmu: uvijek računa iznova (--ponovo), u .venv-tekst, teška traka."""
    from desktop.jobs import LANE
    s, root = lib
    for venv in (".venv-sep", ".venv-tekst"):
        (root / venv / "Scripts").mkdir(parents=True)
        (root / venv / "Scripts" / "python.exe").write_text("")
    q = resolve(s, f"batch2:{QUEEN}")
    (q.work_dir / "stems_model").mkdir(parents=True)
    (q.work_dir / "stems_model" / "vocals.wav").write_text("")
    (n, cmd), = commands_for("rijeci", q, root)
    assert n == "rijeci" and cmd[0] == str(root / ".venv-tekst" / "Scripts" / "python.exe")
    assert cmd[1:4] == ["-m", "tools.poravnaj_tekst", QUEEN] and "--ponovo" in cmd and "--tekst" in cmd
    assert cmd[-1] == "--progress"
    assert LANE["rijeci"] == "teski"


def test_commands_rijeci_ne_treba_venv_sep(lib):
    s, root = lib
    (root / ".venv-tekst" / "Scripts").mkdir(parents=True)
    (root / ".venv-tekst" / "Scripts" / "python.exe").write_text("")
    q = resolve(s, f"batch2:{QUEEN}")
    (n, _), = commands_for("rijeci", q, root)
    assert n == "rijeci"


def test_commands_priprema_ne_treba_venv_sep(lib):
    """Pripremi pregled za nacrt s akordima koristi samo glavni Python: bez .venv-sep ne smije pasti."""
    s, root = lib
    q = resolve(s, f"batch2:{QUEEN}")
    (n, cmd), = commands_for("priprema", q, root)
    assert n == "priprema" and cmd[1:4] == ["-m", "desktop.priprema", QUEEN]


# --- nivoi analize (spec 2026-12-11-nivoi-analize) ---

def _models(root, *names):
    from tools import razdvoji
    files = {"becruily": (razdvoji.GUITAR_CKPT, razdvoji.GUITAR_YAML), "karaoke": (razdvoji.KARAOKE_CKPT, razdvoji.KARAOKE_YAML),
             "sw": (razdvoji.SW_CKPT, razdvoji.SW_YAML)}
    d = root / ".venv-sep" / "models"
    d.mkdir(parents=True, exist_ok=True)
    for n in names:
        for f in files[n]:
            (d / f).write_text("x")


def _stems(ref, **info):
    import json
    d = ref.work_dir / "stems_model"
    d.mkdir(parents=True, exist_ok=True)
    for n in ("vocals", "drums", "bass", "other", "guitar", "piano"):
        (d / f"{n}.wav").write_text("")
    (d / "info.json").write_text(json.dumps(info), encoding="utf-8")


@pytest.mark.parametrize("nivo,want", [
    ("brza", ["razdvajanje", "akordi"]),
    ("srednja", ["razdvajanje", "stereo", "gitara", "akordi"]),
    ("duboka", ["razdvajanje", "karaoke", "klavir_sw", "stereo", "gitara", "akordi"]),
])
def test_nivoi_sastav(lib, nivo, want):
    s, root = lib
    _venv(root)
    _models(root, "becruily", "karaoke", "sw")
    q = resolve(s, f"batch2:{QUEEN}")
    steps = commands_for("analiza", q, root, nivo)
    assert [n for n, _ in steps] == want
    assert ("--bez-becruily" in steps[0][1]) == (nivo != "duboka")
    assert "--progress" in dict(steps)["akordi"]


def test_nivo_none_je_srednja(lib):
    s, root = lib
    _venv(root)
    q = resolve(s, f"batch2:{QUEEN}")
    assert [n for n, _ in commands_for("analiza", q, root)] == [n for n, _ in commands_for("analiza", q, root, "srednja")]


def test_los_nivo_greska(lib):
    s, root = lib
    _venv(root)
    with pytest.raises(ValueError):
        commands_for("analiza", resolve(s, f"batch2:{QUEEN}"), root, "xyz")


def test_duboka_bez_modela_preskace_vokal_i_klavir(lib):
    s, root = lib
    _venv(root)
    q = resolve(s, f"batch2:{QUEEN}")
    assert [n for n, _ in commands_for("analiza", q, root, "duboka")] == ["razdvajanje", "stereo", "gitara", "akordi"]


def test_duboka_s_tekstom_dodaje_tekst(lib):
    s, root = lib
    _venv(root)
    _venv(root, ".venv-tekst", basic_pitch=False)
    q = resolve(s, f"batch2:{QUEEN}")
    (q.dir / "akordi.txt").write_text("[Strofa]\nprvi red\n", encoding="utf-8")
    steps = commands_for("analiza", q, root, "duboka")
    assert [n for n, _ in steps][-2:] == ["rijeci", "priprema"]
    assert "--tekst" not in steps[-2][1]
    assert "tekst" not in [n for n, _ in commands_for("analiza", q, root, "srednja")]


def test_analiza_uvijek_razdvaja(lib):
    """Prije posla analize kuka skloni aktivne trake, pa razdvajanje ide uvijek (izlazi modela su u kešu sep/)."""
    s, root = lib
    _venv(root)
    _models(root, "becruily", "karaoke", "sw")
    q = resolve(s, f"batch2:{QUEEN}")
    _stems(q, guitar_model="becruily", guitar_share=0.5, vokali="anvuew", klavir="sw")
    for nivo in ("brza", "srednja", "duboka"):  # korisnicka: test_commands_korisnicka
        assert [n for n, _ in commands_for("analiza", q, root, nivo)][0] == "razdvajanje"
    assert [n for n, _ in commands_for("analiza", q, root, "duboka")] == [
        "razdvajanje", "karaoke", "klavir_sw", "stereo", "gitara", "akordi"]


def test_commands_korisnicka(lib):
    s, root = lib
    _venv(root)
    _models(root, "becruily")
    (root / "engine" / "verzije").mkdir(parents=True)
    for v in ("v3", "v4"):
        (root / "engine" / "verzije" / f"{v}.json").write_text("{}", encoding="utf-8")
    q = resolve(s, f"batch2:{QUEEN}")
    (q.dir / "akordi.txt").write_text("[Strofa]\nprvi red\n", encoding="utf-8")
    steps = commands_for("analiza", q, root, "korisnicka")
    assert [n for n, _ in steps] == ["razdvajanje", "akordi"]
    assert "--bez-becruily" in steps[0][1]
    cfg = steps[1][1][steps[1][1].index("--config") + 1]
    assert cfg.endswith("v4.json") and "--progress" in steps[1][1]


def test_commands_becruily(lib, monkeypatch, tmp_path):
    """Dodatak „Becruily gitara“ poslije Brze ili Srednje: ponovo razdvaja s becruilyjem, pa note (ako ih je bilo) i akordi."""
    from types import SimpleNamespace

    import desktop.modeli
    from desktop.jobs import make_commands

    s, root = lib
    _venv(root)
    _models(root, "becruily")
    q = resolve(s, f"batch2:{QUEEN}")
    _stems(q, guitar_model="htdemucs_6s", guitar_share=0.5)
    steps = commands_for("becruily", q, root)
    assert [n for n, _ in steps] == ["razdvajanje", "akordi"]
    assert "--bez-becruily" not in steps[0][1] and "--samo" not in steps[0][1]
    (q.work_dir / "note_gitare.json").write_text("{}", encoding="utf-8")  # note su s Demucs gitare: računaju se ponovo
    assert [n for n, _ in commands_for("becruily", q, root)] == ["razdvajanje", "stereo", "gitara", "akordi"]
    monkeypatch.setattr(desktop.modeli, "engine_config", lambda d: tmp_path / "v4.json")
    rt = SimpleNamespace(korisnik=True, sep_python=lambda: tmp_path / "py.exe", models=tmp_path / "modeli")
    with pytest.raises(ValueError):
        make_commands(rt)("becruily", q, root)


def test_commands_gitare(lib, monkeypatch, tmp_path):
    from types import SimpleNamespace

    import desktop.modeli
    from desktop.jobs import make_commands

    s, root = lib
    _venv(root)
    q = resolve(s, f"batch2:{QUEEN}")
    assert [n for n, _ in commands_for("gitare", q, root)] == ["stereo", "gitara", "akordi"]
    monkeypatch.setattr(desktop.modeli, "engine_config", lambda d: tmp_path / "v4.json")
    rt = SimpleNamespace(korisnik=True, sep_python=lambda: tmp_path / "py.exe", models=tmp_path / "modeli")
    with pytest.raises(ValueError):
        make_commands(rt)("gitare", q, root)
    assert [n for n, _ in make_commands(rt)("analiza", q, root, nivo="duboka")][-1] == "akordi"  # korisnik ignoriše nivo


def test_phases_of_grupise_analizu():
    from desktop.jobs import phases_of

    ph = phases_of("analiza", ["razdvajanje", "stereo", "gitara", "akordi"])
    assert [p["id"] for p in ph] == ["razdvajanje", "gitare", "akordi"]
    assert ph[1]["koraci"] == ["stereo", "gitara"] and ph[1]["stanje"] == "ceka"
    assert [p["id"] for p in phases_of("priprema", ["rijeci", "priprema"])] == ["rijeci", "priprema"]


def _queue_b(root, table, brzine, duzina=lambda ref: 100.0):
    return JobQueue(root, commands=lambda kind, ref, r, **kw: table[(kind, ref.id)], brzine=brzine, duzina=duzina)


def test_posao_biljezi_faze_i_brzinu(lib, tmp_path):
    from desktop.trajanja import Brzine

    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    b = Brzine(tmp_path / "t.json")
    q = _queue_b(root, {("analiza", a.id): [("razdvajanje", script("import time; time.sleep(0.2)")),
                                            ("akordi", script("pass"))]}, b)
    try:
        j = q.submit("analiza", a)
        assert j.phases[0]["procjena_s"] == 150.0 and j.phases[1]["procjena_s"] == 50.0
        assert wait_for(lambda: j.state == "gotovo")
        assert [p["stanje"] for p in j.phases] == ["gotovo", "gotovo"]
        assert all(p["trajanje_s"] > 0 for p in j.phases)
        assert b.get("razdvajanje") != 1.5
        d = j.to_dict()
        assert {"nivo", "phases", "pocetak", "korak_pocetak"} <= set(d)
    finally:
        q.shutdown()


def test_becruily_procjena_s_becruily_brzinom(lib, tmp_path):
    from desktop.trajanja import Brzine

    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    q = _queue_b(root, {("becruily", a.id): [("razdvajanje", script("pass")), ("akordi", script("pass"))]},
                 Brzine(tmp_path / "t.json"))
    try:
        j = q.submit("becruily", a)
        assert j.phases[0]["procjena_s"] == 650.0
        assert wait_for(lambda: j.state == "gotovo")
    finally:
        q.shutdown()


def test_brzine_iz_dvije_trake_istovremeno(tmp_path):
    """Teška i laka traka bilježe brzine u isto vrijeme: fajl ostaje ispravan i nijedan upis ne pada."""
    import json
    import threading

    from desktop.trajanja import Brzine

    b = Brzine(tmp_path / "t.json")
    errors = []

    def rec(prefix):
        try:
            for i in range(300):
                b.zabiljezi(f"{prefix}{i}", 1.0, 10.0)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=rec, args=(p,)) for p in ("a", "b", "c", "d")]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert errors == []
    assert len(json.loads((tmp_path / "t.json").read_text(encoding="utf-8"))) == 1200


def test_brzina_samo_za_uspjesan_korak(lib, tmp_path):
    from desktop.trajanja import Brzine

    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    b = Brzine(tmp_path / "t.json")
    q = _queue_b(root, {("analiza", a.id): [("gitara", script("import sys; sys.exit(3)")),
                                            ("akordi", script("import sys; sys.exit(1)"))]}, b)
    try:
        j = q.submit("analiza", a)
        assert wait_for(lambda: j.state in ("gotovo", "greska"))
        assert j.state == "greska"
        assert b.get("gitara") == 1.2 and b.get("akordi") == 0.5
        assert j.phases[-1]["stanje"] == "greska"
    finally:
        q.shutdown()


def test_bez_duzine_nema_procjene_ni_biljezenja(lib, tmp_path):
    from desktop.trajanja import Brzine

    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    b = Brzine(tmp_path / "t.json")
    q = _queue_b(root, {("analiza", a.id): [("akordi", script("pass"))]}, b, duzina=lambda ref: None)
    try:
        j = q.submit("analiza", a)
        assert j.phases[0]["procjena_s"] is None
        assert wait_for(lambda: j.state == "gotovo")
        assert not (tmp_path / "t.json").exists()
    finally:
        q.shutdown()


def test_submit_prosljeduje_nivo(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    q = JobQueue(root, commands=lambda kind, ref, r, nivo=None: [(nivo or "nema", script("pass"))])
    try:
        j = q.submit("analiza", a, nivo="brza")
        assert j.steps == ["brza"] and j.to_dict()["nivo"] == "brza"
    finally:
        q.shutdown()


def _nivo_queue(root, seen):
    def cmds(kind, ref, r, nivo=None):
        seen.append((kind, nivo))
        return [("akordi", script("pass"))]
    return JobQueue(root, commands=cmds)


def test_upload_s_nivoom(lib):
    s, root = lib
    seen = []
    with make_client(s, dist=root / "nema", jobs=_nivo_queue(root, seen)) as c:
        r = c.post("/api/songs/upload", params={"name": "Nova.mp3", "nivo": "brza"}, content=b"ID3" + bytes(10),
                   headers={"Content-Type": "audio/mpeg"})
        assert r.json()["job"]["nivo"] == "brza" and seen == [("analiza", "brza")]


def test_upload_los_nivo(lib):
    s, root = lib
    with make_client(s, dist=root / "nema", jobs=_nivo_queue(root, [])) as c:
        r = c.post("/api/songs/upload", params={"name": "Losa.mp3", "nivo": "xyz"}, content=b"ID3" + bytes(10),
                   headers={"Content-Type": "audio/mpeg"})
        assert r.status_code == 400
        assert not (root / "moje" / "Losa").exists()


def test_jobs_nivo_samo_za_analizu(lib):
    s, root = lib
    seen = []
    sid = quote(f"training:{SMAK}", safe="")
    with make_client(s, dist=root / "nema", jobs=_nivo_queue(root, seen)) as c:
        assert c.post(f"/api/songs/{sid}/jobs", json={"vrsta": "razdvajanje", "nivo": "brza"}).json()["nivo"] is None
        assert c.post(f"/api/songs/{sid}/jobs", json={"vrsta": "analiza", "nivo": "duboka"}).json()["nivo"] == "duboka"
        assert c.post(f"/api/songs/{sid}/jobs", json={"vrsta": "analiza", "nivo": "xyz"}).status_code == 400
        assert ("razdvajanje", None) in seen and ("analiza", "duboka") in seen


def test_nivoi_ruta(lib, tmp_path):
    import json

    from desktop.trajanja import Brzine

    s, root = lib
    q = JobQueue(root, commands=lambda kind, ref, r, **kw: [], brzine=Brzine(tmp_path / "t.json"))
    with make_client(s, dist=root / "nema", jobs=q) as c:
        d = c.get("/api/analiza/nivoi").json()
        assert d["trajanje_s"] == 240 and [n["id"] for n in d["nivoi"]] == ["brza", "srednja", "duboka", "korisnicka"]
        p = [n["procjena_s"] for n in d["nivoi"]]
        assert p[0] < p[1] < p[2] and p[3] == p[0]
        ref = resolve(s, f"training:{SMAK}")
        ref.work_dir.mkdir(parents=True, exist_ok=True)
        (ref.work_dir / "analysis.json").write_text(json.dumps({"duration": 120}), encoding="utf-8")
        d = c.get("/api/analiza/nivoi", params={"song": f"training:{SMAK}"}).json()
        assert d["trajanje_s"] == 120 and d["nivoi"][0]["procjena_s"] == p[0] / 2


def test_dodaci_gitare(lib):
    from desktop.player import dodaci

    s, root = lib
    ref = resolve(s, f"training:{SMAK}")
    st = {"trake": "gotove", "vokali": None, "klavir": None}
    assert dodaci(st, root, ref.work_dir)["gitare"] is True
    ref.work_dir.mkdir(parents=True, exist_ok=True)
    (ref.work_dir / "note_gitare.json").write_text("{}", encoding="utf-8")
    assert dodaci(st, root, ref.work_dir)["gitare"] is False
    assert dodaci({**st, "trake": "nema"}, root, ref.work_dir)["gitare"] is False
    assert dodaci(st, None, ref.work_dir) == {"vokali": False, "klavir": False, "gitare": False, "becruily": False}
    with make_client(s, dist=root / "nema") as c:
        assert all("dodaci" in x for x in c.get("/api/songs").json()["songs"])


def test_dodaci_becruily(lib):
    """Dugme „Becruily gitara“: gitara je glavni instrument, trake su s Demucs gitarom, model postoji."""
    from desktop.player import dodaci

    s, root = lib
    ref = resolve(s, f"training:{SMAK}")
    models = root / ".venv-sep" / "models"
    st = {"trake": "gotove", "vokali": None, "klavir": None, "guitar_model": "htdemucs_6s", "guitar_share": 0.37}
    assert dodaci(st, models, ref.work_dir)["becruily"] is False  # nema modela
    _models(root, "becruily")
    assert dodaci(st, models, ref.work_dir)["becruily"] is True
    assert dodaci({**st, "guitar_model": "becruily"}, models, ref.work_dir)["becruily"] is False
    assert dodaci({**st, "guitar_share": 0.05}, models, ref.work_dir)["becruily"] is False
    assert dodaci({**st, "guitar_share": None}, models, ref.work_dir)["becruily"] is False
    assert dodaci({**st, "trake": "nema"}, models, ref.work_dir)["becruily"] is False


def test_admin_brzine_u_folderu_podataka(lib, monkeypatch, tmp_path):
    """Admin rt.data je repo: izmjerene brzine idu u folder podataka (GUITARLAB_DATA), ne u korijen repoa."""
    from desktop.server import create_app
    from engine.config import AnalysisConfig

    s, root = lib
    monkeypatch.setenv("GUITARLAB_DATA", str(tmp_path / "podaci"))
    app = create_app(s, AnalysisConfig(), 47800, root / "nema")
    try:
        assert app.state.jobs.brzine.path == tmp_path / "podaci" / "trajanja.json"
    finally:
        app.state.jobs.shutdown()


class Kuke:
    def __init__(self, fail_pocetak=False, fail_kraj=False):
        self.calls, self.fail_pocetak, self.fail_kraj = [], fail_pocetak, fail_kraj

    def pocetak(self, job):
        self.calls.append(("pocetak", job.state))
        if self.fail_pocetak:
            raise OSError("ne mogu skloniti analizu")

    def kraj(self, job):
        self.calls.append(("kraj", job.state))
        if self.fail_kraj:
            raise RuntimeError("kuka pala")


def kuke_queue(root, table, kuke):
    return JobQueue(root, commands=lambda kind, ref, root: table[(kind, ref.id)], kuke=kuke)


def test_kuke_pocetak_i_kraj_redom(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    k = Kuke()
    q = kuke_queue(root, {("razdvajanje", a.id): [("razdvajanje", script("pass"))]}, k)
    try:
        j = q.submit("razdvajanje", a)
        assert wait_for(lambda: len(k.calls) == 2)
        assert k.calls == [("pocetak", "radi"), ("kraj", "gotovo")] and j.state == "gotovo"
    finally:
        q.shutdown()


def test_kuke_pocetak_greska_ne_pokrece_korake(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    k = Kuke(fail_pocetak=True)
    flag = root / "pokrenut"
    q = kuke_queue(root, {("razdvajanje", a.id): [("razdvajanje", script(f"open(r'{flag}','w')"))]}, k)
    try:
        j = q.submit("razdvajanje", a)
        assert wait_for(lambda: j.state == "greska")
        assert j.error == "ne mogu skloniti analizu" and not flag.exists()
        assert wait_for(lambda: k.calls == [("pocetak", "radi"), ("kraj", "greska")])
    finally:
        q.shutdown()


def test_kuke_kraj_na_gresci_i_otkazu(lib):
    s, root = lib
    a, b = resolve(s, f"training:{SMAK}"), resolve(s, f"training:{DJ}")
    k = Kuke()
    q = kuke_queue(root, {("razdvajanje", a.id): [("razdvajanje", script("import sys; sys.exit(3)"))],
                          ("razdvajanje", b.id): [("razdvajanje", script(waits_for(root / "nikad")))]}, k)
    try:
        ja = q.submit("razdvajanje", a)
        assert wait_for(lambda: ("kraj", "greska") in k.calls)
        jb = q.submit("razdvajanje", b)
        assert wait_for(lambda: jb.state == "radi" and jb.proc is not None)
        q.cancel(jb.id)
        assert wait_for(lambda: ("kraj", "otkazano") in k.calls)
        assert ja.state == "greska" and jb.state == "otkazano"
    finally:
        q.shutdown()


def test_kuke_otkazan_dok_ceka_bez_kuka(lib):
    s, root = lib
    a, b = resolve(s, f"training:{SMAK}"), resolve(s, f"training:{DJ}")
    k = Kuke()
    q = kuke_queue(root, {("razdvajanje", a.id): [("razdvajanje", script(waits_for(root / "f1")))],
                          ("razdvajanje", b.id): [("razdvajanje", script("pass"))]}, k)
    try:
        q.submit("razdvajanje", a)
        jb = q.submit("razdvajanje", b)
        q.cancel(jb.id)
        (root / "f1").write_text("")
        assert wait_for(lambda: ("kraj", "gotovo") in k.calls)
        time.sleep(0.3)
        assert k.calls == [("pocetak", "radi"), ("kraj", "gotovo")]
    finally:
        q.shutdown()


def test_kuke_kraj_izuzetak_ne_rusi_posao(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    k = Kuke(fail_kraj=True)
    q = kuke_queue(root, {("razdvajanje", a.id): [("razdvajanje", script("pass"))]}, k)
    try:
        j = q.submit("razdvajanje", a)
        assert wait_for(lambda: len(k.calls) == 2)
        assert j.state == "gotovo"
        b = q.submit("razdvajanje", a)  # radnik je živ i poslije pale kuke
        assert wait_for(lambda: b.state == "gotovo")
    finally:
        q.shutdown()


def test_upload_korisnicka(lib):
    s, root = lib
    seen = []
    with make_client(s, dist=root / "nema", jobs=_nivo_queue(root, seen)) as c:
        r = c.post("/api/songs/upload", params={"name": "Nova.mp3", "nivo": "korisnicka"}, content=b"ID3" + bytes(10),
                   headers={"Content-Type": "audio/mpeg"})
        assert r.json()["job"]["nivo"] == "korisnicka" and seen == [("analiza", "korisnicka")]


def test_server_kuke_ima_nacrt(lib):
    from types import SimpleNamespace

    from desktop.server import _kuke

    s, root = lib
    k = _kuke(s)
    ref = resolve(s, f"training:{SMAK}")
    job = SimpleNamespace(song_id=ref.id)
    assert k.ima_nacrt(SimpleNamespace(song_id="nema:nicega")) is False
    gt = ref.source.gt / f"{ref.folder}.json"
    gt.parent.mkdir(parents=True, exist_ok=True)
    existed = gt.is_file()
    if not existed:
        gt.write_text("{}", encoding="utf-8")
    assert k.ima_nacrt(job) is True


def test_commands_tekst(lib):
    s, root = lib
    _venv(root)
    _venv(root, ".venv-tekst", basic_pitch=False)
    q = resolve(s, f"batch2:{QUEEN}")
    (q.dir / "akordi.txt").write_text("[Strofa]\nprvi red\n", encoding="utf-8")
    _stems(q)
    (q.work_dir / "stems_model" / "vocals.wav").write_text("")
    assert [n for n, _ in commands_for("tekst", q, root)] == ["rijeci", "priprema"]
    j = JobQueue(root, commands=lambda kind, ref, r, **kw: []).submit("tekst", q)
    assert j.kind == "tekst"


def test_commands_tekst_odbija_akorde(lib):
    s, root = lib
    q = resolve(s, f"batch2:{QUEEN}")
    (q.dir / "akordi.txt").write_text("[Strofa]\nAm   C\nprvi red\n", encoding="utf-8")
    with pytest.raises(ValueError):
        commands_for("tekst", q, root)


def test_kuke_jedan_posao_po_pjesmi(lib):
    s, root = lib
    a = resolve(s, f"training:{SMAK}")
    q = kuke_queue(root, {("razdvajanje", a.id): [("razdvajanje", script(waits_for(root / "kraj")))],
                          ("priprema", a.id): [("priprema", script("pass"))]}, Kuke())
    try:
        j = q.submit("razdvajanje", a)
        assert q.submit("razdvajanje", a) is j
        with pytest.raises(ValueError):
            q.submit("priprema", a)
    finally:
        (root / "kraj").write_text("")
        q.shutdown()
