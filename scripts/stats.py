"""Draw the activity card from live GitHub data, in the same style as the rest of the profile.

Runs in the GitHub Action (see .github/workflows/profile.yml), standard library only:

    GITHUB_TOKEN=... python scripts/stats.py Giochvanno dist
    python scripts/stats.py Giochvanno dist --sample     # made-up numbers, to check the layout
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from theme import THEMES, esc, font_css, grid_defs, svg_open, text_width

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests(first: 1) { totalCount }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar { totalContributions }
    }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""

SAMPLE = {
    "repos": 21,
    "stars": 12,
    "contributions": 1180,
    "commits": 960,
    "prs": 9,
    "languages": [("Python", 840_000), ("HTML", 120_000), ("JavaScript", 60_000),
                  ("CSS", 25_000), ("Shell", 8_000), ("Dockerfile", 3_000), ("Makefile", 1_000)],
}


def fetch(login: str, token: str) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"])
    u = payload["data"]["user"]
    sizes: dict[str, int] = {}
    for repo in u["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            sizes[edge["node"]["name"]] = sizes.get(edge["node"]["name"], 0) + edge["size"]
    return {
        "repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "contributions": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "commits": u["contributionsCollection"]["totalCommitContributions"],
        "prs": u["pullRequests"]["totalCount"],
        "languages": sorted(sizes.items(), key=lambda kv: -kv[1]),
    }


def top_languages(langs: list[tuple[str, int]], keep: int = 5) -> list[tuple[str, float]]:
    total = sum(size for _, size in langs) or 1
    top = [(name, size / total) for name, size in langs[:keep]]
    rest = sum(size for _, size in langs[keep:]) / total
    if rest > 0:
        top.append(("other", rest))
    return top


def render(d: dict, theme: str, today: datetime) -> str:
    t = THEMES[theme]
    w, h = 1000, 300
    rows = [
        ("public repositories", d["repos"]),
        ("stars earned", d["stars"]),
        ("contributions in the last year", d["contributions"]),
        ("commits in the last year", d["commits"]),
        ("pull requests opened", d["prs"]),
    ]
    left, value_x, top, step = 44, 448, 116, 34
    table = []
    for i, (label, value) in enumerate(rows):
        y = top + i * step
        table.append(
            f'<text class="lbl" x="{left}" y="{y}">{esc(label)}</text>'
            f'<text class="val" x="{value_x}" y="{y}" text-anchor="end">{value:,}</text>'
        )
    # dotted leaders between label and value, like a table of contents
    leaders = "".join(
        f'<line x1="{left + text_width(label, "LMRoman", 19) + 10:.1f}" y1="{top + i * step}" '
        f'x2="{value_x - text_width(f"{value:,}", "LMMono", 23) - 10:.1f}" y2="{top + i * step}"/>'
        for i, (label, value) in enumerate(rows)
    )

    langs = top_languages(d["languages"])
    bar_x, bar_w, bar_y = 530, 426, 112
    segs, x = [], bar_x
    for i, (_, share) in enumerate(langs):
        seg_w = bar_w * share
        segs.append(
            f'<rect x="{x:.2f}" y="{bar_y}" width="{max(seg_w - 1.5, 0):.2f}" height="12" '
            f'fill="{t["series"][i % len(t["series"])]}"/>'
        )
        x += seg_w
    legend = []
    for i, (name, share) in enumerate(langs):
        col, row = i % 2, i // 2
        lx, ly = bar_x + col * 216, 160 + row * 34
        legend.append(
            f'<rect x="{lx}" y="{ly - 11}" width="12" height="12" fill="{t["series"][i % len(t["series"])]}"/>'
            f'<text class="lbl" x="{lx + 20}" y="{ly}">{esc(name)}</text>'
            f'<text class="pct" x="{lx + 196}" y="{ly}" text-anchor="end">{share * 100:.1f}%</text>'
        )

    css = f"""
{font_css("LMRoman", "LMItalic", "LMMono")}
.head{{font:22px LMItalic,LMMath,serif;fill:{t["ink"]}}}
.lbl{{font:19px LMRoman,LMMath,serif;fill:{t["muted"]}}}
.val{{font:23px LMMono,LMMath,monospace;fill:{t["ink"]}}}
.pct{{font:18px LMMono,LMMath,monospace;fill:{t["ink"]}}}
"""
    stamp = f"{today.day} {today:%B %Y}"
    return f"""{svg_open(w, h, f"GitHub activity of the profile, measured on {stamp}")}
<style>{css}</style>
<defs>{grid_defs(t, "gs")}</defs>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t["paper"]}"
      stroke="{t["rule"]}" stroke-opacity="0.45"/>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="url(#gs)"/>
<text class="head" x="{left}" y="62">My GitHub, measured on {esc(stamp)}</text>
<text class="head" x="{bar_x}" y="62">Languages in my own repositories</text>
<line x1="{left}" y1="80" x2="{w - left}" y2="80" stroke="{t["rule"]}" stroke-opacity="0.35"/>
<line x1="490" y1="96" x2="490" y2="{h - 34}" stroke="{t["rule"]}" stroke-opacity="0.35"/>
<g stroke="{t["muted"]}" stroke-opacity="0.45" stroke-dasharray="1 5" stroke-linecap="round">{leaders}</g>
{"".join(table)}
{"".join(segs)}
{"".join(legend)}
</svg>
"""


def main() -> None:
    login, out = sys.argv[1], Path(sys.argv[2])
    data = SAMPLE if "--sample" in sys.argv else fetch(login, os.environ["GITHUB_TOKEN"])
    out.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc)
    for theme in THEMES:
        (out / f"stats-{theme}.svg").write_text(render(data, theme, today), encoding="utf-8")
    print(json.dumps({k: v for k, v in data.items() if k != "languages"}), "->", out)


if __name__ == "__main__":
    main()
