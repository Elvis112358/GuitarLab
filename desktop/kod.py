"""Admin pokreće kod iz repoa: poredi ga s GitHubom i povlači najnoviji kod, ali samo kad to ne može ništa pokvariti
(čist repo, grana main, nema lokalnih commitova koji nisu na GitHubu). Inače samo kaže zašto ne povlači."""
import subprocess
from pathlib import Path

from desktop.envs import popen_kwargs


class KodError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _git(repo: Path, *args: str, timeout: float = 30) -> str | None:
    """Izlaz git komande ili None kad ne uspije (nema gita, nije repo, nema mreže)."""
    try:
        r = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, **popen_kwargs())
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def stanje(repo: Path, fetch: bool = True) -> dict:
    out = {"grana": None, "commit": None, "iza": 0, "ispred": 0, "cisto": False, "moze_povuci": False,
           "poruka": None}
    grana = _git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if grana is None:
        out["poruka"] = "Folder programa nije git repozitorij ili git nije instaliran"
        return out
    fetched = _git(repo, "fetch", "--quiet", "origin", timeout=15) is not None if fetch else True
    counts = _git(repo, "rev-list", "--left-right", "--count", f"{grana}...origin/main") or ""
    ispred, iza = (int(x) for x in counts.split()) if len(counts.split()) == 2 else (0, 0)
    out.update(grana=grana, commit=_git(repo, "rev-parse", "--short", "HEAD"), iza=iza, ispred=ispred,
               cisto=_git(repo, "status", "--porcelain", "--untracked-files=no") == "")
    if grana != "main":
        out["poruka"] = f"Na GitHubu je noviji kod, ali repo je na grani {grana}. Povlači se samo na grani main: kad se grana spoji, prebaci se na main (git checkout main)"
    elif not out["cisto"]:
        out["poruka"] = "Na GitHubu je noviji kod, ali repo ima lokalne izmjene koje nisu commitane, pa se ne povlači"
    elif ispred:
        out["poruka"] = f"Na GitHubu je noviji kod, a ovdje ima {ispred} commit(a) kojih nema na GitHubu; spoji ih ručno (git pull)"
    elif not fetched:
        out["poruka"] = "GitHub nije dostupan; kod se povlači kad bude"
    elif not counts:
        out["poruka"] = "Na GitHubu nema grane main"
    out["moze_povuci"] = out["poruka"] is None and iza > 0
    return out


def povuci(repo: Path) -> dict:
    s = stanje(repo)
    if not s["moze_povuci"]:
        raise KodError(409, s["poruka"] or "Kod je već najnoviji")
    if _git(repo, "pull", "--ff-only", "--quiet", "origin", "main", timeout=120) is None:
        raise KodError(502, "git pull nije uspio; repo nije mijenjan")
    return stanje(repo, fetch=False)
