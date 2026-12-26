#!/usr/bin/env python3
"""Sanity check: every internal link and asset reference in the built site resolves."""
import os, re, sys
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "tools"}

pages, broken = [], []
for dp, dns, fns in os.walk(ROOT):
    dns[:] = [d for d in dns if d not in SKIP_DIRS]
    for fn in fns:
        if fn.endswith(".html"):
            pages.append(os.path.join(dp, fn))

ATTR = re.compile(r'(?:href|src)="([^"]+)"')
for page in sorted(pages):
    base = os.path.dirname(page)
    html = open(page, encoding="utf-8").read()
    for ref in ATTR.findall(html):
        if ref.startswith(("http://", "https://", "mailto:", "data:", "#")):
            continue
        target = unquote(ref.split("#")[0].split("?")[0])
        if not target:
            continue
        resolved = os.path.normpath(os.path.join(base, target))
        if not os.path.exists(resolved):
            broken.append((os.path.relpath(page, ROOT), ref))

print("pages checked:", len(pages))
if broken:
    print("BROKEN REFERENCES:", len(broken))
    for p, r in broken[:40]:
        print("  ", p, "->", r)
    sys.exit(1)
print("all internal links and assets resolve")

# duplicate-id check within each page
dupes = 0
for page in sorted(pages):
    html = open(page, encoding="utf-8").read()
    ids = re.findall(r'\sid="([^"]+)"', html)
    seen, d = set(), set()
    for i in ids:
        if i in seen:
            d.add(i)
        seen.add(i)
    if d:
        dupes += 1
        print("  duplicate ids in", os.path.relpath(page, ROOT), sorted(d))
print("pages with duplicate ids:", dupes)
