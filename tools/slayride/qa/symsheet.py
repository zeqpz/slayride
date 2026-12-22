"""Every clip of the symbols, as packed (frontend/assets/sym/d16), on contact sheets: one row a clip, every Nth frame.
  symsheet.py OUT_PREFIX [--ids H1,H2] [--clips hit,burn] [--every 2] [--px 92] [--per 6]"""
import json, os, sys
from PIL import Image, ImageDraw
A = sys.argv[1:]
def opt(k, d):
    if k not in A: return d
    i = A.index(k); A.pop(i); return A.pop(i)
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "frontend", "assets", "sym"); M = json.load(open(os.path.join(R, "manifest.json")))["symbols"]
ids = opt("--ids", ",".join(M)).split(","); clips = opt("--clips", "land,idle,hit,burn").split(","); ev = int(opt("--every", 2)); px = int(opt("--px", 92)); per = int(opt("--per", 6)); D = opt("--d", "d16")
for p in range(0, len(ids), per):
    rows = []
    for s in ids[p:p + per]:
        for c in clips:
            q = M[s]["sheets"][D].get(c)
            if not q: continue
            im = Image.open(os.path.join(R, D, f"{s}_{c}.webp")).convert("RGBA"); n = M[s]["clips"][c]["frames"]
            rows.append((f"{s} {c}", [im.crop((i % q["cols"] * q["w"], i // q["cols"] * q["h"], i % q["cols"] * q["w"] + q["w"], i // q["cols"] * q["h"] + q["h"])).resize((px, px), Image.LANCZOS) for i in range(0, n, ev)]))
    W = 60 + max(len(r[1]) for r in rows) * px; S = Image.new("RGB", (W, len(rows) * (px + 2)), (26, 34, 66)); d = ImageDraw.Draw(S)
    for y, (t, fs) in enumerate(rows):
        d.text((3, y * (px + 2) + 4), t.replace(" ", "\n"), fill=(255, 230, 90))
        for x, f in enumerate(fs): S.paste(f, (60 + x * px, y * (px + 2)), f)
    S.save(f"{A[0]}_{p // per}.jpg", quality=88); print(S.size)
