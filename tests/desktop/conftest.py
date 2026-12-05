import pytest
from fastapi.testclient import TestClient

from desktop.server import create_app
from desktop.settings import Settings
from engine.config import AnalysisConfig

BASE = "http://127.0.0.1:47800"


def make_client(settings=None, dist=None, **kw) -> TestClient:
    app = create_app(settings or Settings(), AnalysisConfig(), 47800, dist, **kw)
    return TestClient(app, base_url=BASE)


@pytest.fixture
def client(tmp_path):
    with make_client(dist=tmp_path / "nema") as c:
        yield c
