"""Ubacuje rezultat analize u web/viewer.html i pravi samostalnu stranicu.

  python build_viewer.py analysis.json izlaz.html [audio.mp3]

Ako je dat audio, stranica ga sama učita (relativna putanja od izlaza); inače ga korisnik bira dugmetom.
"""
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

sys.stdout.reconfigure(encoding="utf-8")
data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
tpl = (Path(__file__).parent / "web" / "viewer.html").read_text(encoding="utf-8")
out = Path(sys.argv[2])
out.parent.mkdir(parents=True, exist_ok=True)
audio = ""
if len(sys.argv) > 3:
    audio = quote(Path(os.path.relpath(Path(sys.argv[3]).resolve(), out.parent.resolve())).as_posix())
html = tpl.replace("__DATA__", json.dumps(data, separators=(",", ":"))).replace("__AUDIO__", audio)
out.write_text(html, encoding="utf-8")
print(out)
