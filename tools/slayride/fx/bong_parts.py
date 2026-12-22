"""The Christmas Bong's cut parts, off the owner's simplified drawing (docs/rework/concepts/bong_simple.webp; full size
art/slayride/raw/bsg_bong_b.png) and its lettering (art/slayride/jobs/e6_simple_num.json) -> frontend/assets/fx/bong.webp/.json

The flat things that move or change length - the glass, the water, the wire, the bulbs - are drawn by the page itself in the
same flat colours and even ink (frontend/effects.js); what is a drawing of its own is cut here: the snow cap, the bowl
(burning and cold) and the numbers. One atlas px is 1/240 of the tube's width."""
import os, sys
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import keying as K
from atlas import pack, ROOT
raw = lambda n: Image.open(os.path.join(ROOT, "art", "slayride", "raw", n + ".png")).convert("RGB")
S, AX = 240 / 272, 424                       # the drawing's tube is 272 px wide, round x 424


def shape(rgb, inside, grow=9):
    """A flat drawing off its picture: its coloured insides plus the ink that borders them, on nothing."""
    ink = rgb.astype(int).max(-1) < 74
    near = cv2.dilate(inside.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1,) * 2)) > 0
    m = ndi.binary_fill_holes(ndi.binary_opening(inside | (ink & near), iterations=2))
    lab, n = ndi.label(m); m = lab == (1 + np.argmax(ndi.sum(m, lab, range(1, n + 1)))) if n else m
    a = np.clip(cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.1) * 2.2 - .6, 0, 1)
    c = rgb.copy(); c[~(inside | m)] = 0; c[(a < 1) & ~inside] = 0
    return Image.fromarray(np.dstack([c, a * 255]).astype(np.uint8), "RGBA")


def poly(shape_, pts): m = np.zeros(shape_, np.uint8); cv2.fillPoly(m, [np.array(pts, np.int32)], 1); return m > 0


def snow(im):
    x0, y0, x1, y1 = 205, 12, 645, 205; c = np.asarray(im.crop((x0, y0, x1, y1))).copy(); q = c.astype(int)
    inside = (q.min(-1) > 175) & (q[..., 2] >= q[..., 1] - 4)                         # white and lilac: the mint has less blue than green
    inside = ndi.binary_opening(inside, iterations=1); lab, n = ndi.label(inside); sz = ndi.sum(inside, lab, range(1, n + 1)); inside = lab == 1 + np.argmax(sz)
    return shape(c, ndi.binary_fill_holes(inside)), (x0, y0)


def bowl(im):
    x0, y0, x1, y1 = 325, 860, 550, 1320; c = np.asarray(im.crop((x0, y0, x1, y1))).copy(); q = c.astype(int); r, g, b = q[..., 0], q[..., 1], q[..., 2]
    zone = poly(c.shape[:2], [(8, 20), (150, 0), (222, 70), (215, 150), (160, 235), (150, 262), (112, 345), (112, 378), (30, 378), (52, 262), (30, 235), (2, 130)])
    mint = (g - r > 9) & (abs(g - b) < 26) & (g > 90); blue = (b > 120) & (r < 170) & (b - r > 40)
    ink = q.max(-1) < 74; inside = zone & ~mint & ~blue & ~ink
    inside = ndi.binary_opening(inside, iterations=1); out = shape(c, inside)
    a = np.asarray(out).copy(); a[372:, :, 3] = 0
    # the stem's end is behind the wire in the drawing: its own shades run on to a round tip
    h = a.shape[0]; big = np.zeros((h, a.shape[1], 4), np.uint8); big[:372] = a[:372]
    src = a[330:352]; slant = (np.where(a[350, :, 3] > 99)[0].min() - np.where(a[300, :, 3] > 99)[0].min()) / 50
    for y in range(352, 432):
        row = np.roll(src[(y - 352) % 6 + 8], int(round(slant * (y - 330 - (y - 352) % 6 - 8))), 0)
        big[y] = row
    ys = np.arange(h)[:, None]; xs = np.arange(a.shape[1])[None]; last = np.where(big[410, :, 3] > 99)[0]; cx, w = last.mean(), (last.max() - last.min()) / 2
    tip = (ys > 404) & (((xs - cx) / w) ** 2 + ((ys - 404) / (w * .62)) ** 2 > 1); big[tip] = 0
    edge = (ys > 398) & (big[..., 3] > 99) & ~ndi.binary_erosion(big[..., 3] > 99, iterations=7); big[edge, :3] = 0
    big[..., 3] = np.clip(cv2.GaussianBlur((big[..., 3] > 128).astype(np.float32), (0, 0), 1.0) * 2 - .5, 0, 1) * 255
    lit = Image.fromarray(big, "RGBA")
    f = big.astype(np.float32); rr, gg, bb = f[..., 0], f[..., 1], f[..., 2]                # the ember, gone out: the herb's own greens
    hot = (rr > 150) & (rr - bb > 90) & (rr >= gg); f[hot, :3] = np.where((gg[hot] > 150)[:, None], (128, 142, 40), np.where((rr[hot] > 225)[:, None], (104, 122, 26), (66, 82, 14)))
    cold = f.copy(); med = cv2.medianBlur(cold[..., :3].astype(np.uint8), 5); zone2 = ndi.binary_dilation(hot, iterations=3); cold[zone2, :3] = med[zone2]
    return lit, Image.fromarray(np.clip(cold, 0, 255).astype(np.uint8), "RGBA"), (x0, y0)


def numbers():
    s = K.solid(raw("e6_num")); ps = K.parts(s, join=5); big = [p for p in ps if p[1][3] > 200]; out = {}
    assert len(big) in (12, 14), len(big)
    H = 380
    for n, (c, b) in zip("x0123456789", big[:11]): out["n" + n] = K.fit(c, h=round(150 * b[3] / H))
    last = big[11:]; x0 = min(b[0] for _, b in last); y0 = min(b[1] for _, b in last); x1 = max(b[0] + b[2] for _, b in last); y1 = max(b[1] + b[3] for _, b in last)
    out["nmax"] = K.fit(s.crop((x0, y0, x1, y1)), w=400)
    return out


if __name__ == "__main__":
    im = raw("bsg_bong_b"); P = {}
    s, _ = snow(im); P["snow"] = K.fit(s, w=round(s.width * S))
    lit, cold, _ = bowl(im); P["bowl_lit"] = K.fit(lit, w=round(lit.width * S)); P["bowl_cold"] = K.fit(cold, w=round(cold.width * S))
    P.update(numbers())
    pack("bong", P, 1024)
