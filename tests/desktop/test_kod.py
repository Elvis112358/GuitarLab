"""Admin povlači najnoviji kod s GitHuba samo kad je repo čist, na main i iza origina; inače ne dira ništa."""
import subprocess

import pytest
from fastapi.testclient import TestClient

from desktop.kod import KodError, povuci, stanje
from desktop.runtime import Runtime
from desktop.server import create_app
from desktop.settings import Settings
from tests.desktop.conftest import idle_queue


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repos(tmp_path):
    """Origin (bare), klon „admin“ (iza za jedan commit) i klon „drugi“ koji je pushao."""
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    admin, other = tmp_path / "admin", tmp_path / "drugi"
    git(tmp_path, "clone", str(origin), str(admin))
    for repo in (admin,):
        git(repo, "config", "user.email", "t@t"), git(repo, "config", "user.name", "t")
        git(repo, "checkout", "-b", "main")
        (repo / "a.txt").write_text("1", encoding="utf-8")
        git(repo, "add", "a.txt"), git(repo, "commit", "-m", "prvi"), git(repo, "push", "-u", "origin", "main")
    git(tmp_path, "clone", str(origin), str(other))
    git(other, "config", "user.email", "t@t"), git(other, "config", "user.name", "t")
    (other / "b.txt").write_text("novo", encoding="utf-8")
    git(other, "add", "b.txt"), git(other, "commit", "-m", "drugi"), git(other, "push")
    return admin


def test_behind_clean_main_can_pull(repos):
    s = stanje(repos)
    assert s["grana"] == "main" and s["iza"] == 1 and s["ispred"] == 0 and s["cisto"]
    assert s["moze_povuci"] and s["poruka"] is None and len(s["commit"]) >= 7
    after = povuci(repos)
    assert after["iza"] == 0 and not after["moze_povuci"] and (repos / "b.txt").is_file()


def test_local_changes_block_pull(repos):
    (repos / "a.txt").write_text("moja izmjena", encoding="utf-8")
    s = stanje(repos)
    assert not s["moze_povuci"] and "lokalne izmjene" in s["poruka"]
    with pytest.raises(KodError) as e:
        povuci(repos)
    assert e.value.status == 409
    assert (repos / "a.txt").read_text(encoding="utf-8") == "moja izmjena" and not (repos / "b.txt").exists()


def test_other_branch_blocks_pull(repos):
    git(repos, "checkout", "-b", "test")
    s = stanje(repos)
    assert not s["moze_povuci"] and "main" in s["poruka"]


def test_not_a_git_repo(tmp_path):
    s = stanje(tmp_path)
    assert s["grana"] is None and not s["moze_povuci"] and s["poruka"]


def test_unreachable_github_still_reports(repos):
    git(repos, "remote", "set-url", "origin", str(repos.parent / "nema.git"))
    s = stanje(repos)
    assert "GitHub" in s["poruka"] and s["grana"] == "main"


def test_admin_routes(repos, tmp_path):
    rt = Runtime("admin", repos, repos, repos / "m", repos / "guitarlab.json", port=47801, repo=repos)
    app = create_app(Settings(), None, 47801, tmp_path / "nema", jobs=idle_queue(tmp_path), runtime=rt)
    restarted = []
    app.state.restart = lambda: restarted.append(1)
    c = TestClient(app, base_url="http://127.0.0.1:47801")
    assert c.get("/api/admin/kod").json()["iza"] == 1
    assert c.get("/api/info").json()["kod"]["grana"] == "main"
    r = c.post("/api/admin/kod/povuci", json={})
    assert r.status_code == 200 and r.json()["iza"] == 0 and restarted == [1]
    assert c.post("/api/admin/kod/povuci", json={}).status_code == 409
