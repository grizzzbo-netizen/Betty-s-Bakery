#!/usr/bin/env python3
"""
Real-browser layout check at phone, tablet and desktop sizes.

Loads the site in headless Chromium and asserts the things that actually go
wrong on small screens: sideways overflow, non-square cards, images that fail
to load, and touch targets too small for a thumb.

Thresholds
  * horizontal overflow  - any amount is a bug
  * touch target         - under 24px fails (WCAG 2.5.8 AA),
                           under 44px is reported as a warning (Apple HIG)
  * body copy            - under 15px fails, since iOS zooms inputs below 16px

    python3 tools/test_responsive.py [base_url]

Requires the site to be served (python3 -m http.server 8000) and
`playwright install chromium`.
"""
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"

VIEWPORTS = [
    ("phone",     390, 844),
    ("phone-sm",  360, 740),
    ("tablet",    820, 1180),
    ("desktop",  1440, 900),
]

PAGES = [
    ("/", "Home"),
    ("/recipes/index.html", "Recipe box"),
    ("/recipes/cakes.html", "Category"),
    ("/recipes/texas-sheet-cake.html", "Recipe"),
    ("/about.html", "About"),
    ("/transcribe.html", "Transcribe"),
]

TAP_FAIL = 24      # WCAG 2.5.8 AA minimum target size
TAP_WARN = 44      # comfortable thumb target
OVERFLOW_TOL = 1


def check(page, label, vw, vh):
    fails, warns = [], []

    # 1. Nothing may scroll sideways.
    sw = page.evaluate("document.documentElement.scrollWidth")
    if sw > vw + OVERFLOW_TOL:
        fails.append(f"horizontal overflow: page is {sw}px wide in a {vw}px viewport")

    # 2. No single element may stick out past the right edge. Elements inside a
    #    deliberately scrollable strip (the tab bar) are exempt: they are meant
    #    to be swiped, and check 1 already proves the page itself does not scroll.
    wide = page.evaluate("""() => {
        const vw = document.documentElement.clientWidth;
        const out = [];
        const inScroller = (el) => {
            let n = el.parentElement;
            while (n && n !== document.body) {
                const cs = getComputedStyle(n);
                if (cs.overflowX === 'auto' || cs.overflowX === 'scroll') return true;
                n = n.parentElement;
            }
            return false;
        };
        document.querySelectorAll('body *').forEach(el => {
            const r = el.getBoundingClientRect();
            if (r.width === 0 || r.height === 0) return;
            const cs = getComputedStyle(el);
            if (cs.position === 'fixed' || cs.position === 'absolute') return;
            if (inScroller(el)) return;
            if (r.right > vw + 1.5) {
                const cls = (typeof el.className === 'string' && el.className)
                    ? '.' + el.className.split(' ').slice(0, 2).join('.') : '';
                out.push(el.tagName.toLowerCase() + cls + ' right=' + Math.round(r.right));
            }
        });
        return out.slice(0, 6);
    }""")
    for w in wide:
        fails.append(f"element past the right edge: {w}")

    # 3. Every image must actually have loaded.
    broken = page.evaluate("""() => Array.from(document.images)
        .filter(i => i.getAttribute('src') && i.complete && i.naturalWidth === 0)
        .map(i => (i.currentSrc || i.getAttribute('src')).split('/').pop())""")
    for b in broken:
        fails.append(f"image failed to load: {b}")

    # 4. Recipe cards must be square.
    ratio = page.evaluate("""() => {
        const el = document.querySelector('.card-photo');
        if (!el) return null;
        const r = el.getBoundingClientRect();
        return r.height ? r.width / r.height : 0;
    }""")
    if ratio is not None and abs(ratio - 1.0) > 0.03:
        fails.append(f"card photo is not square (ratio {ratio:.3f})")

    # 5. Touch targets.
    targets = page.evaluate("""(args) => {
        const [failAt, warnAt] = args;
        const out = [];
        document.querySelectorAll('a, button, input[type=checkbox]').forEach(el => {
            let r = el.getBoundingClientRect();
            if (r.width === 0 || r.height === 0) return;
            if (getComputedStyle(el).display === 'inline') return;  // prose links

            // A checkbox inside a <label> is tapped via the label, so the
            // label's box is the real target (WCAG 2.5.8 measures the area
            // that actually activates the control, not just the 22px box).
            const label = el.closest('label') ||
                (el.id && document.querySelector(`label[for="${el.id}"]`));
            if (label) {
                const lr = label.getBoundingClientRect();
                if (lr.width >= r.width && lr.height >= r.height) r = lr;
            }

            const m = Math.min(r.width, r.height);
            if (m < warnAt) {
                out.push({
                    label: (el.textContent || el.tagName).trim().slice(0, 20),
                    cls: typeof el.className === 'string' ? el.className.split(' ')[0] : '',
                    w: Math.round(r.width), h: Math.round(r.height), fail: m < failAt
                });
            }
        });
        return out.slice(0, 10);
    }""", [TAP_FAIL, TAP_WARN])
    for t in targets:
        msg = f"tap target {t['w']}x{t['h']} \"{t['label']}\" .{t['cls'] or '-'}"
        (fails if t["fail"] else warns).append(msg)

    # 6. Body copy size.
    sizes = page.evaluate("""() => {
        const out = {};
        ['.lede', '.prose p', '.steps li', '.ingredients span',
         '.card-title', '.card-meta', '.hero-tagline'].forEach(sel => {
            const el = document.querySelector(sel);
            if (el) out[sel] = parseFloat(getComputedStyle(el).fontSize);
        });
        return out;
    }""")
    for sel, size in sizes.items():
        if size < 15:
            fails.append(f"{sel} is only {size}px")

    # 7. Hero artwork must resolve.
    if label == "Home":
        art = page.evaluate("""() => {
            const el = document.querySelector('.hero-art');
            if (!el) return 'element missing';
            const bg = getComputedStyle(el).backgroundImage;
            return bg === 'none' ? 'no background image' : 'ok';
        }""")
        if art != "ok":
            fails.append(f"hero artwork: {art}")

    return fails, warns


def main():
    total_fail = total_warn = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for name, vw, vh in VIEWPORTS:
            ctx = browser.new_context(
                viewport={"width": vw, "height": vh},
                device_scale_factor=2,
                is_mobile=name.startswith("phone"),
                has_touch=name.startswith("phone") or name == "tablet")
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            for path, label in PAGES:
                page.goto(BASE + path, wait_until="load")
                page.wait_for_timeout(250)
                fails, warns = check(page, label, vw, vh)
                total_fail += len(fails)
                total_warn += len(warns)
                if fails:
                    print(f"\nFAIL [{name} {vw}x{vh}] {label}")
                    for f in fails:
                        print("   -", f)
                if warns:
                    print(f"warn [{name} {vw}x{vh}] {label}")
                    for w in warns:
                        print("   -", w)
            if errors:
                print(f"\nJS ERRORS [{name}]")
                for e in errors[:5]:
                    print("   -", e)
                total_fail += len(errors)
            ctx.close()
        browser.close()

    print("\n" + "=" * 62)
    print(f"{len(PAGES)} pages x {len(VIEWPORTS)} viewports = "
          f"{len(PAGES) * len(VIEWPORTS)} checks")
    print(f"{total_fail} failure(s), {total_warn} warning(s)")
    return 1 if total_fail else 0


if __name__ == "__main__":
    sys.exit(main())
