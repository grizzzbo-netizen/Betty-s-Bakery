#!/usr/bin/env python3
"""
Betty's Bakery - A Family Cookbook
Static site generator.

Reads tools/recipes_raw.json (extracted from the Google Doc) and writes a
complete static site into the repository root, ready for GitHub Pages.

Usage:
    python3 tools/build.py

No third-party dependencies beyond Pillow (for photo optimisation).
"""

import json
import hashlib
import os
import re
import shutil
from datetime import date

try:
    from PIL import Image
except ImportError:
    Image = None

# --------------------------------------------------------------------------
# Configuration - edit these to personalise the site
# --------------------------------------------------------------------------
SITE = {
    "title":       "Betty's Bakery",
    "subtitle":    "A Family Cookbook",
    "grandma":     "Grandma Betty",
    "tagline":     "Preserving our family heritage, one recipe at a time.",
    "description": ("The treasured recipes of Betty Workman, collected from her "
                    "handwritten cards and typed recipe sheets, kept alive for "
                    "every generation that comes after."),
    "family":      "The Workman Family",
    "year":        str(date.today().year),
    "source_doc":  "Betty's Bakery \u2013 Family Cookbook",
    "url":         "https://grizzzbo-netizen.github.io/Betty-s-Bakery",
}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "tools", "recipes_raw.json")
OUT_JSON = os.path.join(ROOT, "data", "recipes.json")

PHOTO_SRC = os.path.join(ROOT, "tools", "photos")
PHOTO_FULL = os.path.join(ROOT, "assets", "photos")
PHOTO_THUMB = os.path.join(ROOT, "assets", "photos", "thumbs")

MAX_FULL = 1400      # px on the long edge for the detail view
MAX_THUMB = 520      # px on the long edge for the index grid
JPEG_QUALITY = 80

# --------------------------------------------------------------------------
# Categories
# --------------------------------------------------------------------------
CAT_RULES = [
    ("candy",    "Candy & Confections", ["caramel", "fudge", "toffee", "pinoche",
                                         "popcorn ball", "puppy chow", "peanut butter cup",
                                         "divinity", "brittle"]),
    ("cookies",  "Cookies & Bars",      ["cookie", "bar", "hello dolly", "almond treat"]),
    ("desserts", "Desserts",            ["dessert", "pudding", "cheesecake", "bavarian",
                                         "aloha", "torte", "cobbler"]),
    ("cakes",    "Cakes",               ["cake", "cupcake", "cup cake"]),
    ("mains",    "Main Dishes",         ["lasagna", "tuna", "casserole", "hamburger",
                                         "pork chop", "corn dog", "stuffed", "meatloaf",
                                         "meat loaf"]),
    ("soups",    "Soups",               ["soup", "chowder", "stew"]),
    ("salads",   "Salads & Sides",      ["salad", "bean", "coleslaw", "slaw", "rice bake"]),
    ("snacks",   "Snacks & Dips",       ["dip", "cheese ball", "cheeseball", "pinecone",
                                         "pop corn", "popcorn", "sauce", "chow"]),
    ("breads",   "Breads & Rolls",      ["bread", "roll", "biscuit", "muffin"]),
]
CAT_LABEL = {k: label for k, label, _ in CAT_RULES}
CAT_LABEL["other"] = "Unread Cards"

# One real page per category, so every tab is a shareable link that works
# with JavaScript switched off.
CAT_SLUGS = {
    "candy":    "candy-and-confections",
    "cookies":  "cookies-and-bars",
    "desserts": "desserts",
    "cakes":    "cakes",
    "mains":    "main-dishes",
    "soups":    "soups",
    "salads":   "salads-and-sides",
    "snacks":   "snacks-and-dips",
    "breads":   "breads-and-rolls",
    "other":    "unread-cards",
}

CAT_BLURB = {
    "cakes":    "Layer cakes, sheet cakes, and the ones that turned up at every birthday.",
    "cookies":  "Drop cookies and bars — the tins that never quite made it home from a party.",
    "candy":    "Caramels, fudge and toffee. The sweets that took all afternoon and a cold-water test.",
    "desserts": "Puddings, cheesecakes and layered things that needed room in the fridge.",
    "mains":    "Dinners that fed a house full of people, and usually the neighbours too.",
    "soups":    "Big pots, made on purpose to last the week.",
    "salads":   "The sides that went with everything else on the table.",
    "snacks":   "Dips, cheese balls and things to put out the moment company arrived.",
    "breads":   "Loaves, rolls and bread that rose twice before anybody ate it.",
    "other":    "Cards whose handwriting has faded past reading. These need a person, not a scanner.",
}


def categorise(title):
    t = title.lower()
    for key, _label, words in CAT_RULES:
        for w in words:
            if w in t:
                return key
    return "other"


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def esc(s):
    if s is None:
        return ""
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def slugify(s):
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-") or "recipe"


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)


# --------------------------------------------------------------------------
# Photo optimisation
# --------------------------------------------------------------------------
def optimise_photos(recipes):
    if Image is None:
        print("  ! Pillow not available - copying photos at full size")
        for r in recipes:
            if r["image"]:
                copy(os.path.join(PHOTO_SRC, r["image"]),
                     os.path.join(PHOTO_FULL, r["image"]))
        return

    os.makedirs(PHOTO_FULL, exist_ok=True)
    os.makedirs(PHOTO_THUMB, exist_ok=True)
    saved = 0
    for r in recipes:
        name = r["image"]
        if not name:
            continue
        src = os.path.join(PHOTO_SRC, name)
        if not os.path.exists(src):
            continue
        before = os.path.getsize(src)

        im = Image.open(src)
        im = im.convert("RGB")

        full = im.copy()
        full.thumbnail((MAX_FULL, MAX_FULL), Image.LANCZOS)
        full.save(os.path.join(PHOTO_FULL, name), "JPEG",
                  quality=JPEG_QUALITY, optimize=True, progressive=True)

        thumb = im.copy()
        thumb.thumbnail((MAX_THUMB, MAX_THUMB), Image.LANCZOS)
        thumb.save(os.path.join(PHOTO_THUMB, name), "JPEG",
                   quality=76, optimize=True, progressive=True)

        saved += before - os.path.getsize(os.path.join(PHOTO_FULL, name))

    print("  photos optimised: saved %.1f MB" % (saved / 1e6))


def clean():
    """Remove previously generated output so stale pages cannot linger.

    Only paths this script owns are touched - the hand-written CSS, JS and
    README are never deleted.
    """
    targets = [
        os.path.join(ROOT, "recipes"),
        os.path.join(ROOT, "data"),
        os.path.join(ROOT, "assets", "photos"),
    ]
    for t in targets:
        if os.path.isdir(t):
            shutil.rmtree(t)
    for name in ["index.html", "about.html", "transcribe.html", "404.html",
                 "sitemap.xml", os.path.join("assets", "img", "favicon.svg")]:
        p = os.path.join(ROOT, name)
        if os.path.exists(p):
            os.remove(p)
    # assets/img/grandma-cartoon.png is a commissioned illustration, not
    # generated output, so it is deliberately left alone.


# --------------------------------------------------------------------------
# Shared chrome
# --------------------------------------------------------------------------
NAV = [("index.html", "Home"),
       ("recipes/index.html", "Recipes"),
       ("about.html", "The Story"),
       ("transcribe.html", "Help Us Read")]


def head(title, depth, description=None, extra_css=""):
    p = "../" * depth
    desc = description or SITE["description"]
    # Only the home page gets a canonical URL; a wrong one is worse than none.
    canon = (SITE["url"].rstrip("/") + "/") if (SITE["url"] and depth == 0) else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{f'<link rel="canonical" href="{esc(canon)}">' if canon else ''}

<!-- Installable app: iOS -->
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="apple-mobile-web-app-title" content="{esc(SITE["title"])}">
<meta name="format-detection" content="telephone=no">
<!-- Installable app: Android / Chrome -->
<meta name="theme-color" content="#f7f0e1" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#2f2620" media="(prefers-color-scheme: dark)">
<link rel="manifest" href="{p}manifest.webmanifest">
<link rel="apple-touch-icon" sizes="180x180" href="{p}assets/img/apple-touch-icon.png">
<link rel="icon" href="{p}assets/img/favicon.svg" type="image/svg+xml">
<link rel="icon" type="image/png" sizes="32x32" href="{p}assets/img/favicon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="{p}assets/img/icon-192.png">
<link rel="mask-icon" href="{p}assets/img/favicon.svg" color="#a8542f">

<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(SITE["title"])}">
{f'<meta property="og:image" content="{esc(SITE["url"].rstrip("/"))}/assets/img/grandma-cartoon.jpg">' if SITE["url"] else ''}

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,500;0,600;0,700;1,500&family=Crimson+Text:ital,wght@0,400;0,600;1,400&family=Caveat:wght@500;600&display=swap">
<link rel="stylesheet" href="{p}assets/css/style.css">{extra_css}
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
"""


def header(depth, current=""):
    p = "../" * depth
    links = []
    for href, label in NAV:
        cur = ' aria-current="page"' if href == current else ""
        links.append(f'<a href="{p}{href}"{cur}>{esc(label)}</a>')
    return f"""<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="{p}index.html">
      <span class="brand-mark">{esc(SITE["title"])}</span>
      <span class="brand-sub">{esc(SITE["subtitle"])}</span>
    </a>
    <nav class="nav" id="site-nav" aria-label="Main">
      {''.join(links)}
    </nav>
  </div>
</header>
"""


def footer(depth):
    p = "../" * depth
    cats = [c for c in ordered_cats(cat_counts_map()) if c != "other"]
    cat_links = "".join(
        f'<li><a href="{p}recipes/{CAT_SLUGS[c]}.html">{esc(CAT_LABEL[c])}</a></li>'
        for c in cats[:6])
    return f"""<footer class="site-footer">
  <div class="wrap footer-inner">
    <div class="footer-brand">
      <span class="brand-mark">{esc(SITE["title"])}</span>
      <p>{esc(SITE["tagline"])}</p>
    </div>
    <div>
      <h4>Browse</h4>
      <ul>
        <li><a href="{p}recipes/index.html">All recipes</a></li>
        {cat_links}
      </ul>
    </div>
    <div>
      <h4>The Project</h4>
      <ul>
        <li><a href="{p}about.html">The story behind the book</a></li>
        <li><a href="{p}transcribe.html">Help us read the last cards</a></li>
        <li><a href="{p}data/recipes.json">Recipe data (JSON)</a></li>
      </ul>
    </div>
  </div>
  <div class="wrap footer-bottom">
    <span>&copy; {esc(SITE["year"])} {esc(SITE["family"])} &middot; Made with love, and butter.</span>
    <span>Transcribed from &ldquo;{esc(SITE["source_doc"])}&rdquo;</span>
  </div>
</footer>
<script src="{p}assets/js/site.js" defer></script>
</body>
</html>
"""


def page(title, body, depth, current="", description=None):
    return (head(title, depth, description)
            + header(depth, current)
            + f'<main id="main">\n{body}\n</main>\n'
            + footer(depth))


def ornament():
    return '<div class="ornament" aria-hidden="true"><span>&#10022;</span></div>'


def cat_counts_map():
    counts = {}
    for r in RECIPES:
        counts[r["category"]] = counts.get(r["category"], 0) + 1
    return counts


def ordered_cats(counts):
    """Categories in a sensible kitchen order, skipping any that are empty."""
    order = [k for k, _, _ in CAT_RULES] + ["other"]
    return [c for c in order if c in counts]


def tab_bar(active="all"):
    """Recipe-box divider tabs.

    Each tab links to a real page rather than filtering in place, so the link
    can be bookmarked, shared with a sibling, and works with no JavaScript.
    Must be called from a page inside recipes/.
    """
    counts = cat_counts_map()
    items = [("all", "All recipes", "index.html", len(RECIPES))]
    for c in ordered_cats(counts):
        items.append((c, CAT_LABEL[c], CAT_SLUGS[c] + ".html", counts[c]))

    out = []
    for key, label, href, n in items:
        cls = "tab tab-active" if key == active else "tab"
        cur = ' aria-current="page"' if key == active else ""
        out.append(f'<a class="{cls}" href="{href}"{cur}>{esc(label)}'
                   f'<span class="tab-n">{n}</span></a>')
    return ('<nav class="tabs" aria-label="Recipe categories">'
            + "".join(out) + "</nav>")


# --------------------------------------------------------------------------
# Load data
# --------------------------------------------------------------------------
def load():
    raw = json.load(open(DATA, encoding="utf-8"))
    recipes = []
    used = set()
    unreadable_n = 0

    for r in raw:
        title = (r.get("title") or "").strip()
        unreadable = title.lower().startswith("hard to read")
        cat = "other" if unreadable else categorise(title)

        if unreadable:
            unreadable_n += 1
            base = "unreadable-card-%d" % unreadable_n
        else:
            base = slugify(title)
        slug, n = base, 2
        while slug in used:
            slug = "%s-%d" % (base, n)
            n += 1
        used.add(slug)

        hay = " ".join([title] + (r.get("ingredients") or []) + (r.get("steps") or [])
                       + [r.get("attribution") or "", r.get("yield") or ""]).lower()

        recipes.append({
            "title": title,
            "slug": slug,
            "category": cat,
            "category_label": CAT_LABEL[cat],
            "yield": r.get("yield"),
            "attribution": r.get("attribution"),
            "notes": r.get("notes") or [],
            "ingredients": r.get("ingredients") or [],
            "steps": r.get("steps") or [],
            "image": r.get("image"),
            "photo_file_id": r.get("photo_file_id"),
            "unreadable": unreadable,
            "search": hay,
        })

    # Two cards sometimes carry the same name (e.g. two different Carrot Cakes).
    # Keep both, but give the second one a label so nobody wonders which is which.
    seen = {}
    for r in recipes:
        if r["unreadable"]:
            continue
        key = r["title"].lower()
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            extra = r["attribution"] or ("version %d" % seen[key])
            r["title"] = "%s (%s)" % (r["title"], extra)

    # Reading order: readable recipes alphabetically, then the unreadable cards.
    readable = sorted([r for r in recipes if not r["unreadable"]],
                      key=lambda r: r["title"].lower())
    unread = [r for r in recipes if r["unreadable"]]
    return readable + unread


RECIPES = load()
BY_SLUG = {r["slug"]: r for r in RECIPES}


# --------------------------------------------------------------------------
# Components
# --------------------------------------------------------------------------
def recipe_card(r, depth):
    p = "../" * depth
    if r["unreadable"]:
        photo = (f'<div class="card-photo"><img src="{p}assets/photos/thumbs/{r["image"]}" '
                 f'alt="Handwritten recipe card awaiting transcription" loading="lazy" decoding="async"></div>')
        meta = '<span class="tag tag-gold">Awaiting transcription</span>'
        foot = '<span>Help us read it</span><span class="arrow">&rarr;</span>'
        title = "An unread card"
    else:
        photo = (f'<div class="card-photo"><img src="{p}assets/photos/thumbs/{r["image"]}" '
                 f'alt="Original handwritten card for {esc(r["title"])}" loading="lazy" decoding="async"></div>')
        bits = []
        if r["attribution"]:
            bits.append(f'<span>{esc(r["attribution"])}</span>')
        if r["yield"]:
            bits.append(f'<span>{esc(r["yield"])}</span>')
        if not bits:
            bits.append(f'<span>{esc(r["category_label"])}</span>')
        meta = '<span class="card-meta">' + '<span class="dot"></span>'.join(bits) + '</span>'
        foot = (f'<span>{esc(r["category_label"])}</span>'
                f'<span class="arrow">&rarr;</span>')
        title = esc(r["title"])

    return f"""<a class="card" href="{p}recipes/{r['slug']}.html"
   data-category="{r['category']}" data-search="{esc(r['search'])}">
  {photo}
  <div class="card-body">
    <h3 class="card-title">{title}</h3>
    {meta}
    <div class="card-foot">{foot}</div>
  </div>
</a>"""


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------
def hero_figure():
    """The arched portrait of Grandma.

    Uses the commissioned cartoon when it exists, and falls back to one of the
    original recipe cards until then, so the layout never shows a broken image.
    """
    src = alt = cap = None
    for name in ("grandma-cartoon.jpg", "grandma-cartoon.png"):
        if os.path.exists(os.path.join(ROOT, "assets", "img", name)):
            src = "assets/img/" + name
            alt = ("Cartoon illustration of Grandma Betty in her kitchen, wearing "
                   "glasses and a 1970s house dress and apron, holding a handwritten "
                   "recipe card in one hand and a peanut butter cookie in the other")
            cap = "Grandma Betty, in her kitchen"
            break

    if src is None:
        pick = next((x for x in RECIPES if not x["unreadable"] and x["image"]), None)
        src = "assets/photos/%s" % pick["image"]
        alt = "One of Grandma Betty's original handwritten recipe cards"
        cap = "One of the original cards"

    return f"""<figure class="hero-figure">
  <div class="hero-arch">
    <img src="{src}" alt="{esc(alt)}" width="1100" height="812" decoding="async">
    <figcaption>{esc(cap)}</figcaption>
  </div>
</figure>"""


def build_home():
    readable = [r for r in RECIPES if not r["unreadable"]]
    unread = [r for r in RECIPES if r["unreadable"]]

    featured_titles = ["Texas Sheet Cake", "Cheese Ball", "Orange Rolls",
                       "Carrot Cake", "Hello Dollys", "Popcorn Balls"]
    featured = []
    for t in featured_titles:
        for r in readable:
            if r["title"].lower() == t.lower():
                featured.append(r)
                break
    featured = featured[:6] or readable[:6]

    cat_counts = {}
    for r in readable:
        cat_counts[r["category"]] = cat_counts.get(r["category"], 0) + 1
    cat_order = [k for k, _, _ in CAT_RULES] + ["other"]
    cat_order = [c for c in cat_order if c in cat_counts]

    cat_cards = "".join(
        f"""<a class="card" href="recipes/{CAT_SLUGS[c]}.html" style="text-decoration:none">
  <div class="card-body" style="padding:1.6rem 1.35rem 1.4rem">
    <h3 class="card-title">{esc(CAT_LABEL[c])}</h3>
    <div class="card-meta"><span>{cat_counts[c]} recipe{'s' if cat_counts[c] != 1 else ''}</span></div>
    <div class="card-foot"><span>Browse</span><span class="arrow">&rarr;</span></div>
  </div>
</a>""" for c in cat_order)

    gallery = "".join(
        f'<figure><img src="assets/photos/thumbs/{r["image"]}" '
        f'alt="Original handwritten card for {esc(r["title"])}" loading="lazy" '
        f'decoding="async" data-lightbox="assets/photos/{r["image"]}" '
        f'data-caption="{esc(r["title"])}"></figure>'
        for r in readable[:12])

    featured_cards = "".join(recipe_card(r, 0) for r in featured)

    body = f"""
<section class="hero">
  <div class="hero-art" aria-hidden="true"></div>
  <div class="wrap">
    <div class="hero-grid">
      <div class="hero-copy">
        <p class="hero-eyebrow">{esc(SITE["family"])}</p>
        <h1>{esc(SITE["title"])}</h1>
        <span class="hero-title-alt">{esc(SITE["subtitle"])}</span>
        <p class="hero-tagline">{esc(SITE["tagline"])}</p>
        <div class="hero-actions">
          <a class="btn" href="recipes/index.html">Open the recipe box</a>
          <a class="btn btn-ghost" href="about.html">Read the story</a>
        </div>
      </div>
      {hero_figure()}
    </div>
  </div>
</section>

<section class="section band-gold" style="padding-top:2.25rem">
  <div class="wrap">
    <div class="stats">
      <div class="stat"><span class="stat-num">{len(readable)}</span><span class="stat-label">Recipes transcribed</span></div>
      <div class="stat"><span class="stat-num">{len(RECIPES)}</span><span class="stat-label">Original cards</span></div>
      <div class="stat"><span class="stat-num">{len(unread)}</span><span class="stat-label">Waiting for a reader</span></div>
      <div class="stat"><span class="stat-num">{len(cat_counts)}</span><span class="stat-label">Categories</span></div>
    </div>

    <p class="lede">{esc(SITE["description"])}</p>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h2>Family Favourites</h2>
      <p>The ones that never last long on the table</p>
    </div>
    <div class="grid">{featured_cards}</div>
  </div>
</section>

<section class="section band-avocado">
  <div class="wrap">
    <div class="section-head">
      <h2>Browse by Category</h2>
      <p>Everything in the box, sorted the way a kitchen thinks</p>
    </div>
    <div class="grid">{cat_cards}</div>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h2>The Original Cards</h2>
      <p>Every recipe here started as handwriting. Click any card to see it full size.</p>
    </div>
    <div class="gallery">{gallery}</div>
  </div>
</section>

<section class="section band-cream">
  <div class="wrap">
    <div class="feature-band">
      <h2>{len(unread)} cards are still waiting</h2>
      <p>Some of the handwriting has faded past reading. If you can make one out,
         you are the only person who can save it.</p>
      <a class="btn" href="transcribe.html">Help us read them</a>
    </div>
  </div>
</section>
"""
    write(os.path.join(ROOT, "index.html"), page(
        f'{SITE["title"]} \u2013 {SITE["subtitle"]}', body, 0, "index.html"))


def build_index():
    readable = [r for r in RECIPES if not r["unreadable"]]
    unread = [r for r in RECIPES if r["unreadable"]]
    cards = "".join(recipe_card(r, 1) for r in readable + unread)

    body = f"""
<section class="section" style="padding-bottom:1rem">
  <div class="wrap">
    <p class="crumbs"><a href="../index.html">Home</a><span class="sep">/</span>Recipes</p>
    <div class="section-head left">
      <h1 style="font-size:clamp(1.9rem,4.4vw,2.7rem)">The Recipe Box</h1>
      <p>{len(readable)} transcribed recipes and {len(unread)} original cards, all in one place</p>
    </div>

    {tab_bar("all")}

    <div class="box">
      <div class="toolbar">
        <div class="search-row">
          <div class="search-field">
            <svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" aria-hidden="true">
              <circle cx="11" cy="11" r="7"></circle><path d="M20 20l-3.5-3.5"></path>
            </svg>
            <input id="search" type="search" placeholder="Search by name, ingredient or who gave it to us&hellip;"
                   aria-label="Search recipes" autocomplete="off">
          </div>
          <span class="result-count" id="result-count">{len(RECIPES)} recipes</span>
        </div>
      </div>

      <div class="grid" id="recipe-grid">{cards}</div>

      <div class="empty" id="empty-state" hidden>
        <div class="big">Nothing in the box matches that</div>
        <p>Try a shorter word, or clear the search to see everything.</p>
      </div>
    </div>
  </div>
</section>
"""
    write(os.path.join(ROOT, "recipes", "index.html"),
          page("The Recipe Box", body, 1, "recipes/index.html",
               "Browse every recipe in Betty's Bakery \u2013 cakes, cookies, candies, "
               "mains, soups, salads and the original handwritten cards."))


def build_category(key):
    """One page per category, reached from the tab bar."""
    label = CAT_LABEL[key]
    blurb = CAT_BLURB.get(key, "")

    if key == "other":
        items = [r for r in RECIPES if r["unreadable"]]
    else:
        items = [r for r in RECIPES
                 if r["category"] == key and not r["unreadable"]]

    cards = "".join(recipe_card(r, 1) for r in items)
    plural = "s" if len(items) != 1 else ""

    body = f"""
<section class="section" style="padding-bottom:1rem">
  <div class="wrap">
    <p class="crumbs">
      <a href="../index.html">Home</a><span class="sep">/</span>
      <a href="index.html">Recipes</a><span class="sep">/</span>{esc(label)}
    </p>
    <div class="section-head left">
      <h1 style="font-size:clamp(1.9rem,4.4vw,2.7rem)">{esc(label)}</h1>
      <p>{esc(blurb)}</p>
    </div>

    {tab_bar(key)}

    <div class="box">
      <p class="result-count" style="margin:0 0 1.35rem">
        {len(items)} recipe{plural}
      </p>
      <div class="grid">{cards}</div>
    </div>
  </div>
</section>
"""
    write(os.path.join(ROOT, "recipes", CAT_SLUGS[key] + ".html"),
          page(f'{label} \u2013 {SITE["title"]}', body, 1, "",
               f'{label} from {SITE["title"]}, a family cookbook. {blurb}'))


def split_ingredients(steps):
    """Pull the ingredient lines off the front of the transcribed steps.

    The Doc was transcribed as a flat run of lines per card, with the
    quantities and the method in the same list. Cards are written
    ingredients-first, so a leading run of lines that read like quantities
    is lifted into the Ingredients checklist and the rest stays as Method.

    Nothing is ever dropped or reworded: a line only moves between two
    lists on the same page, and the original card photo sits underneath.

    Returns (ingredients, method). If the card does not open with a run of
    quantity lines, the text is left exactly as it was.
    """
    if not steps:
        return [], []

    # A line that opens with an amount: "2 cups flour", "1/2 tsp salt",
    # "1 pkg lemon Jell-O", "a pinch of salt", "pinch of soda".
    AMOUNT = re.compile(
        r"""^\s*(?:
              \d+\s*/\s*\d+                  # 1/2, 3/4
            | \d+(?:\.\d+)?
            | [¼½¾⅓⅔⅛⅜⅝⅞]
            | (?:a|an|one|two|three|some|few|several)\b
            | (?:pkg|package|box|can|jar|stick|cube|cubes|slice|slices|clove|cloves|
               bunch|handful|pinch|dash|drops?|lb|lbs|oz|ounce|ounces|cup|cups|
               tsp|tbsp|tablespoons?|teaspoons?|pint|quart|gallon|ml|litre|liter|gram|grams|kg)\b
        )""",
        re.IGNORECASE | re.VERBOSE,
    )

    def looks_like_amount(line):
        text = line.strip()
        if not text or len(text) > 90:
            return False
        # "2. Bake at 350 for 30 minutes" is a numbered step.
        if re.match(r"^\d+\s*[.)]\s", text):
            return False
        # A sentence that ends in a full stop and runs on is prose, not a
        # shopping-list line.
        if text.endswith(".") and len(text.split()) > 9:
            return False
        return bool(AMOUNT.match(text))

    cut = 0
    for line in steps:
        if not looks_like_amount(line):
            break
        cut += 1

    # Only bother when we found a real run of them. A single line is more
    # likely a heading or a step that happens to start with a number.
    if cut < 2:
        return [], list(steps)

    return [s.strip() for s in steps[:cut]], [s.strip() for s in steps[cut:]]


def build_recipe(r, idx):
    p = "../" * 1
    others = [x for x in RECIPES if not x["unreadable"]]
    pos = next((i for i, x in enumerate(others) if x["slug"] == r["slug"]), None)
    prev_r = others[pos - 1] if pos else None
    next_r = others[pos + 1] if pos is not None and pos + 1 < len(others) else None

    if r["unreadable"]:
        ing_html = ""
        steps_html = ""
        intro = f"""
    <div class="callout" style="margin-bottom:2rem">
      <h3>This card has not been transcribed yet</h3>
      <p>The handwriting on this one has faded past reading. The original card is
         below &mdash; if you can make it out, you are the only person who can save it.</p>
    </div>"""
    else:
        # Most cards were transcribed as one flat list of lines, with the
        # quantities and the method together. Lift the leading quantity run
        # into a real checklist so the "tick it off" feature works.
        ings = list(r["ingredients"])
        steps = list(r["steps"])
        if not ings and steps:
            ings, steps = split_ingredients(steps)

        if ings:
            ing_items = "".join(
                f'<li><label for="ing{i}">'
                f'<input type="checkbox" id="ing{i}">'
                f'<span>{esc(x)}</span></label></li>'
                for i, x in enumerate(ings))
            ing_html = f"""
    <aside class="panel">
      <h2 class="panel-title">Ingredients <small>
        <button class="link-btn" id="reset-checks" type="button">reset</button>
      </small></h2>
      <ul class="ingredients" id="ingredient-list">{ing_items}</ul>
    </aside>"""
        else:
            # No separate ingredient list on this card: do not show an empty
            # box with a heading and nothing under it.
            ing_html = ""

        if steps:
            step_items = "".join(f"<li>{esc(s)}</li>" for s in steps)
            steps_html = f"""
    <div class="panel">
      <h2 class="panel-title">Method</h2>
      <ol class="steps">{step_items}</ol>
      {notes_html(r)}
    </div>"""
        else:
            # Three cards came out of the transcription as ingredients only.
            # Say so plainly and point at the card rather than leaving a
            # Method heading with an empty list under it.
            steps_html = f"""
    <div class="panel">
      <h2 class="panel-title">Method</h2>
      <p class="muted">Only the ingredients were captured from this card. The
         method is written on the original card below &mdash; click it to read
         it full size, or use <a href="../transcribe.html">Help us read</a> to
         type it up.</p>
      {notes_html(r)}
    </div>"""

        intro = ""
        if r["notes"]:
            intro = ""

    meta_bits = []
    if r["attribution"]:
        meta_bits.append(f'<span>From the kitchen of {esc(r["attribution"])}</span>')
    if r["yield"]:
        meta_bits.append(f'<span>{esc(r["yield"])}</span>')
    meta_bits.append(f'<span>{esc(r["category_label"])}</span>')
    meta = '<span class="dot"></span>'.join(meta_bits)

    photo = ""
    if r["image"]:
        photo = f"""
<section class="original-card">
  <div class="section-head" style="margin-bottom:1.25rem">
    <h2 style="font-size:1.5rem">The Original Card</h2>
    <p>Click to see it full size</p>
  </div>
  <div class="polaroid" data-lightbox="{p}assets/photos/{r['image']}"
       data-caption="{esc(r['title'])}" role="button" tabindex="0"
       aria-label="View the original card for {esc(r['title'])} full size">
    <span class="tape" aria-hidden="true"></span>
    <img src="{p}assets/photos/{r['image']}"
         alt="Original handwritten recipe card for {esc(r['title'])}"
         loading="lazy" decoding="async">
    <span class="polaroid-caption">{esc(r['title'])}</span>
  </div>
</section>"""

    nav_bits = []
    if prev_r:
        nav_bits.append(f'<a href="{prev_r["slug"]}.html"><span class="dir">&larr; Previous</span>'
                        f'<span class="name">{esc(prev_r["title"])}</span></a>')
    else:
        nav_bits.append("<span></span>")
    if next_r:
        nav_bits.append(f'<a class="next" href="{next_r["slug"]}.html"><span class="dir">Next &rarr;</span>'
                        f'<span class="name">{esc(next_r["title"])}</span></a>')
    else:
        nav_bits.append("<span></span>")

    body = f"""
<article>
<section class="recipe-hero">
  <div class="wrap">
    <p class="crumbs">
      <a href="{p}index.html">Home</a><span class="sep">/</span>
      <a href="{p}recipes/index.html">Recipes</a><span class="sep">/</span>
      <a href="{CAT_SLUGS[r['category']]}.html">{esc(r['category_label'])}</a>
    </p>
    <h1 class="recipe-title">{esc(r['title'])}</h1>
    <div class="recipe-meta">{meta}</div>
    <div class="hero-actions no-print" style="justify-content:flex-start;margin-top:1.25rem">
      <button class="btn btn-sm" type="button" data-print>Print this recipe</button>
      <a class="btn btn-ghost btn-sm" href="{p}recipes/index.html">Back to the box</a>
    </div>
  </div>
</section>

<section class="section" style="padding-top:0">
  <div class="wrap">
    {intro}
    <div class="recipe-layout">
      {ing_html}
      {steps_html}
    </div>
    {photo}
    <nav class="recipe-nav no-print" aria-label="Recipe navigation">
      {''.join(nav_bits)}
    </nav>
  </div>
</section>
</article>

<div class="lightbox" id="lightbox" role="dialog" aria-modal="true" aria-hidden="true" aria-label="Original recipe card">
  <button class="lightbox-close" id="lightbox-close" type="button" aria-label="Close">&times;</button>
  <img id="lightbox-img" alt="">
  <p class="lightbox-caption" id="lightbox-caption"></p>
</div>
"""
    if r["unreadable"]:
        desc = ("An original handwritten recipe card from Betty's Bakery that has "
                "not been transcribed yet. Help read it.")
    else:
        bits = (r["ingredients"] or r["steps"])[:6]
        desc = "%s from %s, a family cookbook." % (r["title"], SITE["title"])
        if bits:
            desc += " " + ", ".join(bits) + "."

    write(os.path.join(ROOT, "recipes", r["slug"] + ".html"),
          page(f'{r["title"]} \u2013 {SITE["title"]}', body, 1, "", desc))


def notes_html(r):
    if not r["notes"]:
        return ""
    items = "".join(f"<li>{esc(n)}</li>" for n in r["notes"])
    return f'<div class="note-box"><strong>Notes:</strong> {items}</div>'


def build_about():
    readable = [r for r in RECIPES if not r["unreadable"]]
    unread = [r for r in RECIPES if r["unreadable"]]
    attributions = sorted({r["attribution"] for r in readable if r["attribution"]})

    body = f"""
<section class="section">
  <div class="narrow">
    <div class="section-head">
      <h1 style="font-size:clamp(2rem,5vw,3rem)">The Story Behind the Book</h1>
      <p>How a box of handwritten cards became a website</p>
    </div>

    <div class="prose">
      <p>Some families keep their history in photographs. Ours keeps it in
         stained index cards, in the margins of newspapers, and on the backs of
         envelopes &mdash; in {esc(SITE["grandma"])}&rsquo;s handwriting.</p>

      <p>For decades these recipes lived in a single Google Doc, typed up one card
         at a time so they would not be lost. The cards themselves were scanned and
         linked beside each transcription, so every recipe still carries the
         handwriting it came from.</p>

      <p>This site is the next step. It puts all <strong>{len(readable)} transcribed
         recipes</strong> and <strong>{len(RECIPES)} original cards</strong> in one
         place that any of us can open from a phone in the middle of a grocery store,
         or print out and take into the kitchen.</p>

      <h2>What&rsquo;s in the box</h2>
      <p>The collection runs from weeknight dinners to the desserts that showed up
         at every reunion. A few of the recipes carry the name of whoever gave them
         to the family:</p>
      <ul>
        {''.join(f'<li><strong>{esc(a)}</strong></li>' for a in attributions)}
      </ul>
      <p>Each one is a small record of who was in the kitchen, and who loved us
         enough to write it down.</p>

      <blockquote>
        <p>A recipe is only half a thing until somebody cooks it.</p>
      </blockquote>

      <h2>How this was made</h2>
      <p>The recipes were extracted from the original Google Doc,
         &ldquo;{esc(SITE["source_doc"])}&rdquo;, along with the scanned image of every
         handwritten card. The site itself is plain HTML and CSS &mdash; no database,
         no login, nothing to break &mdash; hosted free on GitHub Pages. The whole
         thing is a folder of files that can be copied, backed up, or handed to
         anyone.</p>

      <h2>How to add a recipe</h2>
      <ol>
        <li>Add the recipe to the Google Doc, following the same two-column layout
            (photo on the left, transcription on the right).</li>
        <li>Re-run the extraction and build scripts, or send the new card to whoever
            maintains the site.</li>
        <li>Push the change to GitHub. The site updates itself within a minute.</li>
      </ol>

      <h2>{len(unread)} cards still need a reader</h2>
      <p>Some of the handwriting has faded past the point where it could be typed.
         They are all collected on one page. If you recognise a hand, or can guess
         at a word, that card is saved.</p>
      <p><a class="btn" href="transcribe.html">See the cards we can&rsquo;t read</a></p>
    </div>
  </div>
</section>
"""
    write(os.path.join(ROOT, "about.html"),
          page(f'The Story \u2013 {SITE["title"]}', body, 0, "about.html",
               "The story behind Betty's Bakery, the family cookbook, and how the "
               "handwritten recipe cards became a website."))


def build_transcribe():
    unread = [r for r in RECIPES if r["unreadable"]]
    cards = "".join(f"""
<div class="polaroid" data-lightbox="assets/photos/{r['image']}"
     data-caption="Card {i+1} of {len(unread)}" role="button" tabindex="0"
     aria-label="View card {i+1} full size" style="margin-bottom:2.5rem">
  <span class="tape" aria-hidden="true"></span>
  <img src="assets/photos/{r['image']}"
       alt="Handwritten recipe card awaiting transcription" loading="lazy" decoding="async">
  <span class="polaroid-caption">Card {i+1} of {len(unread)}</span>
</div>""" for i, r in enumerate(unread))

    body = f"""
<section class="section">
  <div class="wrap">
    <div class="section-head">
      <h1 style="font-size:clamp(2rem,5vw,3rem)">Help Us Read These</h1>
      <p>{len(unread)} cards whose handwriting has faded past reading</p>
    </div>

    <div class="callout" style="max-width:70ch;margin:0 auto 2.5rem">
      <h3>What we need</h3>
      <p>Click any card to open it full size. If you can make out the recipe &mdash;
         even just the title and a few ingredients &mdash; write it down and send it
         to whoever keeps the Google Doc. One person&rsquo;s memory of
         &ldquo;that&rsquo;s the one with the brown sugar on top&rdquo; is enough to
         bring a recipe back.</p>
      <p style="margin-bottom:0">When a card gets transcribed, it moves out of this
         page and into the recipe box with all the others.</p>
    </div>

    <div style="max-width:760px;margin-inline:auto">{cards}</div>
  </div>
</section>

<div class="lightbox" id="lightbox" role="dialog" aria-modal="true" aria-hidden="true" aria-label="Original recipe card">
  <button class="lightbox-close" id="lightbox-close" type="button" aria-label="Close">&times;</button>
  <img id="lightbox-img" alt="">
  <p class="lightbox-caption" id="lightbox-caption"></p>
</div>
"""
    write(os.path.join(ROOT, "transcribe.html"),
          page(f'Help Us Read \u2013 {SITE["title"]}', body, 0, "transcribe.html",
               "The handwritten recipe cards from Betty's Bakery that have not been "
               "transcribed yet. Help read them."))


def build_404():
    body = """
<section class="section">
  <div class="narrow" style="text-align:center">
    <p class="hero-eyebrow">Page not found</p>
    <h1 style="font-size:clamp(2.5rem,7vw,4rem)">This page is missing</h1>
    <p class="lede" style="margin-top:1rem">The recipe you were looking for may have
       been renamed, or the link may have a typo in it.</p>
    <div class="hero-actions" style="margin-top:2rem">
      <a class="btn" href="index.html">Back to the kitchen</a>
      <a class="btn btn-ghost" href="recipes/index.html">Browse all recipes</a>
    </div>
  </div>
</section>
"""
    write(os.path.join(ROOT, "404.html"), page("Page not found", body, 0, ""))


def build_data():
    write(OUT_JSON, json.dumps({
        "site": SITE,
        "categories": [{"key": k, "label": v} for k, v in CAT_LABEL.items()],
        "recipes": RECIPES,
    }, indent=2, ensure_ascii=False))


def build_sitemap():
    base = SITE["url"].rstrip("/")
    if not base:
        return
    urls = ["", "recipes/index.html", "about.html", "transcribe.html"]
    urls += ["recipes/%s.html" % CAT_SLUGS[c] for c in ordered_cats(cat_counts_map())]
    urls += ["recipes/%s.html" % r["slug"] for r in RECIPES]
    today = date.today().isoformat()
    entries = "".join(
        f"  <url><loc>{base}/{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
    write(os.path.join(ROOT, "sitemap.xml"),
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + entries + "</urlset>\n")


SW_TEMPLATE = r"""/* ==========================================================================
   Betty's Bakery - service worker
   GENERATED by tools/build.py - edit the template there, not this file.

   Lets the family install the site to a home screen and keep using it with
   no signal, which matters when you are standing in a grocery store or in
   the middle of cooking.

   Strategy per file type:
     HTML pages      network first, cache as the offline fallback
     CSS / JS        stale-while-revalidate, so updates land on the next visit
     images, fonts   cache first, they never change under the same name

   The whole cookbook is precached, so every recipe opens offline. Card
   photographs are cached the first time you look at them.
   ========================================================================== */

const VERSION = 'betty-%(version)s';
const CACHE = `betty-bakery-${VERSION}`;

/* The shell plus every page of the cookbook. */
const SHELL = %(shell)s;

const FONT_HOSTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      // Individual requests, not addAll: one missing file must not abort
      // the whole install and leave the site without a worker.
      .then((cache) => Promise.all(
        SHELL.map((url) => cache.add(url).catch(() => null))
      ))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => k !== CACHE && k.startsWith('betty-bakery-'))
            .map((k) => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

function isFont(url) {
  return FONT_HOSTS.includes(url.hostname);
}

function isPage(request) {
  return request.mode === 'navigate' ||
         (request.destination === '' &&
          (request.headers.get('accept') || '').includes('text/html'));
}

function isShellAsset(url) {
  return /\.(css|js|webmanifest)$/.test(url.pathname) || url.pathname.endsWith('/');
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);

  /* --- cross-origin: only the web fonts, everything else goes straight out */
  if (url.origin !== self.location.origin) {
    if (!isFont(url)) return;
    event.respondWith(
      caches.open(CACHE).then(async (cache) => {
        const hit = await cache.match(request);
        if (hit) return hit;
        try {
          const res = await fetch(request);
          if (res && (res.ok || res.type === 'opaque')) cache.put(request, res.clone());
          return res;
        } catch (err) {
          return hit || Response.error();
        }
      })
    );
    return;
  }

  /* --- HTML pages: network first so edits show up straight away */
  if (isPage(request)) {
    event.respondWith(
      (async () => {
        try {
          const res = await fetch(request);
          const cache = await caches.open(CACHE);
          cache.put(request, res.clone());
          return res;
        } catch (err) {
          const cache = await caches.open(CACHE);
          const hit = await cache.match(request);
          if (hit) return hit;
          // A page we have never seen: fall back to the recipe box rather
          // than showing an error, so the family can still find something.
          const box = await cache.match('./recipes/index.html');
          if (box) return box;
          return new Response(
            '<!doctype html><meta charset="utf-8">' +
            '<title>Offline</title>' +
            '<body style="font-family:Georgia,serif;background:#f7f0e1;' +
            'color:#2f2620;padding:3rem;text-align:center">' +
            '<h1>You are offline</h1>' +
            '<p>Reconnect once and the whole cookbook will be saved on this device.</p>' +
            '</body>',
            { status: 200, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
          );
        }
      })()
    );
    return;
  }

  /* --- CSS / JS: serve from cache instantly, refresh it in the background */
  if (isShellAsset(url)) {
    event.respondWith(
      caches.open(CACHE).then(async (cache) => {
        const hit = await cache.match(request);
        const network = fetch(request).then((res) => {
          if (res && res.ok) cache.put(request, res.clone());
          return res;
        }).catch(() => hit);
        return hit || network;
      })
    );
    return;
  }

  /* --- images and everything else: cache first */
  event.respondWith(
    caches.open(CACHE).then(async (cache) => {
      const hit = await cache.match(request);
      if (hit) return hit;
      try {
        const res = await fetch(request);
        if (res && res.ok) cache.put(request, res.clone());
        return res;
      } catch (err) {
        return hit || Response.error();
      }
    })
  );
});

/* Let the page tell the worker to skip waiting, so an update applies
   without the family having to close and reopen the app. */
self.addEventListener('message', (event) => {
  if (event.data === 'skip-waiting') self.skipWaiting();
});
"""


def build_service_worker():
    """Write sw.js with every page of the cookbook in the precache list.

    The version is a hash of the built output, so a device only drops its
    cache when something actually changed.
    """
    pages = ["", "recipes/index.html", "about.html", "transcribe.html"]
    pages += ["recipes/%s.html" % CAT_SLUGS[c] for c in ordered_cats(cat_counts_map())]
    pages += ["recipes/%s.html" % r["slug"] for r in RECIPES]

    shell = ["./" + p if p else "./" for p in pages]
    shell += [
        "./assets/css/style.css",
        "./assets/js/site.js",
        "./manifest.webmanifest",
        "./data/recipes.json",
        "./assets/img/favicon.svg",
        "./assets/img/favicon-32.png",
        "./assets/img/icon-192.png",
        "./assets/img/icon-512.png",
        "./assets/img/icon-maskable-512.png",
        "./assets/img/apple-touch-icon.png",
        "./assets/img/grandma-cartoon.jpg",
        "./assets/img/kitchen-bg.jpg",
    ]

    # Version = hash of everything the worker will serve, so it changes
    # exactly when the content does.
    h = hashlib.sha256()
    for rel in shell:
        p = os.path.join(ROOT, rel.lstrip("./"))
        if os.path.isfile(p):
            with open(p, "rb") as f:
                h.update(f.read())
    version = h.hexdigest()[:10]

    listing = "[\n" + "".join("  '%s',\n" % s for s in shell) + "]"
    write(os.path.join(ROOT, "sw.js"),
          SW_TEMPLATE % {"version": version, "shell": listing})
    print("  service worker: %d pages precached, version %s" % (len(shell), version))


def build_favicon():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="10" fill="#f7f0e1"/>
  <circle cx="32" cy="32" r="25" fill="none" stroke="#a8542f" stroke-width="2"/>
  <circle cx="32" cy="32" r="20" fill="none" stroke="#ddd0b8" stroke-width="1" stroke-dasharray="2 3"/>
  <text x="32" y="43" font-family="Georgia,serif" font-size="30" font-weight="700"
        fill="#2f2620" text-anchor="middle">B</text>
</svg>
"""
    write(os.path.join(ROOT, "assets", "img", "favicon.svg"), svg)


def build_static():
    """Add the small repo plumbing files GitHub Pages needs."""
    # .nojekyll stops GitHub Pages from running the site through Jekyll,
    # which would ignore paths it does not recognise.
    write(os.path.join(ROOT, ".nojekyll"), "")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    print("Betty's Bakery - building site")
    print("  recipes: %d (%d unreadable)" % (
        len(RECIPES), sum(1 for r in RECIPES if r["unreadable"])))

    print("  clearing previous output...")
    clean()

    print("  optimising photos...")
    optimise_photos(RECIPES)

    print("  writing pages...")
    build_home()
    build_index()
    for c in ordered_cats(cat_counts_map()):
        build_category(c)
    for i, r in enumerate(RECIPES):
        build_recipe(r, i)
    build_about()
    build_transcribe()
    build_404()
    build_data()
    build_sitemap()
    build_favicon()
    build_static()
    build_service_worker()

    # Report size
    total = 0
    for dirpath, _dirs, files in os.walk(ROOT):
        parts = dirpath.split(os.sep)
        if "tools" in parts or ".git" in parts:
            continue
        for f in files:
            total += os.path.getsize(os.path.join(dirpath, f))
    print("  done. published size: %.1f MB" % (total / 1e6))
    print("  pages: %d" % (3 + len(RECIPES)))


if __name__ == "__main__":
    main()
