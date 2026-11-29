#!/usr/bin/env python3
"""Generate theme-aware (dark + light) GitHub activity cards for the profile README.

Reads the public contribution calendar from https://github.com/users/<user>/contributions and
writes assets/github-activity-dark.svg and assets/github-activity-light.svg. If GitHub cannot be
reached or the page has no calendar, the script exits non-zero and leaves the old SVGs untouched.
"""
from __future__ import annotations

import html
import os
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

USER = os.environ.get("GH_USER", "rafahim")
ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
FONT = "Inter, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"

THEMES = {
    "dark": dict(card="#0B1426", stroke="#1E3A5F", title="#F8FAFC", muted="#94A3B8", num="#38BDF8",
                 divider="#1E293B", levels=["#16233A", "#0C4A6E", "#0369A1", "#0EA5E9", "#38BDF8"]),
    "light": dict(card="#FFFFFF", stroke="#E2E8F0", title="#0F172A", muted="#64748B", num="#0284C7",
                  divider="#E2E8F0", levels=["#E8EEF5", "#BAE6FD", "#7DD3FC", "#0EA5E9", "#0369A1"]),
}


def fetch_days() -> list[tuple[date, int, int]]:
    req = urllib.request.Request(f"https://github.com/users/{USER}/contributions",
                                 headers={"User-Agent": "RA-Fahim-GitHub-README-Activity/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        page = r.read().decode("utf-8", "replace")

    counts: dict[str, int] = {}
    for m in re.finditer(r"<tool-tip\b[^>]*\bfor=\"([^\"]+)\"[^>]*>([^<]*)</tool-tip>", page):
        n = re.match(r"\s*(\d[\d,]*)\s+contribution", m.group(2))
        counts[m.group(1)] = int(n.group(1).replace(",", "")) if n else 0

    days = []
    for tag in re.findall(r"<td\b[^>]*ContributionCalendar-day[^>]*>", page):
        d = re.search(r'data-date="([\d-]+)"', tag)
        i = re.search(r'\bid="([^"]+)"', tag)
        lv = re.search(r'data-level="(\d)"', tag)
        if d and lv:
            days.append((date.fromisoformat(d.group(1)), counts.get(i.group(1), 0) if i else 0, int(lv.group(1))))
    days.sort(key=lambda x: x[0])
    if not days:
        raise RuntimeError("No contribution calendar found")
    return days


def streaks(days):
    active = [c > 0 for _, c, _ in days]
    longest = run = 0
    for a in active:
        run = run + 1 if a else 0
        longest = max(longest, run)
    cur, i = 0, len(active) - 1
    if i >= 0 and not active[i]:  # today may not have contributions yet
        i -= 1
    while i >= 0 and active[i]:
        cur += 1
        i -= 1
    return cur, longest


def render(theme: str, days, stamp: str) -> str:
    T = THEMES[theme]
    total = sum(c for _, c, _ in days)
    cur, longest = streaks(days)
    active_days = sum(1 for _, c, _ in days if c > 0)

    W, PAD = 860, 34
    CELL, GAP = 12, 3
    first = days[0][0]
    offset = (first.weekday() + 1) % 7  # GitHub weeks start on Sunday
    weeks = (offset + len(days) + 6) // 7
    grid_w = weeks * CELL + (weeks - 1) * GAP
    gx = (W - grid_w) / 2
    gy = 178
    H = 336

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
           f'aria-label="{USER} GitHub activity: {total} contributions in the last year">',
           f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="16" fill="{T["card"]}" stroke="{T["stroke"]}"/>',
           f'<g font-family="{FONT}">',
           f'<text x="{PAD}" y="42" font-size="15" font-weight="700" fill="{T["title"]}">Contribution activity</text>',
           f'<text x="{W-PAD}" y="42" font-size="12" font-weight="600" fill="{T["muted"]}" text-anchor="end">@{USER} · LAST 12 MONTHS</text>']

    stats = [(f"{total:,}", "CONTRIBUTIONS"), (f"{cur}", "CURRENT STREAK (DAYS)"),
             (f"{longest}", "LONGEST STREAK (DAYS)"), (f"{active_days}", "ACTIVE DAYS")]
    colw = (W - 2 * PAD) / len(stats)
    for i, (num, label) in enumerate(stats):
        x = PAD + colw * i + colw / 2
        if i:
            out.append(f'<line x1="{PAD + colw*i:.1f}" y1="66" x2="{PAD + colw*i:.1f}" y2="112" stroke="{T["divider"]}"/>')
        out.append(f'<text x="{x:.1f}" y="97" font-size="32" font-weight="800" fill="{T["num"]}" text-anchor="middle">{num}</text>')
        out.append(f'<text x="{x:.1f}" y="118" font-size="10" font-weight="700" letter-spacing="1.2" fill="{T["muted"]}" text-anchor="middle">{label}</text>')

    # month labels
    last_month = None
    for idx, (d, _, _) in enumerate(days):
        w = (offset + idx) // 7
        if d.month != last_month and d.day <= 7:
            if not (w == 0 and d.day > 1 and False):
                out.append(f'<text x="{gx + w*(CELL+GAP):.1f}" y="{gy-9}" font-size="10" font-weight="600" fill="{T["muted"]}">{d.strftime("%b")}</text>')
            last_month = d.month
    # cells
    for idx, (d, c, lv) in enumerate(days):
        w, r = (offset + idx) // 7, (offset + idx) % 7
        x, y = gx + w * (CELL + GAP), gy + r * (CELL + GAP)
        tip = f"{c} contribution{'s' if c != 1 else ''} on {d.strftime('%b %d, %Y')}"
        out.append(f'<rect x="{x:.1f}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{T["levels"][lv]}"><title>{html.escape(tip)}</title></rect>')

    # legend + footer
    ly = H - 22
    out.append(f'<text x="{PAD}" y="{ly+3}" font-size="10" fill="{T["muted"]}">Updated {stamp} · auto-generated</text>')
    lx = W - PAD - 5 * (CELL + 4) - 60
    out.append(f'<text x="{lx}" y="{ly+3}" font-size="10" fill="{T["muted"]}" text-anchor="end">Less</text>')
    for i, col in enumerate(T["levels"]):
        out.append(f'<rect x="{lx + 8 + i*(CELL+4)}" y="{ly-8}" width="{CELL}" height="{CELL}" rx="3" fill="{col}"/>')
    out.append(f'<text x="{lx + 8 + 5*(CELL+4) + 2}" y="{ly+3}" font-size="10" fill="{T["muted"]}">More</text>')
    out.append("</g></svg>")
    return "\n".join(out)


def main() -> int:
    try:
        days = fetch_days()
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        for theme in THEMES:
            svg = render(theme, days, stamp)
            path = ASSETS / f"github-activity-{theme}.svg"
            old = path.read_text(encoding="utf-8") if path.exists() else ""
            # ignore the date-only change so the bot does not commit every day for nothing
            strip = lambda s: re.sub(r"Updated [\d-]+", "Updated", s)
            if strip(old) != strip(svg):
                path.write_text(svg, encoding="utf-8")
                print(f"Updated {path.name}")
            else:
                print(f"{path.name} already current")
        return 0
    except Exception as exc:  # fail safe: keep existing SVGs
        print(f"GitHub activity generation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
