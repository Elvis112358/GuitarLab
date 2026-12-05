"""Ubacuje rezultat analize u web/viewer.html i pravi samostalnu stranicu."""
import json
import sys
from pathlib import Path

data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
tpl = (Path(__file__).parent / "web" / "viewer.html").read_text(encoding="utf-8")
out = Path(sys.argv[2])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(tpl.replace("__DATA__", json.dumps(data, separators=(",", ":"))), encoding="utf-8")
print(out)
