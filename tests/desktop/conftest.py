import pytest
from fastapi.testclient import TestClient

from desktop.server import create_app
from desktop.settings import Settings
from engine.config import AnalysisConfig

BASE = "http://127.0.0.1:47800"


def idle_queue(root):
    """Red poslova koji ništa ne pokreće (testovi nikad ne pokreću pravo razdvajanje)."""
    import sys

    from desktop.jobs import JobQueue
    return JobQueue(root, commands=lambda kind, ref, r: [(kind, [sys.executable, "-c", "pass"])])


def make_client(settings=None, dist=None, **kw) -> TestClient:
    from pathlib import Path
    kw.setdefault("jobs", idle_queue(Path(dist or ".").parent))
    app = create_app(settings or Settings(), AnalysisConfig(), 47800, dist, **kw)
    return TestClient(app, base_url=BASE)


@pytest.fixture
def client(tmp_path):
    with make_client(dist=tmp_path / "nema") as c:
        yield c


def write_wav(path, seconds=1.0, sr=22050, freq=220.0):
    import numpy as np
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    t = np.arange(int(seconds * sr)) / sr
    sf.write(str(path), (0.2 * np.sin(2 * np.pi * freq * t)).astype(np.float32), sr)
    return path


SMAK, DJ, QUEEN = "Smak - Ljudi nije fer", "Bijelo Dugme - Đurđevdan", "Queen - You Don't Fool Me"


def make_library(root):
    """Dva izvora iz repoa (training, batch2 unutar njega) i izvor moje; par sintetičkih pjesama."""
    from desktop.settings import Settings, Source
    tr, wk, gt = root / "training", root / "work", root / "ground_truth"
    write_wav(tr / SMAK / "audio.wav")
    (tr / SMAK / "akordi.txt").write_text("[Strofa]\nAm   C\nla la\n", encoding="utf-8")
    (tr / DJ).mkdir(parents=True)
    (tr / DJ / "audio.mp3").write_bytes(b"ID3" + bytes(997))
    (tr / "Prazan").mkdir()
    (tr / "README.md").write_text("x", encoding="utf-8")
    write_wav(tr / "batch2" / QUEEN / "audio.wav")
    (tr / "batch2" / "README.md").write_text("x", encoding="utf-8")
    (root / "moje").mkdir()
    gt.mkdir()
    return Settings([Source("training", "Trening", tr, wk, gt),
                     Source("batch2", "Batch 2", tr / "batch2", wk / "batch2", gt),
                     Source("moje", "Moje pjesme", root / "moje", root / "moje", gt)], "moje")


@pytest.fixture(autouse=True)
def _no_real_message_box(monkeypatch):
    """Testovi nikad ne otvaraju pravu Windows poruku (desktop.logovi.fatal bez konzole)."""
    from desktop import logovi
    monkeypatch.setattr(logovi, "_message_box", lambda text: None)
