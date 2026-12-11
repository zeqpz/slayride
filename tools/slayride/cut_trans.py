"""Cut the drawn transition art (art/slayride/jobs/b9_transitions.json -> art/slayride/raw/tr_*.png) into
frontend/assets/trans/. Run from the repo root: .venv/Scripts/python.exe tools/slayride/cut_trans.py
The gust gets its see-through gaps plugged with its own snow (blurred, premultiplied) across its middle, so the
wall fully covers the screen while a scene changes behind it; the frost frame and burn are cropped to their art."""
import os, numpy as np
from PIL import Image, ImageFilter
R = "art/slayride/raw/"; O = "frontend/assets/trans/"
def save(im, name, q=82):
    im.save(O + name, "WEBP", quality=q, method=6, alpha_quality=90)
    print(name, im.size, os.path.getsize(O + name) // 1024, "KB")
def bbox(im, t=12):
    return im.getchannel("A").point(lambda v: 255 if v > t else 0).getbbox()
def blur(arr, sig):   # float 0..1 HxW -> blurred, through 8-bit PIL
    return np.asarray(Image.fromarray((arr * 255 + .5).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(sig))).astype(np.float32) / 255

# gust: plug the see-through gaps in its middle with its own snow, blurred out (premultiplied), so the middle covers
g = Image.open(R + "tr_gust.png").convert("RGBA")
a = np.asarray(g).astype(np.float32) / 255
al = a[..., 3]; pm = a[..., :3] * al[..., None]
sig = 22
bpm = np.stack([blur(pm[..., c], sig) for c in range(3)], -1); bal = blur(al, sig)
snow = np.array([.89, .89, .96], np.float32)
k = np.clip(bal * 3, 0, 1)[..., None]
fill = np.where(bal[..., None] > .05, bpm / np.maximum(bal[..., None], 1e-4), snow)
fill = (fill * k + snow * (1 - k)).clip(0, 1)
W = g.size[0]; x = np.arange(W) / W
m = np.clip(np.minimum((x - .13) / .09, (.87 - x) / .09), 0, 1).astype(np.float32)[None, :]
m = np.broadcast_to(m, al.shape)
out_a = al + m * (1 - al)
out_rgb = (pm + fill * (m * (1 - al))[..., None]) / np.maximum(out_a, 1e-4)[..., None]
gi = Image.fromarray((np.concatenate([out_rgb, out_a[..., None]], -1).clip(0, 1) * 255 + .5).astype(np.uint8), "RGBA")
cov = (np.asarray(gi)[..., 3] > 250).mean(0)
print("gust opaque share over its middle 20-80%:", round(float(cov[int(W*.2):int(W*.8)].min()), 3))
save(gi.resize((1650, 550), Image.LANCZOS), "gust.webp", 72)

f = Image.open(R + "tr_frost.png").convert("RGBA"); f = f.crop(bbox(f, 40)); save(f.resize((1440, 810), Image.LANCZOS), "frost.webp", 70)
save(Image.open(R + "tr_crack.png").convert("RGBA").resize((1440, 810), Image.LANCZOS), "crack.webp", 70)
save(Image.open(R + "tr_wrap.png").convert("RGB").resize((1440, 810), Image.LANCZOS), "wrap.webp", 72)
n = Image.open(R + "tr_naughty.png").convert("RGBA"); n = n.crop(bbox(n)); n = n.resize((round(n.size[0] * 1200 / n.size[1]), 1200), Image.LANCZOS)
save(n, "naughty.webp", 74); print("  naughty aspect", round(n.size[0] / n.size[1], 4))
b = Image.open(R + "tr_burn.png").convert("RGBA"); b = b.crop(bbox(b)); b = b.resize((640, round(b.size[1] * 640 / b.size[0])), Image.LANCZOS)
save(b, "burn.webp", 76)
A = np.asarray(b)[..., 3]; cy, cx = A.shape[0] / 2, A.shape[1] / 2
ys, xs = np.nonzero(A < 250); r = np.sqrt((ys - cy) ** 2 + (xs - cx) ** 2).min() / A.shape[1]
print("  burn solid radius / width", round(float(r), 3), "aspect", round(b.size[0] / b.size[1], 3))
c = Image.open(R + "tr_chain.png").convert("RGBA"); c = c.crop(bbox(c)); c = c.resize((36, round(c.size[1] * 36 / c.size[0])), Image.LANCZOS)
save(c, "chain.webp", 85)
