#!/usr/bin/env python3
"""Sync the portfolio project-count badge in README.md from rafahim.com/sitemap.xml.

The portfolio sitemap is generated from the same published project collection used by
/projects, including newly published CMS projects. If the sitemap cannot be fetched or
contains no project URLs, the script fails safely and leaves README.md unchanged.
"""
from __future__ import annotations

import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse, unquote

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
SITEMAP_URL = "https://rafahim.com/sitemap.xml"
START = "<!-- PORTFOLIO_PROJECT_COUNT:START -->"
END = "<!-- PORTFOLIO_PROJECT_COUNT:END -->"


def fetch_project_count() -> int:
    request = urllib.request.Request(
        SITEMAP_URL,
        headers={"User-Agent": "RA-Fahim-GitHub-README-Sync/1.0"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        xml_data = response.read()

    root = ET.fromstring(xml_data)
    projects: set[str] = set()
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] != "loc" or not element.text:
            continue
        parsed = urlparse(element.text.strip())
        if parsed.scheme not in {"http", "https"} or parsed.netloc.lower() != "rafahim.com":
            continue
        parts = [unquote(part) for part in parsed.path.strip("/").split("/") if part]
        # Match only canonical detail pages: /projects/<slug>, not /projects itself.
        if len(parts) == 2 and parts[0].lower() == "projects" and parts[1]:
            projects.add(parts[1].lower())

    if not projects:
        raise RuntimeError("No published project detail URLs were found in rafahim.com/sitemap.xml")
    return len(projects)


def main() -> int:
    try:
        count = fetch_project_count()
        content = README.read_text(encoding="utf-8")
        pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
        matches = list(pattern.finditer(content))
        if len(matches) != 1:
            raise RuntimeError(f"Expected exactly one project-count marker block; found {len(matches)}")

        # Show the live count as N+ and link directly to the full portfolio project index.
        badge = (
            f'<a href="https://rafahim.com/projects"><img '
            f'src="https://img.shields.io/badge/{count}%2B-Portfolio%20Projects-168FC1?style=for-the-badge&labelColor=0C1D37" '
            f'alt="{count}+ portfolio projects — auto-synced from rafahim.com" /></a>'
        )
        replacement = f"{START}\n{badge}\n{END}"
        updated = pattern.sub(lambda _: replacement, content, count=1)
        if updated != content:
            README.write_text(updated, encoding="utf-8")
            print(f"Updated portfolio project count to {count}+")
        else:
            print(f"Portfolio project count is already current: {count}+")
        return 0
    except Exception as exc:
        print(f"Portfolio project-count sync failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
