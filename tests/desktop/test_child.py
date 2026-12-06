"""Poslovi se gase sami kad program nestane (zatvoren prozor konzole): omotač desktop.child prati PID programa."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from desktop.child import PARENT_ENV, alive
from desktop.envs import watched

ROOT = Path(__file__).resolve().parents[2]


def _env(tmp_path, name, body):
    (tmp_path / f"{name}.py").write_text(body, encoding="utf-8")
    return dict(os.environ, PYTHONPATH=os.pathsep.join([str(tmp_path), str(ROOT)]), PYTHONIOENCODING="utf-8",
                **{PARENT_ENV: str(os.getpid())})


def test_watched_wraps_module_commands_only():
    assert watched(["py", "-m", "tools.razdvoji", "Pjesma", "--progress"]) == [
        "py", "-m", "desktop.child", "tools.razdvoji", "Pjesma", "--progress"]
    assert watched(["py", "skripta.py"]) == ["py", "skripta.py"]


def test_child_runs_heavy_import_with_args_and_exit_code(tmp_path):
    # numpy pri uvozu dira standardne ručke; omotač ne smije zablokirati uvoz (stdin se ne čita).
    env = _env(tmp_path, "izlaz", "import sys\nimport numpy\nprint(' '.join(sys.argv[1:]))\nsys.exit(7)\n")
    p = subprocess.run([sys.executable, "-m", "desktop.child", "izlaz", "Đurđevdan", "--x"], env=env, cwd=ROOT,
                       stdin=subprocess.PIPE, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert p.returncode == 7, p.stderr
    assert p.stdout.strip() == "Đurđevdan --x"


def test_child_exits_when_parent_dies(tmp_path):
    env = _env(tmp_path, "spavac", "import time\ntime.sleep(60)\n")
    (tmp_path / "roditelj.py").write_text(
        "import os, subprocess, sys, time\n"
        f"env = dict(os.environ, {PARENT_ENV}=str(os.getpid()))\n"
        "p = subprocess.Popen([sys.executable, '-m', 'desktop.child', 'spavac'], env=env)\n"
        "print(os.getpid(), p.pid, flush=True)\n"
        "time.sleep(60)\n", encoding="utf-8")
    parent = subprocess.Popen([sys.executable, str(tmp_path / "roditelj.py")], env=env, cwd=ROOT,
                              stdout=subprocess.PIPE, text=True)
    real_parent, child = map(int, parent.stdout.readline().split())  # .venv python na Windowsu je pokretač + dijete
    try:
        time.sleep(1.5)
        assert alive(child)  # dok program radi, posao radi
        os.kill(real_parent, signal.SIGTERM)  # zatvoren prozor: program nestaje bez gašenja (Windows: TerminateProcess)
        parent.wait(timeout=15)
        deadline = time.time() + 15
        while alive(child) and time.time() < deadline:
            time.sleep(0.2)
        assert not alive(child)
    finally:
        if parent.poll() is None:
            parent.kill()
        if alive(child):
            subprocess.run(["taskkill", "/PID", str(child), "/T", "/F"] if sys.platform == "win32"
                           else ["kill", "-9", str(child)], capture_output=True)
