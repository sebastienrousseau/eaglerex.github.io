#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 OR MIT
"""Check built HTML for the defects Ahrefs Site Audit reported on eaglerex.com.

Usage: python3 scripts/check-seo.py [site_dir] [base_url]

Reads every HTML page under site_dir (default: site) and its sitemap.xml,
then fails (exit 1) when:

- an internal link or asset does not resolve to a built file
  (Ahrefs: "404 page", "Broken image");
- an internal link points at /x/index.html or /x.html instead of /x/
  (Ahrefs: "Canonical URL has no incoming internal links");
- an image the pages use is over 100 KB (Ahrefs: "Image file size too
  large"); the background video is not an image and is counted by the
  theme's transfer budget instead;
- a title is over 60 characters, or a meta description is outside
  110-160 (Ahrefs: "Title too long", "Meta description too long/short");
- the hreflang alternates lack the page's own canonical or x-default,
  or point elsewhere (Ahrefs: "Self-reference hreflang annotation
  missing", "Missing x-default", "Hreflang to non-canonical");
- og:url differs from the canonical, or an Open Graph or X card tag is
  missing (Ahrefs: "Open Graph tags incomplete", "X (Twitter) card
  incomplete");
- an indexable page has no JSON-LD Organization, no dateModified, or
  (when it is an article) no Article (Ahrefs: "Structured data");
- an indexable page is missing from the sitemap, a sitemap <loc> is not
  the canonical URL of a built page, or the 404 page is not noindex;
- a URL points at a development host (127.0.0.1, localhost, 0.0.0.0).

Standard library only.
"""

import argparse
import json
import pathlib
import re
import sys
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

DEV_HOST_RE = re.compile(r"https?://(127\.0\.0\.1|localhost|0\.0\.0\.0)[:/]")
LOC_RE = re.compile(r"<loc>([^<]+)</loc>")
URL_ATTRS = {"href", "src", "srcset", "content", "action", "poster", "data", "data-src"}
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif", ".ico")
IMAGE_LIMIT = 100 * 1024
OG_TAGS = (
    "og:type",
    "og:title",
    "og:description",
    "og:url",
    "og:image",
    "og:site_name",
)
X_TAGS = ("twitter:card", "twitter:title", "twitter:description", "twitter:image")


class PageParser(HTMLParser):
    """Collect head metadata, links, asset references and JSON-LD."""

    def __init__(self):
        super().__init__()
        self.canonical = None
        self.meta = {}
        self.hreflangs = {}
        self.links = []
        self.assets = []
        self.urls = []
        self.jsonld = []
        self.title = ""
        self._tag = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self._tag = (
            tag
            if tag in ("title", "script")
            and (tag == "title" or a.get("type") == "application/ld+json")
            else None
        )
        self.urls.extend(v for k, v in attrs if k in URL_ATTRS and v)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        elif tag == "link" and "hreflang" in a:
            self.hreflangs[a["hreflang"]] = a.get("href") or ""
        elif tag == "link" and a.get("href"):
            self.assets.append(a["href"])
        if tag == "meta":
            key = a.get("property") or a.get("name")
            if key:
                self.meta[key] = a.get("content") or ""
        for k in ("src", "poster", "data-src"):
            if a.get(k):
                self.assets.append(a[k])
        if a.get("srcset"):
            self.assets.extend(
                p.split()[0] for p in a["srcset"].split(",") if p.strip()
            )

    def handle_endtag(self, tag):
        self._tag = None

    def handle_data(self, data):
        if self._tag == "title":
            self.title += data
        elif self._tag == "script":
            self.jsonld.append(data)
            self.urls.append(data)


def parse(path):
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def local_target(ref, page_rel, site_dir, host):
    """Map an internal URL to the built file it should resolve to, or None."""
    parts = urlsplit(ref)
    if parts.scheme not in ("", "http", "https") or parts.netloc not in ("", host):
        return None
    if not parts.path or ref.startswith("#"):
        return None
    path = unquote(parts.path)
    base = "/" + page_rel.rsplit("/", 1)[0] + "/" if "/" in page_rel else "/"
    full = path if path.startswith("/") else base + path
    target = site_dir / full.lstrip("/")
    return target / "index.html" if full.endswith("/") else target


def non_canonical_link(href, host):
    parts = urlsplit(href)
    if parts.scheme not in ("", "http", "https") or parts.netloc not in ("", host):
        return False
    return parts.path.endswith("/index.html") or (
        parts.path.endswith(".html") and parts.path != "/404.html"
    )


def graph_types(page):
    types = set()
    for block in page.jsonld:
        try:
            data = json.loads(block)
        except ValueError:
            return None
        for node in data.get("@graph", [data]):
            t = node.get("@type")
            types.update(t if isinstance(t, list) else [t])
            if "dateModified" in node:
                types.add("dateModified")
    return types


def link_errors(rel, page, site_dir, host):
    errors = []
    for ref in sorted(set(page.links) | set(page.assets)):
        target = local_target(ref, rel, site_dir, host)
        if target is None:
            continue
        if not target.is_file():
            errors.append(f"{rel}: {ref} does not resolve to a built file")
        elif target.suffix in IMAGE_EXT and target.stat().st_size > IMAGE_LIMIT:
            errors.append(
                f"{rel}: image {ref} is {target.stat().st_size // 1024} KB (limit 100)"
            )
    bad = sorted({h for h in page.links if non_canonical_link(h, host)})
    if bad:
        errors.append(f"{rel}: non-canonical internal links {bad}")
    return errors


def head_errors(rel, page):
    errors = []
    title = page.title.strip()
    desc = page.meta.get("description", "")
    if not title or len(title) > 60:
        errors.append(f"{rel}: title is {len(title)} characters (1-60)")
    if not 110 <= len(desc) <= 160:
        errors.append(f"{rel}: meta description is {len(desc)} characters (110-160)")
    if (
        page.canonical not in page.hreflangs.values()
        or "x-default" not in page.hreflangs
    ):
        errors.append(f"{rel}: hreflang lacks a self-reference or x-default")
    for lang, href in page.hreflangs.items():
        if href != page.canonical:
            errors.append(
                f"{rel}: hreflang {lang} {href!r} is not canonical {page.canonical!r}"
            )
    if page.meta.get("og:url") != page.canonical:
        errors.append(f"{rel}: og:url {page.meta.get('og:url')!r} is not canonical")
    missing = [t for t in OG_TAGS + X_TAGS if not page.meta.get(t)]
    if missing:
        errors.append(f"{rel}: missing social tags {missing}")
    return errors


def data_errors(rel, page):
    types = graph_types(page)
    if types is None:
        return [f"{rel}: JSON-LD does not parse"]
    errors = []
    if not types & {"Organization", "SportsOrganization"}:
        errors.append(f"{rel}: JSON-LD has no Organization")
    if "dateModified" not in types:
        errors.append(f"{rel}: JSON-LD has no dateModified")
    if page.meta.get("og:type") == "article" and "Article" not in types:
        errors.append(f"{rel}: article page has no Article JSON-LD")
    return errors


def check(site_dir, base_url):
    host = urlsplit(base_url).netloc
    errors, canonicals, indexable = [], set(), set()
    for path in sorted(site_dir.rglob("*.html")):
        rel = path.relative_to(site_dir).as_posix()
        page = parse(path)
        if any(DEV_HOST_RE.search(u) for u in page.urls):
            errors.append(f"{rel}: development host URL in output")
        errors.extend(link_errors(rel, page, site_dir, host))
        noindex = "noindex" in page.meta.get("robots", "")
        if rel.split("/")[0] in ("404", "404.html"):
            if not noindex:
                errors.append(f"{rel}: the 404 page is not noindex")
            continue
        if page.canonical:
            canonicals.add(page.canonical)
            if not noindex:
                indexable.add(page.canonical)
        errors.extend(head_errors(rel, page))
        errors.extend(data_errors(rel, page))
    locs = set(LOC_RE.findall((site_dir / "sitemap.xml").read_text(encoding="utf-8")))
    errors.extend(
        f"sitemap.xml: {loc} is not the canonical URL of any page"
        for loc in sorted(locs - canonicals)
    )
    errors.extend(
        f"sitemap.xml: indexable page {u} is missing" for u in sorted(indexable - locs)
    )
    return errors


def main(argv):
    cli = argparse.ArgumentParser(description="Check built HTML for Ahrefs defects.")
    cli.add_argument("site_dir", nargs="?", default="site", type=pathlib.Path)
    cli.add_argument("base_url", nargs="?", default="https://eaglerex.com")
    args = cli.parse_args(argv[1:])
    errors = check(args.site_dir, args.base_url)
    for e in errors:
        print(e)
    print(f"check-seo: {len(errors)} problem(s) in {args.site_dir}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
