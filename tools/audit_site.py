#!/usr/bin/env python3
"""
Whole-site audit. Walks every generated page at three real viewports and
reports anything a visitor would actually notice.

Checks, per page:
  * uncaught JavaScript errors and console errors
  * failed network requests (4xx/5xx) and broken images
  * horizontal overflow at phone, tablet and desktop widths
  * empty sections - a heading with nothing under it
  * the ingredient checklist actually has items
  * every image has alt text and a real intrinsic size

Then a tab pass: each category tab must link to a real page that shows cards.

    python3 tools/audit_site.py [base_url]
"""
import json
import os
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

VIEWPORTS = [
    ("phone",   390,  844),
    ("tablet",  820, 1180),
    ("desktop", 1440, 900),
]

problems = []   # (severity, page, viewport, message)
checked = 0


def add(sev, page, vp, msg):
    problems.append((sev, page, vp, msg))


def html_pages():
    """Every .html file the site publishes, relative to the root."""
    out = []
    for dirpath, _dirs, files in os.walk(ROOT):
        parts = dirpath.split(os.sep)
        if any(p in parts for p in ("tools", ".git", "node_modules")):
            continue
        for f in files:
            if f.endswith(".html"):
                rel = os.path.relpath(os.path.join(dirpath, f), ROOT)
                out.append("/" + rel.replace(os.sep, "/"))
    return sorted(out)


# --------------------------------------------------------------------------
# Page-level checks
# --------------------------------------------------------------------------
PAGE_PROBE = r"""() => {
    const out = { overflow: [], emptySections: [], brokenImgs: [], noAlt: [], zeroSize: [] };

    const vw = document.documentElement.clientWidth;

    // Horizontal overflow. Elements inside a deliberately scrollable rail
    // (the tab bar) are exempt: check 1 below proves the page itself is fine.
    const inScroller = (el) => {
        let n = el.parentElement;
        while (n && n !== document.body) {
            const cs = getComputedStyle(n);
            if (cs.overflowX === 'auto' || cs.overflowX === 'scroll') return true;
            n = n.parentElement;
        }
        return false;
    };
    if (document.documentElement.scrollWidth > vw + 1) {
        out.overflow.push('page scrolls sideways (' + document.documentElement.scrollWidth +
                          ' > ' + vw + ')');
    }
    document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return;
        const cs = getComputedStyle(el);
        if (cs.position === 'fixed' || cs.position === 'absolute') return;
        if (inScroller(el)) return;
        if (r.right > vw + 1.5) {
            const cls = (typeof el.className === 'string' && el.className)
                ? '.' + el.className.split(' ').slice(0, 2).join('.') : '';
            out.overflow.push(el.tagName.toLowerCase() + cls +
                              ' extends to ' + Math.round(r.right));
        }
    });

    // Headings with nothing meaningful under them.
    document.querySelectorAll('h2, h3, h4').forEach(h => {
        let node = h.nextElementSibling, text = '';
        while (node && !/^H[1-6]$/.test(node.tagName)) {
            text += node.textContent || '';
            node = node.nextElementSibling;
        }
        if (text.trim().length === 0) {
            out.emptySections.push((h.textContent || '').trim().slice(0, 40));
        }
    });

    // Images that failed to load, or have no alt text. The lightbox image is
    // deliberately empty until someone clicks a card, so it does not count.
    document.querySelectorAll('img').forEach(img => {
        const src = img.getAttribute('src');
        if (!src) {
            if (!img.classList.contains('lightbox-img') &&
                img.id !== 'lightbox-img') {
                out.noAlt.push('(image with no src)');
            }
            return;
        }
        if (img.complete && img.naturalWidth === 0) out.brokenImgs.push(src);
        if (!img.hasAttribute('alt')) out.noAlt.push(src);
    });

    // An ingredient checklist that rendered an empty box.
    const list = document.getElementById('ingredient-list');
    if (list && list.children.length === 0) out.emptySections.push('Ingredients (0 items)');

    return out;
}"""


def check_page(page, path, vpw, vph, vpname):
    errors, bad_responses = [], []

    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("response", lambda r: bad_responses.append(
        f"{r.status} {r.url.split('/')[-1][:60]}") if r.status >= 400 else None)

    try:
        page.goto(BASE + path, wait_until="load", timeout=30000)
    except Exception as e:
        add("FAIL", path, vpname, f"could not load ({type(e).__name__})")
        return
    page.wait_for_timeout(350)

    for e in errors:
        # Browser extensions and favicon quirks are not site bugs.
        if "favicon" in e.lower():
            continue
        add("FAIL", path, vpname, "JS error: " + e[:160])
    for b in bad_responses:
        add("FAIL", path, vpname, "HTTP " + b)

    res = page.evaluate(PAGE_PROBE)
    for msg in res["overflow"]:
        add("FAIL", path, vpname, "overflow: " + msg)
    for msg in res["emptySections"]:
        add("WARN", path, vpname, "empty section: " + msg)
    for msg in res["brokenImgs"]:
        add("FAIL", path, vpname, "broken image: " + msg)
    for msg in res["noAlt"]:
        add("WARN", path, vpname, "image without alt: " + msg)


# --------------------------------------------------------------------------
# Tab pass
# --------------------------------------------------------------------------
def check_tabs(page, path, required=True):
    """Every category tab must resolve and actually show recipes.

    The home page has its own category links instead of the tab rail, so it
    is checked the same way but is not required to carry the rail.
    """
    page.goto(BASE + path, wait_until="load")
    page.wait_for_timeout(250)
    tabs = page.evaluate("""() => {
        const rail = document.querySelector('.tabs');
        const links = rail
            ? Array.from(rail.querySelectorAll('a'))
            : Array.from(document.querySelectorAll('a[href*="recipes/"]'));
        return links.map(a => ({ href: a.getAttribute('href'),
                                 label: a.textContent.trim() }))
                    .filter(t => t.href && t.href.includes('.html'));
    }""")
    if not tabs:
        if required:
            add("FAIL", path, "-", "no category tabs found on the page")
        return
    seen = set()
    for t in tabs:
        if t["href"] in seen:
            continue
        seen.add(t["href"])
        check_one_tab(page, path, t)


def check_one_tab(page, path, t):
    """Follow one tab for real: it must load and show recipes."""
    from urllib.parse import urljoin

    href = t["href"]
    target = page.evaluate("""async (u) => {
        const r = await fetch(u);
        return { status: r.status };
    }""", urljoin(BASE + path, href))
    if target["status"] != 200:
        add("FAIL", path, "-", f"tab '{t['label']}' -> {href} returned {target['status']}")
        return

    page.goto(urljoin(BASE + path, href), wait_until="load")
    page.wait_for_timeout(200)
    # A category page is a grid of cards; a single recipe page has a title
    # instead. Either is a working destination.
    cards = page.eval_on_selector_all(".card", "e => e.length")
    title = page.eval_on_selector_all(".recipe-title", "e => e.length")
    h1 = (page.text_content("h1") or "").strip()
    label = " ".join(t["label"].split())[:30]
    if cards == 0 and title == 0:
        add("FAIL", path, "-", f"tab '{label}' shows no recipes")
    if not h1:
        add("WARN", path, "-", f"tab '{label}' page has no heading")


def check_tab_highlight(page, path):
    """The tab for the category you are on should look selected."""
    page.goto(BASE + path, wait_until="load")
    page.wait_for_timeout(200)
    active = page.evaluate("""() => {
        const a = document.querySelector(".tabs a[aria-current=\"page\"], .tabs a.tab-active");
        return a ? a.textContent.trim() : null;
    }""")
    if active is None:
        add("WARN", path, "-", "no tab is marked as current on this category page")
    return active


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    pages = html_pages()
    print(f"Auditing {len(pages)} pages x {len(VIEWPORTS)} viewports\n")

    for vpname, vpw, vph in VIEWPORTS:
        ctx = browser.new_context(viewport={"width": vpw, "height": vph},
                                  is_mobile=(vpname != "desktop"),
                                  has_touch=(vpname != "desktop"))
        page = ctx.new_page()
        for path in pages:
            check_page(page, path, vpw, vph, vpname)
            checked += 1
        ctx.close()

    # Tab pass at desktop width.
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    check_tabs(page, "/recipes/index.html")
    check_tabs(page, "/", required=False)

    # every category page should mark its own tab as current
    cat_pages = [p for p in pages if p.startswith("/recipes/")
                 and p.split("/")[-1] in
                 {"cakes", "cookies-and-bars", "candy-and-confections",
                  "desserts", "main-dishes", "soups", "salads-and-sides",
                  "snacks-and-dips", "breads-and-rolls", "unread-cards"}]
    for p in cat_pages:
        check_tab_highlight(page, p)
    ctx.close()

    browser.close()

# --------------------------------------------------------------------------
fails = [p for p in problems if p[0] == "FAIL"]
warns = [p for p in problems if p[0] == "WARN"]

if fails:
    print("FAILURES")
    for sev, path, vp, msg in fails:
        print(f"  [{vp}] {path}\n      {msg}")
    print()
if warns:
    print("WARNINGS")
    for sev, path, vp, msg in warns:
        print(f"  [{vp}] {path}\n      {msg}")
    print()

print("=" * 66)
print(f"{len(pages)} pages checked x {len(VIEWPORTS)} viewports = {checked} loads")
print(f"{len(fails)} failures, {len(warns)} warnings")
sys.exit(1 if fails else 0)
