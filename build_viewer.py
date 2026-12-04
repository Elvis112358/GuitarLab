"""Ubacuje rezultat analize u web/viewer.html i pravi samostalnu stranicu."""
import json
import sys
from pathlib import Path

data = json.loads(Path(sys.argv[1]).read_text())
tpl = (Path(__file__).parent / "web" / "viewer.html").read_text()
out = Path(sys.argv[2])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(tpl.replace("__DATA__", json.dumps(data, separators=(",", ":"))))
print(out)
