#!/usr/bin/env python3
"""
Interaction test. The audit proves every page renders; this proves the
things you actually do on it work: open a card, search, tick ingredients,
print, and swipe the category rail on a phone.

    python3 tools/test_interactions.py [base_url]
"""
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
fails, notes = [], []


def ok(cond, msg):
    (notes if cond else fails).append(("PASS " if cond else "FAIL ") + msg)


with sync_playwright() as pw:
    browser = pw.chromium.launch()

    # ------------------------------------------------------------------
    # Phone: the way the family will actually use it
    # ------------------------------------------------------------------
    ctx = browser.new_context(viewport={"width": 390, "height": 844},
                              is_mobile=True, has_touch=True,
                              device_scale_factor=2)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    page.goto(BASE + "/recipes/index.html", wait_until="load")
    page.wait_for_timeout(300)

    # The category rail must be swipeable and must actually scroll.
    rail = page.query_selector(".tabs")
    ok(rail is not None, "category rail present on the recipe box")
    if rail:
        scrollable = page.evaluate("""() => {
            const r = document.querySelector('.tabs');
            return { sw: r.scrollWidth, cw: r.clientWidth,
                     ox: getComputedStyle(r).overflowX };
        }""")
        ok(scrollable["sw"] > scrollable["cw"],
           f"rail overflows and can be swiped ({scrollable['sw']} > {scrollable['cw']})")
        ok(scrollable["ox"] in ("auto", "scroll"),
           f"rail has overflow-x: {scrollable['ox']}")
        # and the page itself must not scroll sideways because of it
        vw = page.evaluate("document.documentElement.clientWidth")
        pw_ = page.evaluate("document.documentElement.scrollWidth")
        ok(pw_ <= vw + 1, f"page does not scroll sideways ({pw_} <= {vw})")

    # Search must actually hide the cards that do not match, not just
    # update the counter. This is the one that regressed before.
    search = page.query_selector("#search")
    if search:
        visible = lambda: page.eval_on_selector_all(
            ".card", "els => els.filter(e => e.offsetParent !== null).length")
        total = visible()
        search.fill("cake")
        page.wait_for_timeout(600)
        narrowed = visible()
        ok(0 < narrowed < total,
           f"search 'cake' narrows {total} cards to {narrowed}")
        counter = page.text_content("#result-count")
        ok(str(narrowed) in counter,
           f"counter agrees with what is shown ({counter!r})")

        search.fill("zzzznotathing")
        page.wait_for_timeout(600)
        ok(visible() == 0, "a search with no matches hides every card")
        ok(not page.eval_on_selector("#empty-state", "e => e.hidden"),
           "the 'nothing matches' message appears")

        search.fill("")
        page.wait_for_timeout(600)
        ok(visible() == total, f"clearing the search restores all {total} cards")
    else:
        fails.append("FAIL no search box found")

    # A card is a link to its recipe page, not a lightbox trigger.
    card = page.query_selector(".card")
    if card:
        href = card.get_attribute("href")
        card.tap()
        page.wait_for_timeout(700)
        landed = page.url
        ok(href.split("/")[-1] in landed,
           f"tapping a card opens the recipe ({landed.split('/')[-1]})")
        ok(page.eval_on_selector_all(".recipe-title", "e => e.length") > 0,
           "the recipe page shows a title")
    else:
        fails.append("FAIL no card to tap on the recipe box")

    # The lightbox belongs to the original card photo on a recipe page.
    page.goto(BASE + "/recipes/texas-sheet-cake.html", wait_until="load")
    page.wait_for_timeout(300)
    shot = page.query_selector(".original-card img")
    if shot:
        shot.tap()
        page.wait_for_timeout(700)
        lb = page.evaluate("""() => {
            const l = document.querySelector('.lightbox');
            const img = document.getElementById('lightbox-img');
            return { shown: l ? getComputedStyle(l).display !== 'none' : false,
                     loaded: img ? img.naturalWidth > 0 : false };
        }""")
        ok(lb["shown"], "tapping the original card opens the lightbox")
        ok(lb["loaded"], "the lightbox photo loads")
        page.keyboard.press("Escape")
        page.wait_for_timeout(400)
        ok(page.evaluate("""() => {
            const l = document.querySelector('.lightbox');
            return l ? getComputedStyle(l).display === 'none' : true;
        }"""), "Escape closes the lightbox")
    else:
        fails.append("FAIL no original card photo to tap")

    # Ingredient checklist on a phone.
    page.goto(BASE + "/recipes/texas-sheet-cake.html", wait_until="load")
    page.wait_for_timeout(300)
    row = page.query_selector("#ingredient-list label")
    if row:
        row.tap()
        page.wait_for_timeout(200)
        checked = page.eval_on_selector("#ing0", "e => e.checked")
        ok(checked, "tapping an ingredient row ticks the box")
        page.click("#reset-checks")
        page.wait_for_timeout(200)
        ok(not page.eval_on_selector("#ing0", "e => e.checked"),
           "reset clears the ticks")

    # The three cards that came out of the transcription as ingredients only
    # must not show an empty Method box.
    for slug in ("carrot-pineapple-cake", "cheese-ball", "lasagna-american-beauty"):
        page.goto(BASE + f"/recipes/{slug}.html", wait_until="load")
        page.wait_for_timeout(200)
        has_steps = page.eval_on_selector_all(".steps li", "e => e.length")
        method_text = page.evaluate("""() => {
            const p = Array.from(document.querySelectorAll('.panel p.muted'));
            return p.map(x => x.textContent.trim()).join(' ');
        }""")
        ok(has_steps == 0 and len(method_text) > 20,
           f"{slug}: explains the missing method instead of an empty list")

    ok(not errors, f"no JS errors on phone ({len(errors)} seen)")
    for e in errors[:3]:
        fails.append(f"     JS error: {e}")
    ctx.close()

    # ------------------------------------------------------------------
    # Tablet: the two-column layout must not crowd
    # ------------------------------------------------------------------
    ctx = browser.new_context(viewport={"width": 820, "height": 1180},
                              has_touch=True)
    page = ctx.new_page()
    page.goto(BASE + "/recipes/texas-sheet-cake.html", wait_until="load")
    page.wait_for_timeout(300)
    cols = page.evaluate("""() => {
        const l = document.querySelector('.recipe-layout');
        if (!l) return null;
        const cs = getComputedStyle(l);
        return { cols: cs.gridTemplateColumns.split(' ').filter(Boolean).length };
    }""")
    if cols:
        ok(cols["cols"] >= 1, f"recipe layout renders ({cols['cols']} column track(s))")
    vw = page.evaluate("document.documentElement.clientWidth")
    sw = page.evaluate("document.documentElement.scrollWidth")
    ok(sw <= vw + 1, f"tablet: no sideways scroll ({sw} <= {vw})")
    ctx.close()

    # ------------------------------------------------------------------
    # Desktop: search, print, lightbox with a mouse
    # ------------------------------------------------------------------
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    page.goto(BASE + "/recipes/texas-sheet-cake.html", wait_until="load")
    page.wait_for_timeout(300)
    ok(page.query_selector("[data-print]") is not None, "print button present")

    # Clicking the original card should open it full size.
    shot = page.query_selector(".original-card img")
    if shot:
        shot.click()
        page.wait_for_timeout(700)
        loaded = page.evaluate("""() => {
            const img = document.getElementById('lightbox-img');
            return img ? img.naturalWidth > 0 : false;
        }""")
        ok(loaded, "clicking the original card opens it full size")
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)

    ok(not errors, f"no JS errors on desktop ({len(errors)} seen)")
    ctx.close()

    browser.close()

for n in notes:
    print(" ", n)
if fails:
    print()
    for f in fails:
        print(" ", f)
print("\n" + "=" * 62)
print(f"{len(notes)} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
