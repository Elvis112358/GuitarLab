import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(shutil.which("node") is None, reason="Node nije instaliran")
def test_pregled_js_logic():
    r = subprocess.run(["node", "--test", str(ROOT / "tests" / "js" / "pregled.test.js")],
                       capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
