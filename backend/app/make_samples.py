"""Render the built-in sample agreements to PNG so OCR can be demoed offline.

Usage:  python -m app.make_samples ../samples
"""
from __future__ import annotations

import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .sample_loan import SAMPLES

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]


def _font(size: int):
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def render(text: str, out: Path) -> None:
    width, margin, size = 1400, 80, 30
    font, bold = _font(size), _font(size + 8)
    lines: list[tuple[str, object]] = []
    for i, para in enumerate(text.strip().split("\n")):
        if not para.strip():
            lines.append(("", font))
            continue
        f = bold if i < 2 else font
        for ln in textwrap.wrap(para, width=70):
            lines.append((ln, f))
    height = margin * 2 + len(lines) * int(size * 1.6)
    img = Image.new("RGB", (width, height), (252, 250, 243))
    d = ImageDraw.Draw(img)
    y = margin
    for ln, f in lines:
        d.text((margin, y), ln, fill=(20, 20, 20), font=f)
        y += int(size * 1.6)
    img.save(out)


def main() -> None:
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "samples")
    out_dir.mkdir(parents=True, exist_ok=True)
    for kind, text in SAMPLES.items():
        p = out_dir / f"{kind}_loan.png"
        render(text, p)
        print("wrote", p)


if __name__ == "__main__":
    main()
