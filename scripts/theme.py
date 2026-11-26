"""Shared look for every SVG on the profile: palettes, fonts and the grid paper.

Standard library only, so the GitHub Action can import it without installing anything.

Two themes, both drafting materials:
  dark  - cyanotype blueprint: Prussian blue paper, pale cyan lines, sodium-lamp amber
  light - green engineering pad: pale green paper, green grid, navy ink, red pen
"""

from __future__ import annotations

import base64
import json
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

FONT_DIR = Path(__file__).parent / "fonts"

THEMES = {
    "dark": {
        "paper": "#0F2D4A",
        "grid": "#8FC1E3",
        "grid_minor": 0.07,
        "grid_major": 0.15,
        "ink": "#EEF4F8",
        "muted": "#A7C0D4",
        "rule": "#8FC1E3",
        "accent": "#FFB547",
        "series": ["#FFB547", "#8FC1E3", "#5E9CC8", "#3F78A6", "#C9DCEA", "#7E97AD"],
    },
    "light": {
        "paper": "#F2F6EF",
        "grid": "#3F7A55",
        "grid_minor": 0.09,
        "grid_major": 0.18,
        "ink": "#16233A",
        "muted": "#4D5B6E",
        "rule": "#3F7A55",
        "accent": "#C2342B",
        "series": ["#C2342B", "#16233A", "#3F7A55", "#6F8FB8", "#9DB49F", "#A9B2BF"],
    },
}

# family name used in CSS -> font file
FONTS = {
    "LMDisplay": "lmroman17-regular",
    "LMRoman": "lmroman10-regular",
    "LMItalic": "lmroman10-italic",
    "LMBold": "lmroman10-bold",
    "LMMono": "lmmono10-regular",
    "LMMath": "lmmath-subset",  # only θ and ≈, used as a fallback
}


def font_css(*families: str) -> str:
    """@font-face rules with the fonts embedded, so the SVG looks the same everywhere."""
    rules = []
    for family in (*families, "LMMath"):
        data = base64.b64encode((FONT_DIR / f"{FONTS[family]}.woff2").read_bytes()).decode()
        rules.append(
            f"@font-face{{font-family:{family};"
            f"src:url(data:font/woff2;base64,{data}) format('woff2');}}"
        )
    return "\n".join(rules)


def grid_defs(t: dict, uid: str, minor: int = 10, major: int = 50) -> str:
    """A <pattern> of graph paper: thin lines every `minor`, stronger every `major`."""
    lines = []
    for i in range(0, major, minor):
        op = t["grid_major"] if i == 0 else t["grid_minor"]
        lines.append(
            f'<path d="M{i} 0V{major}M0 {i}H{major}" stroke="{t["grid"]}" '
            f'stroke-opacity="{op}" stroke-width="1" fill="none"/>'
        )
    return (
        f'<pattern id="{uid}" width="{major}" height="{major}" patternUnits="userSpaceOnUse">'
        + "".join(lines)
        + "</pattern>"
    )


@lru_cache(maxsize=None)
def _widths() -> dict:
    return json.loads((FONT_DIR / "widths.json").read_text(encoding="utf-8"))


def text_width(text: str, family: str, size: float) -> float:
    """Advance width of `text` in pixels, from the widths table (no font library needed)."""
    table = _widths()[family]
    return sum(table.get(c, 500) for c in text) * size / 1000


def esc(s: str) -> str:
    return escape(str(s), {'"': "&quot;"})


def sub0(text: str, size: float) -> str:
    """Escape text and draw 'T0' as T with a subscript zero (the fonts have no ₀)."""
    if "T0" not in text:
        return esc(text)
    before, after = text.split("T0", 1)
    shift = round(size * 0.22, 1)
    return (
        f'{esc(before)}T<tspan font-size="{round(size * 0.7, 1)}" dy="{shift}">0</tspan>'
        f'<tspan dy="-{shift}">{esc(after)}</tspan>'
    )


def svg_open(w: int, h: int, title: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>'
    )
