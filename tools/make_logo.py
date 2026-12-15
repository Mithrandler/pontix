"""Generează logo-ul Pontix: ceas cu bifă, albastru pe grafit.

Rulare: python tools\\make_logo.py
Scrie assets\\pontix.ico, assets\\pontix.png (512), web\\img\\logo.png (64) și web\\img\\logo.svg.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from logo import BG, BLUE, WHITE, draw_logo  # noqa: E402


def svg() -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="64" height="64">
  <rect width="100" height="100" rx="22" fill="{BG}"/>
  <circle cx="50" cy="50" r="33" fill="none" stroke="{BLUE}" stroke-width="8"/>
  <path d="M50 50V29M50 50H37" fill="none" stroke="{BLUE}" stroke-width="6" stroke-linecap="round"/>
  <path d="M54 66L64 76L84 52" fill="none" stroke="{BG}" stroke-width="17" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M54 66L64 76L84 52" fill="none" stroke="{WHITE}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def main() -> None:
    (ROOT / "assets").mkdir(exist_ok=True)
    (ROOT / "web" / "img").mkdir(parents=True, exist_ok=True)
    big = draw_logo(1024)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    big.resize((256, 256), Image.LANCZOS).save(ROOT / "assets" / "pontix.ico",
                                               sizes=[(n, n) for n in sizes])
    big.resize((512, 512), Image.LANCZOS).save(ROOT / "assets" / "pontix.png")
    big.resize((64, 64), Image.LANCZOS).save(ROOT / "web" / "img" / "logo.png")
    (ROOT / "web" / "img" / "logo.svg").write_text(svg(), encoding="utf-8")
    print("OK")


if __name__ == "__main__":
    main()
