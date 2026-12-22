"""All 18 symbols on every world's cells: a sheet to look at, and how far each symbol stands off its cell.

  python tools/slayride/qa/cells_contrast.py OUT.jpg

For each pair: the difference in CIE Lab between the ring just inside the symbol's outline (its ink left out) and the cell's
middle. Under 18 is flagged; the drawn ink line round every symbol comes on top of it."""
import glob, os, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
A = os.path.join(ROOT, "frontend", "assets")
SYM = ["H1", "H2", "H3", "H4", "L1", "L2", "L3", "L4", "L5", "ZP", "ST", "GT", "GP", "FDG", "FDA", "FDR", "BS", "DS"]
SYM = [s for s in SYM if os.path.exists(os.path.join(A, "flat", s + ".webp"))]
W = ("base", "snowed", "naughty", "stash", "nog"); cw, ch = 100, 90
S = Image.new("RGB", (len(SYM) * cw + 80, len(W) * ch + 20), (12, 12, 16)); d = ImageDraw.Draw(S)
lab = lambda a: cv2.cvtColor((a / 255).astype(np.float32), cv2.COLOR_RGB2LAB)
low = []
for r, w in enumerate(W):
    T = Image.open(os.path.join(A, "world", w, "tiles_wide.webp")).convert("RGBA")
    d.text((4, 20 + r * ch + 36), w, fill=(255, 255, 255)); row = []
    for i, s in enumerate(SYM):
        n = (i * 2 + r) % 6; t = T.crop((n % 3 * 300, n // 3 * 268, n % 3 * 300 + 300, n // 3 * 268 + 268)).resize((cw - 4, ch - 4), Image.LANCZOS)
        im = Image.open(os.path.join(A, "flat", s + ".webp")).convert("RGBA"); im = im.crop(im.getbbox()); k = min((cw - 12) / im.width, (ch - 12) / im.height); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        c = t.copy(); c.alpha_composite(im, ((cw - 4 - im.width) // 2, (ch - 4 - im.height) // 2)); bg = Image.new("RGBA", c.size, (12, 12, 16, 255)); bg.alpha_composite(c); S.paste(bg.convert("RGB"), (80 + i * cw, 20 + r * ch))
        if not r: d.text((84 + i * cw, 4), s, fill=(255, 230, 90))
        a = np.asarray(im).astype(np.float32); m = (a[..., 3] > 200).astype(np.uint8)
        ring = (cv2.erode(m, np.ones((5, 5), np.uint8)) > 0) & (cv2.erode(m, np.ones((15, 15), np.uint8)) == 0)
        p = a[..., :3][ring]; p = p[p.mean(-1) > 60]
        mid = np.asarray(t.convert("RGB")).astype(np.float32)[20:-20, 22:-22].reshape(-1, 3)
        e = float(np.linalg.norm(np.median(lab(p[None])[0], 0) - np.median(lab(mid[None])[0], 0))); row.append(round(e))
        if e < 18: low.append((w, s, round(e)))
    print(f"{w:8}", " ".join(f"{s}:{v}" for s, v in zip(SYM, row)))
print("under 18:", low or "none"); S.save(sys.argv[1], quality=92)
