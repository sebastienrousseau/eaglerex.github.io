<!-- SPDX-License-Identifier: Apache-2.0 OR MIT -->

# Changelog

All notable changes to eaglerex.com are recorded here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and
versions step by 0.0.1 per release.

## [0.0.4] - Unreleased

### Changed

- The site is built with ssg 0.0.77 from the layouts of
  `themes/eaglerex` in ssg-themes.github.io, in place of Jekyll, and
  CI deploys what it builds rather than the committed gh-pages output.
  A CI job fails when `_layouts/` differs from the theme at the pinned
  commit.
- Pages move to directory URLs (`/about/`). The old `/about.html` and
  the other five page URLs answer with one 301 to the new address.
- The background video is one 960x540 file of 604 KiB in place of
  8.5 MB in three formats. It starts after the page loads, never for
  reduced motion or Save-Data, and has a pause button.
- The three banner photographs are 800 and 1600 pixel WebP (7 to
  50 KB) in place of 2.4 to 3.5 MB PNG.
- Light, dark and system colour modes, with a mode control.

### Fixed

- The broken links from the home page to `free-zwift-resources.html`
  and from the privacy page to `/website`.
- Titles of at most 60 characters and descriptions of 110 to 160.
- Self-referencing and x-default hreflang, complete Open Graph and X
  card tags, Organization and Article JSON-LD with `dateModified` from
  git, every indexable page in the sitemap, and a noindex 404 page.
  `scripts/check-seo.py` fails the build on each of these.

### Removed

- The Jekyll sources, Gemfile, RuboCop configuration and workflow, and
  the gh-pages deploy script.
