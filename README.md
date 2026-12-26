# Betty's Bakery — A Family Cookbook

A website for the Workman family recipes: **69 transcribed recipes** and **77 original
handwritten cards**, all in one place, free to host, and easy for anyone to open from
a phone.

Every recipe page shows the typed instructions next to a scan of the card it came
from, so the handwriting is never lost.

---

## What's in here

| Path | What it is |
| --- | --- |
| `index.html` | The home page — family favourites, categories, a gallery of the original cards |
| `recipes/index.html` | The recipe box: search, category filters, every card in a grid |
| `recipes/*.html` | One page per recipe, with ingredients, method, the original card and a print button |
| `about.html` | The story of the book and how to add a recipe |
| `transcribe.html` | The 8 cards whose handwriting is too faded to read — help wanted |
| `assets/css/style.css` | The whole design: paper, ink, terracotta and sage |
| `assets/js/site.js` | Search, filtering, ingredient checkboxes, the photo lightbox |
| `assets/photos/` | The optimised card scans (full size + thumbnails) |
| `data/recipes.json` | All the recipe data in one machine-readable file |
| `tools/` | The scripts that build the site from the Google Doc |

The site is **plain static HTML and CSS**. No database, no build step to deploy, no
login, nothing that can break. It is just a folder of files.

---

## Running it locally

You don't need anything installed — just open `index.html` in a browser.

If you'd rather serve it (so the URLs behave exactly like they will on GitHub):

```bash
cd Betty-s-Bakery
python3 -m http.server 8000
# then visit http://localhost:8000
```

---

## Putting it on GitHub

The repository is already initialised with the full history. You just need to create
the empty repo on GitHub and point this folder at it.

### 1. Create the repository

Go to <https://github.com/new> and:

- **Name:** `Betty-s-Bakery`
- **Visibility:** Public — GitHub Pages needs a public repo on a free account
- **Do not** tick "Add a README", ".gitignore" or a licence. The repo must be empty.
- Click **Create repository**

### 2. Push this folder

```bash
cd Betty-s-Bakery
git remote add origin https://github.com/grizzzbo-netizen/Betty-s-Bakery.git
git push -u origin main
```

If you'd rather not use the terminal, install
[GitHub Desktop](https://desktop.github.com), choose **Add → Add existing repository**,
pick this folder, then **Publish repository**.

### 3. Turn on GitHub Pages

In the repository on GitHub:

1. Go to **Settings → Pages**
2. Under **Build and deployment → Source**, choose **Deploy from a branch**
3. Set **Branch** to `main` and **Folder** to `/ (root)`, then click **Save**

That is the whole setup. Every push to `main` republishes the site automatically —
there is no build step to run, because the site is already plain HTML.

The `.nojekyll` file in the repository tells GitHub Pages to skip Jekyll, so the
files are served exactly as they sit in the repo.

The site is live at:

```
https://grizzzbo-netizen.github.io/Betty-s-Bakery/
```

The first publish takes a minute or two. You can watch it under the repository's
**Actions** tab (the "pages build and deployment" workflow) or just reload the URL.

### Optional: a custom address

If you own a domain, add a file called `CNAME` at the root of the repo containing
just the domain (for example `recipes.theworkmanfamily.com`), then point a `CNAME`
DNS record at `YOUR-USERNAME.github.io`. GitHub will handle the certificate.

---

## Adding or correcting a recipe

The recipes come from the Google Doc *"Betty's Bakery – Family Cookbook"*, which uses
a two-column table: the scanned card on the left, the transcription on the right.

1. Edit the Google Doc. Add a row, or fix a typo in an existing one.
2. Re-export the doc as HTML and drop it in `tools/` as
   `Betty's Bakery – Family Cookbook`.
3. Rebuild:

   ```bash
   python3 tools/extract.py    # pulls recipes + card images out of the HTML
   python3 tools/build.py      # regenerates every page
   ```

4. Commit and push:

   ```bash
   git add -A
   git commit -m "Add Grandma's orange rolls"
   git push
   ```

The site updates itself within a minute.

> **Note:** `tools/photos/` holds the full-resolution card scans and is git-ignored
> to keep the repository small. The web-optimised copies in `assets/photos/` are the
> ones that get published.

---

## Rebuilding from scratch

```bash
# 1. extract recipes and card images from the exported Google Doc
python3 tools/extract.py

# 2. generate the site
python3 tools/build.py
```

`tools/build.py` needs [Pillow](https://python-pillow.org/) to optimise the photos
(`pip install Pillow`). Everything else is the Python standard library.

Personal details — the family name, the tagline, the year — live in the `SITE`
dictionary at the top of `tools/build.py`.

---

## A note on privacy

The repository and the site are **public**: anyone with the link can read the
recipes. That's the trade-off for free hosting. If you'd rather keep the collection
in the family, you have two options:

- Make the repository **private** and upgrade to GitHub Pro, which allows Pages on
  private repos; or
- Keep the repo public but move the card photographs somewhere private and link to
  them instead.

The recipes themselves are typed text; the photographs are the only part that shows
handwriting and the backs of the cards.

---

## Credits

Recipes and cards: **Betty Workman**, and everyone who wrote them down for her.
Site built for the Workman family, 2026.
