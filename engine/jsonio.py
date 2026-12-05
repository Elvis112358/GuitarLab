"""Čitanje JSON fajlova: prihvata UTF-8 s BOM-om (Notepad, PowerShell) i grešku veže za fajl."""
import json
from pathlib import Path


def read_json(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise ValueError(f"{path}: nije ispravan JSON ({e})") from e
