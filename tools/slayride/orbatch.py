"""Run a list of orgen jobs side by side, with a spending cap, and lay the results on one contact sheet to choose from.

  SLOT_ART_KEY_FILE=<file with the key>  python tools/slayride/orbatch.py JOBS.json [--takes 2] [--cap 25] [--par 4] [--sheet OUT.jpg]

JOBS.json: a list of orgen jobs ({"name","prompt","aspect_ratio","refs","model","background","resolution"}), or {"common": {...},
"jobs": [...]} where common is merged into each. --takes N makes N of each (name, name.v2 ...): never ship the first take
unseen. --cap: stop before this key's logged spend since 2026-12-22 passes that many dollars. The key is never printed."""
import json, os, sys, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orgen
A = sys.argv[1:]
def opt(k, d):
    if k not in A: return d
    i = A.index(k); A.pop(i); return A.pop(i)
takes, cap, par, sheet = int(opt('--takes', 1)), float(opt('--cap', 25)), int(opt('--par', 4)), opt('--sheet', '')
def spent():
    t = 0
    if not os.path.exists(orgen.SPEND): return 0
    for l in open(orgen.SPEND, encoding='utf-8'):
        try: r = json.loads(l)
        except ValueError: continue
        if (r.get('t') or '') >= '2026-12-22': t += r.get('cost') or 0
    return t
J = json.load(open(A[0], encoding='utf-8-sig'))
com = J.get('common', {}) if isinstance(J, dict) else {}
jobs = [dict(com, **j) for j in (J['jobs'] if isinstance(J, dict) else J)]
for j in jobs:
    if com.get('style') : j['prompt'] = j['prompt'] + '\n\n' + com['style']
    j.pop('style', None)
jobs = [dict(j, name=j["name"] + (f"_{chr(97 + k)}" if takes > 1 else "")) for j in jobs for k in range(takes)]   # (own names: takes run side by side)
def go(j):
    if spent() >= cap: return dict(name=j['name'], error=f'cap ${cap} reached')
    return orgen.generate(j)
with cf.ThreadPoolExecutor(par) as ex: res = list(ex.map(go, jobs))
for r in res: print(r['name'], r.get('file') or r.get('error', '')[:300], r.get('size', ''), r.get('cost', ''))
print(f'spent since 2026-12-22: ${spent():.2f} of ${cap:.0f}')
if sheet:
    from PIL import Image, ImageDraw
    ok = [r for r in res if r.get('file')]
    if ok:
        c = 2 if len(ok) <= 4 else 3; w = 1900 // c; ims = []
        for r in ok:
            im = Image.open(os.path.join(orgen.ROOT, r['file'])).convert('RGBA'); bg = Image.new('RGBA', im.size, (90, 90, 100, 255)); bg.alpha_composite(im)
            im = bg.convert('RGB'); im.thumbnail((w - 6, 900)); ims.append((os.path.basename(r['file']), im))
        rows = [ims[i:i + c] for i in range(0, len(ims), c)]; H = sum(max(i.height for _, i in r) + 20 for r in rows)
        S = Image.new('RGB', (1900, H), (18, 18, 22)); d = ImageDraw.Draw(S); y = 0
        for r in rows:
            for k, (n, i) in enumerate(r): S.paste(i, (k * w, y + 18)); d.text((k * w + 4, y + 4), n, fill=(255, 230, 90))
            y += max(i.height for _, i in r) + 20
        S.save(sheet, quality=88); print('sheet', sheet)
