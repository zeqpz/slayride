"""The Christmas Bong's parts (owner, 2026-12-22: a full-column glass with a round belly, a very big number and Christmas
lights wound round it; look: docs/rework/concepts/bong.webp).

  <venv python> tools/slayride/fx/bong_parts.py      (raw art: art/slayride/jobs/e1_bong.json, e2_bong_parts.json, e3_smoke.json)
-> frontend/assets/fx/bong.webp/.json, bongsmoke.webp/.json

The glass is keyed as real see-through glass (keying.glass) and cut in three: the lip, a run of straight tube that the
page repeats to any height, and the belly on its foot. The wire is one turn of a helix, front half and back half, swept
along the drawn cord, so turns stacked a pitch apart join up. TUBE is the tube's outer width in every measure."""
import os, sys
import cv2
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import keying as K
from atlas import pack, ROOT

RAW = os.path.join(ROOT, "art", "slayride", "raw")
raw = lambda n: Image.open(os.path.join(RAW, n + ".png"))
TUBE = 240                                   # px of the tube in the atlas (it shows at 105 px at 1600x900, 210 at 2x)
S = TUBE / 460                               # the raw glass's tube is 460 px wide
CX, X0, Y0, X1, Y1 = 768, 335, 130, 1197, 2620   # raw: the axis, and the glass's box
TOP, BASE = 520, 1610                        # raw y: the lip ends above TOP, the belly starts under BASE
FADE = 60                                    # raw px each piece runs into the next, cross-faded


def u8(a): return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def ramp(im, top=0, bot=0):
    """A piece whose ends fade over `top` / `bot` px, so two pieces drawn over each other with 'lighter' cross-fade."""
    a = np.asarray(im).astype(np.float32).copy(); h = a.shape[0]; y = np.arange(h) + .5
    k = np.ones(h)
    if top: k = np.minimum(k, np.clip(y / top, 0, 1))
    if bot: k = np.minimum(k, np.clip((h - y) / bot, 0, 1))
    a[..., 3] *= k[:, None]
    return u8(a)


def glass():
    g = K.glass(raw("e1_glass_a"))
    out = {}
    px = lambda y0, y1: K.fit(g.crop((X0, y0, X1, y1)), w=round((X1 - X0) * S))
    f = round(FADE * S)
    out["top"] = ramp(px(Y0, TOP + FADE), bot=f)
    out["base"] = ramp(px(BASE - FADE, Y1), top=f)
    # the run of tube: from under the lip's hatching to over the shoulder's; its two ends look alike, so it repeats (the page cross-fades the joins)
    out["tube"] = px(TOP, BASE)
    # what shows of the mouth's far side is behind everything in the tube: the ellipse of the opening
    a = np.asarray(g).copy()
    yy, xx = np.mgrid[:a.shape[0], :a.shape[1]]
    e = ((xx - 768) / 236) ** 2 + ((yy - 214) / 62) ** 2
    a[..., 3] = np.where((e < 1.0) & (yy < 236), a[..., 3], 0)
    out["mouth"] = K.fit(Image.fromarray(a, "RGBA").crop((X0, Y0, X1, 420)), w=round((X1 - X0) * S))
    return out


def sweep(cord, pts, shade, w):
    """The straight cord bent along a path: every pixel takes its place along (s) and across (d) the nearest path point."""
    P = np.asarray(pts, np.float32); seg = np.linalg.norm(np.diff(P, axis=0), axis=1); s = np.concatenate([[0], np.cumsum(seg)])
    x0, y0 = P.min(0) - w; x1, y1 = P.max(0) + w
    W, H = int(np.ceil(x1 - x0)), int(np.ceil(y1 - y0))
    yy, xx = np.mgrid[:H, :W].astype(np.float32); q = np.stack([xx.ravel() + x0, yy.ravel() + y0], 1)
    d, i = cKDTree(P).query(q)
    t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1)[:, None] + 1e-6
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    sd = ((q - P[i]) * n[i]).sum(1)
    c = np.asarray(cord).astype(np.float32); c[..., :3] *= c[..., 3:] / 255
    k = c.shape[0] / w                                   # the cord's own height covers w px
    mx = (s[i] * k) % (c.shape[1] - 2); my = sd * k + c.shape[0] / 2
    r = cv2.remap(c, mx.reshape(H, W).astype(np.float32), my.reshape(H, W).astype(np.float32), cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    far = (d > w).reshape(H, W); r[far] = 0
    r[..., :3] *= np.asarray(shade)[i].reshape(H, W, 1)
    r[..., :3] /= np.maximum(r[..., 3:], 1e-3) / 255
    return u8(r), (float(x0), float(y0))


def wires():
    cord = K.solid(raw("e1_lights_b").crop((0, 1290, 2720, 1450)))
    bb = cord.getchannel("A").point(lambda v: 255 if v > 60 else 0).getbbox(); cord = cord.crop((40, bb[1], 2680, bb[3]))
    c = np.asarray(cord).astype(np.float32); c[..., :3] = 255 * (c[..., :3] / 255) ** .74      # (lit by its own bulbs: a stop brighter)
    cord = u8(c)
    out, at = {}, {}
    SS = 2                                               # drawn at twice the size, then scaled down
    R, p, e, w = (TUBE / 2 + 5) * SS, TUBE * .46 * SS, 20 * SS, 23 * SS
    def turn(a0, a1, back):
        th = np.radians(np.linspace(a0, a1, 1400))
        x, y = R * np.sin(th), -p * th / (2 * np.pi) + e * np.cos(th)
        dark = .5 + .5 * np.clip(np.cos(th) * (-1 if back else 1) * 2.2, 0, 1)
        return np.stack([x, y], 1), dark * (.55 if back else 1)
    for name, a0, a1 in (("wf", -94, 94), ("wb", 86, 274)):
        pts, sh = turn(a0, a1, name == "wb")
        im, (ox, oy) = sweep(cord, pts, sh, w)
        out[name] = K.fit(im, w=round(im.width / SS)); at[name] = [ox / SS, oy / SS]
    # once round the belly: a loop a little wider than the glass, its front half sagging
    Rb, eb = (424 * S + 7) * SS, 58 * SS
    for name, a0, a1 in (("bf", -96, 96), ("bb", 84, 276)):
        th = np.radians(np.linspace(a0, a1, 1600)); back = name == "bb"
        pts = np.stack([Rb * np.sin(th), eb * np.cos(th) - (0 if back else 10 * SS * np.cos(th * 3) * (np.abs(th) < 1.6))], 1)
        sh = (.5 + .5 * np.clip(np.cos(th) * (-1 if back else 1) * 2.2, 0, 1)) * (.55 if back else 1)
        im, (ox, oy) = sweep(cord, pts, sh, w * 1.06)
        out[name] = K.fit(im, w=round(im.width / SS)); at[name] = [ox / SS, oy / SS]
    return out, dict(at=at, pitch=p / SS, tilt=e / SS, rb=Rb / SS, eb=eb / SS)


COL = ["r", "g", "y", "b", "w"]
GLOW = {"r": (255, 52, 40), "g": (70, 255, 90), "y": (255, 186, 40), "b": (60, 140, 255), "w": (255, 236, 200)}


def bulbs():
    ps = [c for c, b in K.parts(K.solid(raw("e1_lights_b"))) if b[3] > 400]
    out = {}
    for i, c in enumerate(COL):
        for k, n in ((i, "on"), (i + 5, "off")):
            out[f"{n}_{c}"] = K.fit(ps[k], h=112)
        # the light it throws: a soft halo of its own colour, one falloff, dithered so it never bands
        n = 128; yy, xx = np.mgrid[:n, :n]; r = np.hypot(xx - n / 2 + .5, yy - n / 2 + .5) / (n / 2)
        a = np.clip(1 - r, 0, 1) ** 2.1 * 200 + (np.random.default_rng(i).random((n, n)) - .5) * 1.6
        out[f"halo_{c}"] = u8(np.dstack([np.full((n, n), v) for v in GLOW[c]] + [np.where(r < 1, a, 0)]))
    return out


def bowls():
    """The three states sit on the cold one's box (the drawings are the same size and angle; the flare is taller)."""
    s = K.solid(raw("e1_bowl_a")); out = {}
    for n, x in (("cold", 276), ("lit", 1101), ("flare", 1920)):
        b = s.crop((x - 40, 60, x + 640, 1420))
        out["bowl_" + n] = K.fit(b, w=round(680 * .66 * TUBE / 500))     # the funnel (500 raw px) is .66 of the tube
    return out


def water():
    im = raw("e2_water_a"); so = K.solid(im); out = {}
    w = im.convert("RGBA").crop((112, 330, 1214, 1282))
    out["water"] = K.fit(w, w=round(800 * S))
    ps = K.parts(so)
    srf = next(c for c, b in ps if b[2] > 1200); out["surface"] = K.fit(srf, w=round(790 * S))
    row = sorted([(b[0], c, b) for c, b in ps if b[1] > 900 and b[0] < 2300], key=lambda t: t[0])
    for i, (_, c, b) in enumerate(row[1:6]): out[f"bub{i}"] = K.fit(c, h=[13, 18, 23, 29, 38][i])
    x = so.crop((2310, 900, 2620, 1230)); out["pop"] = K.fit(x, h=54)
    return out


def numbers():
    ps = [c for c, b in K.parts(K.solid(raw("e2_num_a"))) if b[3] > 200]
    out = {}
    for n, c in zip("x0123456789", ps): out["n" + n] = K.fit(c, h=round(150 * c.height / 519))
    out["nmax"] = K.fit(K.solid(raw("e2_max_a")), w=420)
    bb = out["nmax"].getchannel("A").getbbox(); out["nmax"] = out["nmax"].crop(bb)
    return out


def snow():
    s = K.solid(raw("e2_snowlip_a")).crop((110, 300, 2580, 1260))
    return {"snow": K.fit(s, w=round(TUBE * 1.40))}


def grey(im):
    """Smoke has no pink in it: whatever the key left in the thin wisps goes to the smoke's own warm grey."""
    a = np.asarray(im).astype(np.float32).copy(); sp = np.clip(np.minimum(a[..., 0], a[..., 2]) - a[..., 1] - 10, 0, None)
    a[..., 0] -= sp; a[..., 2] -= sp
    return u8(a)


def smoke():
    """The climbing column: a run of the drawn smoke whose two ends match, cross-faded into a loop; its head and the
    puff out of the lip and the ring round the number are drawn flipbooks."""
    im = K.solid(raw("e3_column_a"), holes=False); a = np.asarray(im).astype(np.float32); a[..., :3] *= a[..., 3:] / 255
    small = cv2.resize(a, None, fx=.125, fy=.125, interpolation=cv2.INTER_AREA); n = 9
    best = min((np.abs(small[y0:y0 + n] - small[y0 + L:y0 + L + n]).mean(), y0, L)
               for y0 in range(4, small.shape[0] - 120 - n, 1) for L in range(110, small.shape[0] - y0 - n - 2, 1))
    y0, L, f = best[1] * 8, best[2] * 8, n * 8
    loop = a[y0:y0 + L].copy(); t = np.linspace(0, 1, f)[:, None, None]
    loop[:f] = loop[:f] * t + a[y0 + L:y0 + L + f] * (1 - t)
    print("smoke loop", best, "of", small.shape)
    loop[..., :3] /= np.maximum(loop[..., 3:], 1e-3) / 255
    x = np.where(loop[..., 3].max(0) > 20)[0]; c = u8(loop[:, x[0]:x[-1] + 1])
    out = {"col": K.fit(c, w=round(TUBE * .80))}
    sh = K.solid(raw("e3_puffsheet_a"), holes=False)
    for i in range(8):
        cell = sh.crop((i % 4 * 680, i // 4 * 765, i % 4 * 680 + 680, i // 4 * 765 + 765)); out[f"puff{i}"] = grey(K.fit(cell, w=330))
    rg = K.solid(raw("e3_ringsheet_a"), holes=False)
    for i in range(6):
        cell = rg.crop((i % 3 * 906, i // 3 * 765, i % 3 * 906 + 906, i // 3 * 765 + 765)); out[f"ring{i}"] = grey(K.fit(cell, w=380))
    return out


if __name__ == "__main__":
    w, wm = wires()
    parts = {**glass(), **w, **bulbs(), **bowls(), **water(), **snow(), **numbers()}
    pack("bong", parts, 1024, dict(tube=TUBE, wire=wm, axis=(CX - X0) * S, fade=round(FADE * S), rawS=S))
    pack("bongsmoke", smoke(), 1024)
