#!/usr/bin/env python3
"""
End-to-end check that the site is genuinely installable and works offline.

Verifies the manifest meets the installability criteria, that the service
worker registers and activates, and — the part that matters — that the
cookbook still opens with the network switched off.

    python3 tools/test_pwa.py [base_url]
"""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"

fails, notes = [], []


def ok(cond, msg):
    (notes if cond else fails).append(("PASS " if cond else "FAIL ") + msg)


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 390, "height": 844},
                              is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    # --- manifest -------------------------------------------------------
    page.goto(BASE + "/", wait_until="load")
    href = page.get_attribute('link[rel="manifest"]', "href")
    ok(bool(href), f"manifest linked ({href})")

    manifest = page.evaluate("""async (url) => {
        const r = await fetch(url);
        if (!r.ok) return { error: 'HTTP ' + r.status };
        return await r.json();
    }""", href)

    for field in ("name", "short_name", "start_url", "display", "icons"):
        ok(field in manifest, f"manifest has '{field}'")
    ok(manifest.get("display") in ("standalone", "fullscreen", "minimal-ui"),
       f"display is '{manifest.get('display')}' (opens without browser chrome)")

    icons = manifest.get("icons", [])
    sizes = sorted(i.get("sizes", "") for i in icons)
    ok(any("192" in s for s in sizes), f"192px icon present ({sizes})")
    ok(any("512" in s for s in sizes), f"512px icon present ({sizes})")
    ok(any(i.get("purpose") == "maskable" for i in icons),
       "maskable icon present (Android will not crop the artwork)")

    # every icon the manifest points at must really exist
    for icon in icons:
        status = page.evaluate("""async (src) => {
            const r = await fetch(src, { method: 'HEAD' });
            return r.status;
        }""", icon["src"])
        ok(status == 200, f"icon {icon['src']} returns {status}")

    ok(page.get_attribute('link[rel="apple-touch-icon"]', "href") is not None,
       "apple-touch-icon linked (iOS home screen)")

    # --- service worker -------------------------------------------------
    page.wait_for_timeout(1200)
    state = page.evaluate("""async () => {
        if (!('serviceWorker' in navigator)) return 'unsupported';
        const reg = await navigator.serviceWorker.getRegistration();
        if (!reg) return 'not registered';
        const w = reg.installing || reg.waiting || reg.active;
        return w ? w.state : 'registered, no worker';
    }""")
    ok(state in ("activated", "activating"),
       f"service worker state: {state}")

    cache = page.evaluate("""async () => {
        const keys = await caches.keys();
        if (!keys.length) return { keys: [], entries: 0 };
        const c = await caches.open(keys[0]);
        const m = await c.keys();
        return { keys, entries: m.length };
    }""")
    ok(cache["entries"] > 5,
       f"cache '{cache['keys'][0] if cache['keys'] else '?'}' holds "
       f"{cache['entries']} responses")

    # --- offline --------------------------------------------------------
    ctx.set_offline(True)
    try:
        page.goto(BASE + "/", wait_until="load", timeout=15000)
        title = page.title()
        h1 = page.text_content("h1")
        cards = page.eval_on_selector_all(".card", "els => els.length")
        ok("Betty" in title, f"home page opens offline (title: {title!r})")
        ok(bool(h1 and h1.strip()), f"heading renders offline ({h1.strip()!r})")
        ok(cards > 0, f"{cards} recipe cards render offline")

        # a recipe page that was never visited must still work
        page.goto(BASE + "/recipes/texas-sheet-cake.html",
                  wait_until="load", timeout=15000)
        ing = page.eval_on_selector_all("#ingredient-list li", "e => e.length")
        steps = page.eval_on_selector_all(".steps li", "e => e.length")
        ok(steps > 0, f"recipe page opens offline ({steps} method steps)")
        ok(ing > 0, f"ingredient checklist renders offline ({ing} items)")
    except Exception as e:
        fails.append(f"FAIL offline navigation: {type(e).__name__}: {e}")
    finally:
        ctx.set_offline(False)

    ok(not errors, f"no JavaScript errors ({len(errors)} seen)")
    for e in errors[:3]:
        fails.append(f"     JS error: {e}")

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
