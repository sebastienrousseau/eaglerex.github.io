#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Finish the site that `ssg build` wrote, using the values in ssg.toml.

- Adds dateModified to each page's JSON-LD: the last commit to the
  page's Markdown source, next to the datePublished the layout prints.
- Writes one sitemap.xml of every indexable page (not the 404), each
  dated by the last commit to its source.
- Writes llms.txt, copies robots.txt and static/ (images, video, icons)
  into the output, and writes /404.html from the built 404 page, which
  the Worker serves for any missing path.
- Writes .assetsignore so Workers static assets do not upload ssg's
  build caches and metadata.
- Marks the 404 page noindex (ssg does not honour a `robots` key in
  front matter) and removes it from the feeds and news sitemap ssg
  lists it in.
- Fails the build on an SRI hash that does not match its file, or
  unless ssg's own 10-pillar quality gate passed 10/10.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

CONFIG = tomllib.loads(Path("ssg.toml").read_text(encoding="utf-8"))
OUT = Path(CONFIG["output_dir"])
CONTENT = Path(CONFIG["content_dir"])
SKIP_IN_SITEMAP = {"404", "404.html"}
CANONICAL = re.compile(r'<link rel="canonical" href="([^"]+)"\s*/?>')


def git_date(*paths: str) -> str:
    out = subprocess.run(
        ["git", "log", "-1", "--format=%cs", "--", *paths],
        capture_output=True,
        text=True,
        check=False,
    )
    return out.stdout.strip()


def source_date(page: Path) -> str:
    """Last commit date of the Markdown file a built page comes from."""
    rel = page.parent.relative_to(OUT)
    src = CONTENT / (f"{rel}.md" if str(rel) != "." else "index.md")
    return git_date(str(src)) or git_date() or "1970-01-01"


def fix_page(page: Path) -> tuple[str | None, str]:
    text = page.read_text(encoding="utf-8")
    date = source_date(page)
    if '"dateModified"' not in text:
        text = re.sub(
            r'("datePublished": "[^"]*")',
            rf'\1,\n            "dateModified": "{date}"',
            text,
        )
    page.write_text(text, encoding="utf-8")
    m = CANONICAL.search(text)
    return (m.group(1) if m else None), date


def title_of(page: Path) -> str:
    m = re.search(
        r"<title>(.*?)</title>", page.read_text(encoding="utf-8"), flags=re.DOTALL
    )
    return m.group(1).strip() if m else page.parent.name


def check_sri() -> list[str]:
    """Each local <script>/<link> with integrity= must match its file."""
    bad = []
    tag = re.compile(r'<(?:script|link)\b[^>]*\bintegrity="([^"]+)"[^>]*>')
    for page in sorted(OUT.rglob("*.html")):
        for m in tag.finditer(page.read_text(encoding="utf-8")):
            ref = re.search(r'\b(?:src|href)="(/[^"]+)"', m.group(0))
            if not ref:
                continue
            algo, _, want = m.group(1).partition("-")
            asset = OUT / ref.group(1).lstrip("/")
            got = (
                base64.b64encode(
                    hashlib.new(algo, asset.read_bytes()).digest()
                ).decode()
                if asset.is_file()
                else "missing"
            )
            if got != want:
                bad.append(
                    f"{page.relative_to(OUT)}: {ref.group(1)} "
                    f"({got if got == 'missing' else 'hash differs'})"
                )
    return bad


def publish_404() -> None:
    """Mark the not-found page noindex and keep it out of every feed."""
    source = OUT / "404" / "index.html"
    if not source.is_file():
        return
    page, n = re.subn(
        r'<meta name="robots" content="[^"]*"',
        '<meta name="robots" content="noindex, follow"',
        source.read_text(encoding="utf-8"),
        count=1,
    )
    if n == 0:
        page = page.replace(
            "</head>", '<meta name="robots" content="noindex, follow"></head>', 1
        )
    source.write_text(page, encoding="utf-8")
    (OUT / "404.html").write_text(page, encoding="utf-8")
    for name, wrapper in (
        ("news-sitemap.xml", "url"),
        ("rss.xml", "item"),
        ("atom.xml", "entry"),
    ):
        path = OUT / name
        if path.is_file():
            block = re.compile(
                rf"\s*<{wrapper}>(?:(?!</{wrapper}>).)*?/404/?<.*?</{wrapper}>",
                re.DOTALL,
            )
            path.write_text(
                block.sub("", path.read_text(encoding="utf-8")), encoding="utf-8"
            )
    feed = OUT / "feed.json"
    if feed.is_file():
        data = json.loads(feed.read_text(encoding="utf-8"))
        data["items"] = [
            i
            for i in data.get("items", [])
            if not str(i.get("url", "")).rstrip("/").endswith("/404")
        ]
        feed.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main() -> None:
    entries = []
    for page in sorted(OUT.rglob("index.html")):
        url, date = fix_page(page)
        top = page.relative_to(OUT).parts[0]
        if url and top not in SKIP_IN_SITEMAP:
            entries.append((url, title_of(page), date))
    urls = "".join(
        f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n  </url>\n"
        for u, _, d in entries
    )
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n',
        encoding="utf-8",
    )
    shutil.copy2("robots.txt", OUT / "robots.txt")
    shutil.copytree("static", OUT, dirs_exist_ok=True)
    publish_404()
    (OUT / ".assetsignore").write_text(
        "".join(
            f"{n}\n"
            for n in (
                ".assetsignore",
                ".meta",
                ".ssg",
                ".ssg-cache",
                ".ssg-plugin-cache.json",
                "CNAME",
            )
        ),
        encoding="utf-8",
    )
    pages = "".join(f"- [{t}]({u})\n" for u, t, _ in entries)
    (OUT / "llms.txt").write_text(
        f"# {CONFIG['site_name']}\n\n> {CONFIG['site_description']}\n\n## Pages\n\n{pages}",
        encoding="utf-8",
    )
    print(f"post-build: {len(entries)} pages in sitemap.xml")
    sri = check_sri()
    if sri:
        print("SRI check failed:\n  " + "\n  ".join(sri), file=sys.stderr)
        sys.exit(1)
    report = json.loads((OUT / "quality-gate-report.json").read_text(encoding="utf-8"))
    issues = [
        f"{name}: {issue}"
        for name, p in report["pillars"].items()
        for issue in p["issues"]
    ]
    if issues or report["passed_pillars"] != report["total_pillars"]:
        print("quality gate failed:\n  " + "\n  ".join(issues), file=sys.stderr)
        sys.exit(1)
    print(
        f"quality gate: {report['passed_pillars']}/{report['total_pillars']} pillars, 0 issues"
    )


if __name__ == "__main__":
    main()
