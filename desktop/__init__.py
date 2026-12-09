"""GuitarLab za računar: lokalni server (127.0.0.1) za biblioteku, poslove, player i pregled akorada."""
import json
from pathlib import Path

__version__ = "0.2.0"


def izmjene() -> list[dict]:
    """Šta je novo po verzijama (najnovija prva), iz desktop/izmjene.json; prazno ako fajl fali ili je pokvaren."""
    try:
        data = json.loads((Path(__file__).parent / "izmjene.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []
