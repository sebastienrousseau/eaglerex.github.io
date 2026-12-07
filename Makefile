# SPDX-License-Identifier: Apache-2.0 OR MIT
.PHONY: all build serve theme-sync clean help

all: build

help:
	@echo "make build  - build the site into site/ and run every check"
	@echo "make serve  - build, then serve site/ on http://127.0.0.1:8000"
	@echo "make theme-sync THEME_DIR=<ssg-themes>/themes/eaglerex - copy _layouts/ from the theme"
	@echo "make clean  - remove build output"

# ssg's own quality gate runs inside post-build.py; check-seo.py fails
# on the Ahrefs defects this site had; `ssg audit` then checks the
# final files (WCAG, JSON-LD, CSP/SRI, links, metadata).
build:
	rm -rf site
	ssg build -f ssg.toml -q
	python3 scripts/post-build.py
	python3 scripts/check-seo.py site https://eaglerex.com
	ssg audit -o site -f ssg.toml --skip-network

serve: build
	python3 -m http.server 8000 --bind 127.0.0.1 --directory site

# The layouts come from themes/eaglerex in ssg-themes.github.io.
# Copy them over _layouts/ and show what changed; CI runs the same
# target against the commit pinned in .github/workflows/pages.yml.
theme-sync:
	@test -d "$(THEME_DIR)/_layouts" || { echo "theme not found at $(THEME_DIR) (set THEME_DIR)"; exit 1; }
	rm -rf _layouts
	cp -R "$(THEME_DIR)/_layouts" _layouts
	@git --no-pager diff --stat -- _layouts

clean:
	rm -rf site public .cache
