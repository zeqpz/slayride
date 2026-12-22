"""coin.py's two faces out of Santa's coin sheet (art/slayride/raw/sack_coin.png: 'faces'), then its frames into the atlas (default)."""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import keying as K
from atlas import pack, ROOT
W = os.path.join(ROOT, "art", "work", "coin")
if "faces" in sys.argv:
    os.makedirs(W, exist_ok=True); im = Image.open(os.path.join(ROOT, "art", "slayride", "raw", "sack_coin.png")).convert("RGBA"); ps = [p for p in K.parts(im, join=5) if p[1][3] > im.height * .1]; print(im.size, [tuple(int(v) for v in p[1]) for p in ps])
    wide = sorted(ps, key=lambda p: -p[1][2] / p[1][3])[:2]; wide.sort(key=lambda p: (p[1][1] // 200, p[1][0]))
    for t, (c, b) in zip("ab", wide):
        q = K.defringe(c).convert("RGBA"); k = np.asarray(q).copy(); s = Image.new("RGB", q.size, (222, 150, 40)); s.paste(q, (0, 0), q); s.resize((512, 512), Image.LANCZOS).save(os.path.join(W, f"face_{t}.png"))
def inked(im, px=5):
    """An even ink line round the drawing, as the game's cut-outs have."""
    import cv2
    a = np.asarray(im).astype(np.float32) / 255; a[..., :3] = np.clip(a[..., :3] ** .72 * np.array([1.10, 1.08, .92]), 0, 1)      # (polished: they are read at 60 px against a night sky)
    al = a[..., 3]; g = cv2.GaussianBlur(cv2.dilate(al, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * px + 1,) * 2)), (0, 0), .9); A = al + g * (1 - al)
    rgb = (a[..., :3] * al[..., None] + np.array([.05, .03, .03]) * (g * (1 - al))[..., None]) / np.maximum(A, 1e-3)[..., None]
    return Image.fromarray((np.dstack([rgb, A]).clip(0, 1) * 255).astype(np.uint8), "RGBA")


if "faces" not in sys.argv: pack("coin", {f"c{i}": K.fit(inked(Image.open(os.path.join(W, f"{i:04d}.png")).convert("RGBA")), w=128) for i in range(24)}, 1024)
