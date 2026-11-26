"""Draw the static profile SVGs: the header and the project cards, in both themes.

    pip install fonttools brotli      # once, to measure text for line wrapping
    python scripts/build_assets.py    # writes assets/*.svg

Edit PROJECTS below to change a card, then run the script again.
"""

from __future__ import annotations

import base64
import html
import io
import math
import re
from functools import lru_cache
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

from theme import FONT_DIR, FONTS, THEMES, esc, font_css, grid_defs, sub0, svg_open

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# The period Isochron AI measured for a 0.489 m pendulum (run E4). The header swings at it.
PERIOD_S = 1.3982

PROJECTS = [
    {
        "slug": "isochron",
        "title": "Isochron AI",
        "context": "Meta hackathon, 2026",
        "text": "Point a phone at an experiment and get a measurement with an honest error bar.",
        "reading": "T0 = 1.3982 ± 0.0003 s",
        "note": "the period of a pendulum, from one phone video",
        "stack": "SAM 3.1, Muse Spark, SciPy, FastAPI",
    },
    {
        "slug": "lecture-lens",
        "title": "Lecture Lens",
        "context": "AssemblyAI hackathon, 2026",
        "text": "A voice agent that flags the terms new to your course while the lecturer is still talking.",
        "reading": "18 of 24 terms, ~0.6 s",
        "note": "caught on a live lecture, from speech to text",
        "stack": "AssemblyAI streaming, LLM Gateway, FastAPI",
    },
    {
        "slug": "shorts-pipeline",
        "title": "shorts-pipeline",
        "context": "in progress",
        "text": "An idea goes in, a ready YouTube Short comes out: script, voice, frames, captions, QA.",
        "reading": "20 of 20 videos finished",
        "note": "while 40% of service calls fail on purpose",
        "stack": "Claude, faster-whisper, SQLite, Pydantic",
    },
    {
        "slug": "resto-analytics",
        "title": "resto-analytics",
        "context": "web service",
        "text": "Turns a restaurant's iiko sales export into a summary by menu group, with margins.",
        "reading": "Σ groups = file total",
        "note": "every summary is checked against the report itself",
        "stack": "FastAPI, openpyxl, Docker, 98% test coverage",
    },
    {
        "slug": "repo-pulse",
        "title": "repo-pulse",
        "context": "CLI tool",
        "text": "Point it at any git repository and get one HTML file that shows what really happened.",
        "reading": "0 dependencies",
        "note": "only the standard library and git log",
        "stack": "Python, git, hand-drawn SVG charts",
    },
    {
        "slug": "esf-reconciler",
        "title": "ESF–1C Reconciler",
        "context": "desktop app",
        "text": "Matches Kazakhstan's e-invoices against the 1C books and marks every discrepancy.",
        "reading": "~5,000 invoices in ~3 s",
        "note": "on a real quarter of accounting data",
        "stack": "pandas, RapidFuzz, CustomTkinter, openpyxl",
    },
]


# ---------------------------------------------------------------- text measuring

@lru_cache(maxsize=None)
def _font(family: str):
    f = TTFont(FONT_DIR / f"{FONTS[family]}.woff2")
    return f.getBestCmap(), f["hmtx"].metrics, f["head"].unitsPerEm


def text_width(text: str, family: str, size: float) -> float:
    cmap, hmtx, upm = _font(family)
    return sum(hmtx[cmap[ord(c)]][0] for c in text if ord(c) in cmap) * size / upm


def wrap(text: str, family: str, size: float, width: float) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and text_width(trial, family, size) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line]


def embed_fonts(svg: str) -> str:
    """Replace the full embedded fonts with subsets holding only the characters this SVG uses."""
    chars = set("".join(html.unescape(m) for m in re.findall(r">([^<>]+)<", svg)))
    families = re.findall(r"@font-face\{font-family:(\w+);src:url\([^)]*\) format\('woff2'\);\}", svg)
    css = []
    for family in families:
        font = TTFont(FONT_DIR / f"{FONTS[family]}.woff2")
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern", "liga"]
        opts.desubroutinize = True
        opts.hinting = False
        opts.name_IDs = []
        opts.notdef_outline = False
        sub = subset.Subsetter(opts)
        sub.populate(unicodes=[ord(c) for c in chars] + [0x20])
        sub.subset(font)
        buf = io.BytesIO()
        font.flavor = "woff2"
        font.save(buf)
        data = base64.b64encode(buf.getvalue()).decode()
        css.append(f"@font-face{{font-family:{family};src:url(data:font/woff2;base64,{data}) format('woff2');}}")
    start = svg.index("@font-face")
    end = svg.rindex("format('woff2');}") + len("format('woff2');}")
    return svg[:start] + "\n".join(css) + svg[end:]


# ---------------------------------------------------------------- header

def pendulum_keyframes(theta0: float, steps: int = 48) -> str:
    """θ(t) = θ0·cos(2πt/T), sampled finely enough that linear steps look smooth."""
    frames = []
    for i in range(steps + 1):
        angle = theta0 * math.cos(2 * math.pi * i / steps)
        frames.append(f"{100 * i / steps:.3f}%{{transform:rotate({angle:.3f}deg)}}")
    return "@keyframes swing{" + "".join(frames) + "}"


def header(theme: str) -> str:
    t = THEMES[theme]
    w, h = 1000, 360
    px, py, length, theta0, bob_r = 790, 40, 150, 12.0, 13
    amp = length * math.sin(math.radians(theta0))

    # Sand-pendulum trace: paper moves down under the bob at speed v, so the point d pixels
    # below the top of the strip was drawn d/v seconds ago: x(d) = x_bob(-d/v).
    strip_top, strip_h, wavelength = 214, 86, 62.0
    v = wavelength / PERIOD_S

    def x_bob(time: float) -> float:
        angle = math.radians(theta0) * math.cos(2 * math.pi * time / PERIOD_S)
        return px - length * math.sin(angle)

    pts = []
    d = -wavelength
    while d <= strip_h + 1:
        pts.append(f"{x_bob(-d / v):.2f},{strip_top + d:.2f}")
        d += 1.0
    trace = "M" + " L".join(pts)

    # dashed arc showing the amplitude, centred on the pivot
    arc_r = 118
    ax1 = px - arc_r * math.sin(math.radians(theta0))
    ax2 = px + arc_r * math.sin(math.radians(theta0))
    ay = py + arc_r * math.cos(math.radians(theta0))

    hatch = "".join(
        f'<line x1="{x}" y1="{py}" x2="{x + 8}" y2="{py - 8}"/>' for x in range(px - 44, px + 44, 8)
    )

    css = f"""
{font_css("LMDisplay", "LMItalic", "LMRoman")}
.name{{font:64px LMDisplay,LMMath,serif;fill:{t["ink"]};letter-spacing:-0.5px}}
.sub{{font:26px LMItalic,LMMath,serif;fill:{t["muted"]}}}
.tag{{font:23px LMRoman,LMMath,serif;fill:{t["ink"]}}}
.cap{{font:14.5px LMItalic,LMMath,serif;fill:{t["muted"]}}}
.lbl{{font:18px LMItalic,LMMath,serif;fill:{t["muted"]}}}
.arm{{transform-box:view-box;transform-origin:{px}px {py}px;
      animation:swing {PERIOD_S}s linear infinite}}
.paper{{animation:feed {PERIOD_S}s linear infinite}}
{pendulum_keyframes(theta0)}
@keyframes feed{{from{{transform:translateY(0)}}to{{transform:translateY({wavelength}px)}}}}
@media (prefers-reduced-motion:reduce){{.arm,.paper{{animation:none}}
  .arm{{transform:rotate({theta0}deg)}}}}
"""
    title = "Arman Tashimov, AI student at Pusan National University"
    return f"""{svg_open(w, h, title)}
<style>{css}</style>
<defs>
{grid_defs(t, "g")}
<clipPath id="strip"><rect x="{px - 100}" y="{strip_top}" width="200" height="{strip_h}"/></clipPath>
<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0.45" stop-color="#fff" stop-opacity="1"/>
  <stop offset="1" stop-color="#fff" stop-opacity="0"/>
</linearGradient>
<mask id="fadeMask"><rect x="{px - 100}" y="{strip_top}" width="200" height="{strip_h}" fill="url(#fade)"/></mask>
</defs>
<rect width="{w}" height="{h}" rx="14" fill="{t["paper"]}"/>
<rect width="{w}" height="{h}" rx="14" fill="url(#g)"/>

<text class="name" x="60" y="160">Arman Tashimov</text>
<text class="sub" x="62" y="206">AI student at Pusan National University, Busan</text>
<line x1="62" y1="242" x2="300" y2="242" stroke="{t["rule"]}" stroke-opacity="0.5"/>
<text class="tag" x="62" y="290">Python backends and applied AI,</text>
<text class="tag" x="62" y="320">with the numbers to show they work.</text>

<g stroke="{t["ink"]}" stroke-opacity="0.55" stroke-width="1.2">{hatch}
  <line x1="{px - 48}" y1="{py}" x2="{px + 48}" y2="{py}" stroke-width="1.6" stroke-opacity="0.8"/>
</g>
<line x1="{px}" y1="{py}" x2="{px}" y2="{py + length + 22}" stroke="{t["ink"]}"
      stroke-opacity="0.35" stroke-dasharray="3 5"/>
<path d="M{ax1:.2f} {ay:.2f} A{arc_r} {arc_r} 0 0 0 {ax2:.2f} {ay:.2f}" fill="none"
      stroke="{t["ink"]}" stroke-opacity="0.4" stroke-dasharray="2 4"/>
<text class="lbl" x="{ax2 + 8:.1f}" y="{ay + 4:.1f}">θ</text>

<g clip-path="url(#strip)" mask="url(#fadeMask)">
  <g class="paper"><path d="{trace}" fill="none" stroke="{t["accent"]}" stroke-width="1.8"
     stroke-linecap="round" stroke-linejoin="round"/></g>
</g>

<g class="arm">
  <line x1="{px}" y1="{py}" x2="{px}" y2="{py + length}" stroke="{t["ink"]}" stroke-width="1.6"/>
  <circle cx="{px}" cy="{py + length}" r="{bob_r}" fill="{t["accent"]}"/>
  <circle cx="{px - 4}" cy="{py + length - 4}" r="3.5" fill="{t["paper"]}" fill-opacity="0.35"/>
</g>
<circle cx="{px}" cy="{py}" r="3" fill="{t["ink"]}"/>

<text class="cap" x="{px}" y="{strip_top + strip_h + 24}" text-anchor="middle">Fig. 1. This one swings at {sub0("T0 = 1.3982 s,", 14.5)}</text>
<text class="cap" x="{px}" y="{strip_top + strip_h + 42}" text-anchor="middle">the period Isochron AI measured from a phone video.</text>
</svg>
"""


# ---------------------------------------------------------------- cards

def card(p: dict, theme: str) -> str:
    t = THEMES[theme]
    w, h, pad = 600, 290, 34
    lines = wrap(p["text"], "LMRoman", 21, w - 2 * pad)
    assert len(lines) <= 2, f"{p['slug']}: text needs {len(lines)} lines, shorten it"
    title_w = text_width(p["title"], "LMBold", 31)
    ctx_w = text_width(p["context"], "LMItalic", 17)
    assert title_w + ctx_w + 24 < w - 2 * pad, f"{p['slug']}: title and context collide"

    body = "".join(
        f'<text class="body" x="{pad}" y="{108 + i * 29}">{esc(line)}</text>'
        for i, line in enumerate(lines)
    )
    css = f"""
{font_css("LMBold", "LMRoman", "LMItalic", "LMMono")}
.title{{font:31px LMBold,LMMath,serif;fill:{t["ink"]}}}
.ctx{{font:17px LMItalic,LMMath,serif;fill:{t["muted"]}}}
.body{{font:21px LMRoman,LMMath,serif;fill:{t["ink"]}}}
.read{{font:27px LMMono,LMMath,monospace;fill:{t["accent"]}}}
.note{{font:17px LMItalic,LMMath,serif;fill:{t["muted"]}}}
.stack{{font:16.5px LMRoman,LMMath,serif;fill:{t["muted"]}}}
"""
    uid = f"g-{p['slug']}"
    return f"""{svg_open(w, h, f"{p['title']}: {p['text']}")}
<style>{css}</style>
<defs>{grid_defs(t, uid)}</defs>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" fill="{t["paper"]}"
      stroke="{t["rule"]}" stroke-opacity="0.45"/>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="10" fill="url(#{uid})"/>
<text class="title" x="{pad}" y="62">{esc(p["title"])}</text>
<text class="ctx" x="{w - pad}" y="60" text-anchor="end">{esc(p["context"])}</text>
{body}
<text class="read" x="{pad}" y="198">{sub0(p["reading"], 27)}</text>
<text class="note" x="{pad}" y="224">{esc(p["note"])}</text>
<line x1="{pad}" y1="246" x2="{w - pad}" y2="246" stroke="{t["rule"]}" stroke-opacity="0.35"/>
<text class="stack" x="{pad}" y="272">{esc(p["stack"])}</text>
</svg>
"""


def main() -> None:
    (ASSETS / "cards").mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        (ASSETS / f"header-{theme}.svg").write_text(embed_fonts(header(theme)), encoding="utf-8")
        for p in PROJECTS:
            (ASSETS / "cards" / f"{p['slug']}-{theme}.svg").write_text(embed_fonts(card(p, theme)), encoding="utf-8")
    print(f"wrote {2 + 2 * len(PROJECTS)} files to {ASSETS}")


if __name__ == "__main__":
    main()
