import re, base64, json, os, shutil
from bs4 import BeautifulSoup

SRC = "/home/user/google_drive/Betty's Bakery \u2013 Family Cookbook"
html = open(SRC, encoding='utf-8', errors='replace').read()
soup = BeautifulSoup(html, 'html.parser')

IMGDIR = "/home/user/build/assets/photos"
if os.path.isdir(IMGDIR):
    shutil.rmtree(IMGDIR)
os.makedirs(IMGDIR, exist_ok=True)

def clean(s):
    s = s.replace('\xa0', ' ')
    s = re.sub(r'[ \t]+', ' ', s)
    return s.strip()

rows = soup.find_all('tr')
recipes = []
img_counter = 0
skipped = []

for tr in rows:
    cells = tr.find_all('td')
    if len(cells) < 2:
        skipped.append(('cells<2', clean(tr.get_text(' ', strip=True))[:80]))
        continue
    photo_cell, text_cell = cells[0], cells[1]
    tfirst = clean(text_cell.get_text(" ", strip=True))
    if tfirst.lower().startswith('transcribed recipe'):
        continue

    file_id = None
    a = photo_cell.find('a', href=True)
    if a:
        m = re.search(r'drive\.google\.com/file/d/([A-Za-z0-9_-]+)', a['href'])
        if m:
            file_id = m.group(1)

    imgfile = None
    for img in photo_cell.find_all('img'):
        src = img.get('src', '')
        if src.startswith('data:image/'):
            m = re.match(r'data:image/([a-z]+);base64,(.*)', src, re.S)
            if m:
                data = base64.b64decode(m.group(2))
                img_counter += 1
                imgfile = "recipe-%03d.jpg" % img_counter
                open(os.path.join(IMGDIR, imgfile), 'wb').write(data)
            break

    paras = []
    for p in text_cell.find_all('p'):
        t = clean(p.get_text(" ", strip=True))
        if t:
            paras.append(t)
    if not paras:
        skipped.append(('no text', clean(text_cell.get_text(' ', strip=True))[:80]))
        continue

    title = paras[0]
    body = paras[1:]

    ingredients, steps, notes = [], [], []
    mode = None
    combined = False
    for p in body:
        m = re.match(r'^(ingredients(?:\s*&\s*directions)?|directions)\s*:?\s*(.*)$', p, re.I)
        if m:
            label = m.group(1).lower()
            rest = m.group(2).strip()
            combined = 'directions' in label
            mode = 'ingredients'
            if rest:
                ingredients.append(rest)
            continue
        if mode == 'ingredients':
            if p.startswith('*') or '* ' in p:
                parts = [x.strip() for x in re.split(r'\*\s*', p) if x.strip()]
                ingredients.extend(parts)
            else:
                ingredients.append(p)
        elif mode == 'directions':
            steps.append(p)
        else:
            notes.append(p)

    # "Ingredients & Directions" style: the items ARE the method
    if combined and not steps:
        steps = ingredients
        ingredients = []

    # pull yield / attribution out of the title
    yield_txt = None
    attribution = None
    m = re.search(r'\((?:Makes|Serves)[^)]*\)', title)
    if m:
        yield_txt = m.group(0).strip('()')
        title = (title[:m.start()] + title[m.end():]).strip()
    for pat in [r'\((?:from|Recipe from the kitchen of)\s+([^)]+)\)', r'\(([^)]*(?:Workman|Duke|Kay|W\.|Crocker|Flurer|Kickins|Madsen)[^)]*)\)']:
        m = re.search(pat, title)
        if m:
            attribution = m.group(1).strip()
            title = (title[:m.start()] + title[m.end():]).strip()
            break

    recipes.append({
        "title": title.strip(),
        "yield": yield_txt,
        "attribution": attribution,
        "notes": notes,
        "ingredients": ingredients,
        "steps": steps,
        "photo_file_id": file_id,
        "image": imgfile,
    })

print("recipes:", len(recipes))
print("images:", img_counter)
print("skipped:", skipped)
json.dump(recipes, open('/home/user/build/recipes_raw.json', 'w'), indent=1, ensure_ascii=False)

# integrity checks
print("\nno transcription:", sum(1 for r in recipes if not r['ingredients'] and not r['steps']))
print("no steps:", sum(1 for r in recipes if not r['steps']))
print("no ingredients:", sum(1 for r in recipes if not r['ingredients']))
print("no image:", sum(1 for r in recipes if not r['image']))
print("no drive link:", sum(1 for r in recipes if not r['photo_file_id']))
print("\ntotal photo bytes:", sum(os.path.getsize(os.path.join(IMGDIR,f)) for f in os.listdir(IMGDIR)))
print("\n=== last 10 ===")
for r in recipes[-10:]:
    print("-", r['title'], "| ing", len(r['ingredients']), "| steps", len(r['steps']), "|", r['image'])
print("\n=== duplicates ===")
from collections import Counter
c = Counter(r['title'].lower() for r in recipes)
print([k for k, v in c.items() if v > 1])
