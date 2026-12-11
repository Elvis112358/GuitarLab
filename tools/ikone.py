"""Ikone programa (.ico): zaobljen kvadrat boje tolexa, krem slovo G i lampica u boji akcenta.

  python -m tools.ikone   → desktop/ikone/guitarlab.ico (narandžasta) i guitarlab-admin.ico (cijan)
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent
SIZES = [(16, 16), (32, 32), (48, 48), (256, 256)]
BG, TEXT = "#121819", "#F2EADB"


def _font(size: int):
    for name in ("bahnschrift.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def make(out: Path, accent: str) -> None:
    n = 256
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, n - 9, n - 9), radius=52, fill=BG)
    d.text((n * 0.46, n * 0.53), "G", font=_font(190), fill=TEXT, anchor="mm")
    r = 22
    cx, cy = n - 62, n - 62
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=accent)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    im.save(out, format="ICO", sizes=SIZES)


def main() -> int:
    folder = REPO / "desktop" / "ikone"
    make(folder / "guitarlab.ico", "#FF8A3D")
    make(folder / "guitarlab-admin.ico", "#4FC3D9")
    print("Ikone:", folder)
    return 0


if __name__ == "__main__":
    sys.exit(main())
