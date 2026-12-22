"""Every light on every world's board frame: where it is, how it looks switched off, and what it lights up round it.
(framelights.js draws them; run after install_world_frames.py.)

  python tools/slayride/world_lights.py [--debug DIR]

For each frame picture (the base one and assets/world/<w>/frame_<k>) it writes into the frame's json
  lights: [{k, x, y, w, c, off?, lit, r}]   (all fractions of the BASE frame's picture, so one canvas serves them all)
      k    bulb (glass, drawn lit) | bauble (glass that only glints) | flame (a candle: the flame is drawn live)
           | spark (a fuse's end) | eye (a skull's socket)
      off  [x, y, w, h, sx, sy, sw, sh]: its glass switched off, cut from the picture itself, drawn over it as it dims
      lit  [x, y, w, h, sx, sy, sw, sh]: the picture round it as THIS light alone would light it - the wood's, ice's or
           iron's own pixels in the light's colour, falling off from it, the ink still black. Drawn additively as strong as
           the light is: real light on real things, never a flat glow
and packs the off pieces into frame_<k>_off.webp and the lit ones (half size) into frame_<k>_lit.webp."""
import json, math, os, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_wood_frames import pack

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
A = os.path.join(ROOT, "frontend", "assets")
BASE_COL = [(255, 70, 50), (80, 255, 110), (255, 196, 70), (90, 155, 255), (255, 236, 205)]   # base bulbs: red green gold blue warm white
ICE, LAMP, FIRE, VIOLET = (120, 225, 255), (255, 170, 70), (255, 150, 60), (190, 90, 255)
# the wicks, sockets and fuse ends, marked by hand on the installed pictures: (kind, x, y, width) in px of a picture this wide
MARK = {
    ("naughty", "wide"): (1904, [("flame", 129, 66, 34), ("flame", 187, 14, 44), ("flame", 253, 60, 36), ("flame", 1640, 60, 36), ("flame", 1714, 16, 44), ("flame", 1772, 84, 32),
                                 ("flame", 160, 1140, 40), ("flame", 216, 1197, 32), ("flame", 1686, 1197, 32), ("flame", 1727, 1122, 40), ("flame", 1774, 1181, 32),
                                 ("eye", 149, 256, 46), ("eye", 1755, 256, 46)]),
    ("naughty", "sq"): (1567, [("flame", 132, 193, 34), ("flame", 190, 136, 44), ("flame", 256, 177, 36), ("flame", 1300, 177, 36), ("flame", 1374, 136, 44), ("flame", 1435, 200, 32),
                               ("flame", 162, 1293, 40), ("flame", 219, 1354, 32), ("flame", 1346, 1354, 32), ("flame", 1389, 1276, 40), ("flame", 1435, 1336, 32),
                               ("eye", 150, 380, 46), ("eye", 1419, 380, 46)]),
    ("nog", "wide"): (1981, [("spark", 160, 132, 40), ("spark", 1811, 128, 40)]),
    ("nog", "sq"): (1440, [("spark", 12, 226, 36), ("spark", 1430, 226, 36)]),
}
# the baubles' middles on the crate's garland, as fractions of the picture's width (both ways); baubles() finds each one's true circle
def _b(w, x0, top, ytop, rest): return [((x - x0) / w, y / w) for x, y in [(x, ytop) for x in top] + rest]
BAUBLES = {
    "wide": _b(630, 634, (706, 744, 783, 821, 861, 902, 943, 983, 1024, 1063, 1102, 1142, 1187), 116,
               [(734, 80), (1163, 79), (677, 141), (675, 188), (676, 229), (676, 339), (676, 417), (1220, 143), (1223, 188), (1221, 229), (1221, 339), (1221, 418),
                (733, 480), (769, 482), (838, 481), (873, 480), (908, 481), (945, 480), (983, 481), (1018, 481), (1053, 482), (1125, 481), (1166, 479)]),
    "sq": _b(630, 1268, (1348, 1386, 1423, 1460, 1498, 1537, 1577, 1614, 1653, 1690, 1727, 1766, 1811), 212,
             [(1378, 168), (1786, 167), (1315, 259), (1315, 337), (1312, 556), (1850, 258), (1848, 336), (1851, 555),
              (1372, 681), (1409, 684), (1477, 683), (1509, 680), (1544, 684), (1579, 685), (1616, 683), (1647, 682), (1683, 682), (1753, 684), (1791, 680)]),
}


def baubles(a, k):
    """Each marked ball's own circle (the best Hough circle within a third of a ball of the mark) and its glass's colour."""
    H, W = a.shape[:2]
    g = cv2.medianBlur(cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2GRAY), 5)
    hsv = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV)
    r0 = W / 1790 * (24 if k == "wide" else 30)
    out = []
    for mx, my in BAUBLES[k]:
        x, y, R = mx * W, my * W, int(r0 * 2)
        x0, y0 = int(max(0, x - R)), int(max(0, y - R))
        c = cv2.HoughCircles(g[y0:y0 + 2 * R, x0:x0 + 2 * R], cv2.HOUGH_GRADIENT, 1, 4, param1=120, param2=9, minRadius=int(r0 * .75), maxRadius=int(r0 * 1.2))
        r = r0
        for cx, cy, cr in (c[0][:6] if c is not None else []):
            if abs(cx + x0 - x) < r0 * .5 and abs(cy + y0 - y) < r0 * .5: x, y, r = cx + x0, cy + y0, cr; break
        p = hsv[int(y - r / 2):int(y + r / 2), int(x - r / 2):int(x + r / 2)].reshape(-1, 3).astype(int)
        h = np.median(p[p[:, 1] > 110][:, 0]) * 2
        out.append((float(x), float(y), float(r), 1 if 85 < h < 170 else 2 if 24 < h <= 85 else 0))
    return out


def run(w, k, dbg):
    base = json.load(open(os.path.join(A, f"frame_{k}.json")))
    BW, BH = base["frame_size"]
    if w == "base": stem, box = os.path.join(A, f"frame_{k}"), [0, 0, 1, 1]
    else:
        stem = os.path.join(A, "world", w, f"frame_{k}"); box = json.load(open(stem + ".json"))["box"]
    a = np.asarray(Image.open(stem + ".webp").convert("RGBA"))
    H, W = a.shape[:2]
    s = W / ((box[2] - box[0]) * BW)                       # this picture's px per base px
    X, Y = lambda fx: (fx - box[0]) * BW * s, lambda fy: (fy - box[1]) * BH * s
    fx, fy = lambda x: x / s / BW + box[0], lambda y: y / s / BH + box[1]
    L = []
    if w in ("base", "snowed", "nog"):
        for b in base["bulbs"]:
            L.append(dict(k="bulb", px=X(b[9]), py=Y(b[10]), pw=b[2] * BW * s, ph=b[3] * BH * s, c=BASE_COL[b[4]] if w == "base" else ICE if w == "snowed" else LAMP, i=b))
    if w == "stash":
        for x, y, r, c in baubles(a, k): L.append(dict(k="bauble", px=x, py=y, pw=2 * r, ph=2 * r, c=((255, 80, 60), (90, 255, 130), (255, 205, 90))[c], i=None))
    if (w, k) in MARK:
        mw, ms = MARK[(w, k)]
        for kind, x, y, ww in ms:
            q = W / mw
            L.append(dict(k=kind, px=x * q, py=y * q, pw=ww * q, ph=ww * q, c=FIRE if kind == "flame" else (255, 190, 90) if kind == "spark" else VIOLET, i=None))
    # round the ring, clockwise from the top left, as a chase runs
    cx, cy = X((base["opening"][0] + base["opening"][2]) / 2), Y((base["opening"][1] + base["opening"][3]) / 2)
    if w == "stash": L.sort(key=lambda q: (math.atan2((q["py"] - cy) / H, (q["px"] - cx) / W) + math.pi * .75) % (2 * math.pi))
    rgb, al = a[..., :3].astype(np.float32), a[..., 3].astype(np.float32) / 255
    offs, lits, meta = [], [], []
    for q in L:
        o = dict(k=q["k"], x=round(fx(q["px"]), 5), y=round(fy(q["py"]), 5), w=round(q["pw"] / s / BW, 5), c=list(q["c"]))
        if q["k"] in ("bulb", "bauble") and w != "base":
            hw, hh = q["pw"] * .54, q["ph"] * .54
            x0, y0, x1, y1 = int(max(0, q["px"] - hw)), int(max(0, q["py"] - hh)), int(min(W, q["px"] + hw + 1)), int(min(H, q["py"] + hh + 1))
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            d = np.sqrt(((xx - q["px"]) / (hw * (.88 if q["k"] == "bulb" else .9))) ** 2 + ((yy - q["py"]) / (hh * .9)) ** 2)
            m = np.clip((1 - d) * min(hw, hh) / 2.2, 0, 1) * al[y0:y1, x0:x1]
            p = rgb[y0:y1, x0:x1]; lum = p.mean(-1, keepdims=True)
            k_ = np.array([.40, .56, .72]) if w == "snowed" else np.array([.46, .36, .30]) if w == "nog" else .5   # (dead glass keeps its world's colour: deep ice blue, brown amber)
            spr = np.dstack([np.clip((p * .85 + lum * .15) * k_, 0, 255), m * (225 if w == "snowed" else 255)]).astype(np.uint8)
            offs.append(spr); o["_off"] = [x0, y0, x1 - x0, y1 - y0]
        # the light on what stands round it
        R = q["pw"] * {"bulb": 2.1, "bauble": 1.5, "flame": 4.2, "spark": 5.0, "eye": 1.7}[q["k"]]
        ly = q["py"] - (q["pw"] * .9 if q["k"] == "flame" else 0)       # (a flame's light sits over its wick)
        x0, y0, x1, y1 = int(max(0, q["px"] - R)), int(max(0, ly - R)), int(min(W, q["px"] + R)), int(min(H, ly + R))
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        d = np.sqrt((xx - q["px"]) ** 2 + (yy - ly) ** 2) / R
        f = np.clip(1 - d, 0, 1) ** 1.7 * al[y0:y1, x0:x1]
        if q["k"] in ("bulb", "bauble"):                      # (not on its own glass: laid over it, it could only dull it)
            f *= np.clip((np.sqrt(((xx - q["px"]) / (q["pw"] * .5)) ** 2 + ((yy - q["py"]) / (q["ph"] * .5)) ** 2) - .85) / .3, 0, 1)
        p = rgb[y0:y1, x0:x1] / 255
        lum = p.mean(-1, keepdims=True)
        c = np.array(q["c"], np.float32) / 255
        g = (p * .55 + lum * .45) ** .8 * c * f[..., None] * {"bulb": .8, "bauble": .5, "flame": 1.25, "spark": 1.3, "eye": .8}[q["k"]]
        if q["k"] == "eye":                                   # the socket itself fills with it
            e = np.clip(1 - d / .42, 0, 1) ** .8
            g += e[..., None] * c * .8 * al[y0:y1, x0:x1, None]
        g = np.clip(g, 0, 1)                                  # as a see-through picture: its strength in the alpha, so black ink adds nothing
        m = g.max(-1, keepdims=True); spr = np.dstack([g / np.maximum(m, 1e-3), m]) * 255
        spr = spr.astype(np.uint8)
        sw, sh = max(2, (x1 - x0 + 1) // 2), max(2, (y1 - y0 + 1) // 2)
        lits.append(cv2.resize(spr, (sw, sh), interpolation=cv2.INTER_AREA)); o["_lit"] = [x0, y0, x1 - x0, y1 - y0]
        meta.append(o)
    if w == "base":      # the base bulbs' unlit atlas, redrawn in place: each sprite the bulb's own shape (its corners were filled in: dark boxes)
        im = np.zeros((*np.asarray(Image.open(stem + "_bulbs.webp")).shape[:2], 4), np.uint8)
        for b in base["bulbs"]:
            x0, y0 = int(round(b[0] * W)), int(round(b[1] * H)); sx, sy, sw, sh = b[5:9]
            yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32); v = (yy + .5 - sh / 2) / (sh / 2 - 3); u = np.abs(xx + .5 - (b[9] * W - x0)) / (sw / 2 - 3)
            half = np.where(v < 0, np.sqrt(np.clip(1 - np.abs(v) ** 2.2, 0, 1)), np.clip(1 - np.clip(v, 0, 1) ** 1.9, 0, 1) ** .72)
            m = np.clip((half - u) * sw / 2 / 1.6 + .5, 0, 1) * (np.abs(v) < 1)
            p = rgb[y0:y0 + sh, x0:x0 + sw]; p = np.pad(p, ((0, sh - p.shape[0]), (0, sw - p.shape[1]), (0, 0)), "edge"); lum = p.mean(-1, keepdims=True)
            im[sy:sy + sh, sx:sx + sw] = np.dstack([np.clip((p * .75 + lum * .25) * .27, 0, 255), m * 255]).astype(np.uint8)
        Image.fromarray(im, "RGBA").save(stem + "_bulbs.webp", "WEBP", quality=82, method=6)
    F = lambda b: [round(fx(b[0]), 5), round(fy(b[1]), 5), round(b[2] / s / BW, 5), round(b[3] / s / BH, 5)]
    J = json.load(open(stem + ".json"))
    if offs:
        pos, sz = pack([(o.shape[1], o.shape[0]) for o in offs]); im = Image.new("RGBA", sz)
        i = 0
        for o in meta:
            if "_off" in o:
                im.paste(Image.fromarray(offs[i], "RGBA"), pos[i]); o["off"] = F(o.pop("_off")) + [*pos[i], offs[i].shape[1], offs[i].shape[0]]; i += 1
        im.save(stem + "_off.webp", "WEBP", quality=80, method=6); J["off"] = os.path.basename(stem) + "_off.webp"
    pos, sz = pack([(o.shape[1], o.shape[0]) for o in lits]); im = Image.new("RGBA", sz)
    for i, o in enumerate(meta):
        im.paste(Image.fromarray(lits[i], "RGBA"), pos[i]); o["lit"] = F(o.pop("_lit")) + [*pos[i], lits[i].shape[1], lits[i].shape[0]]
    im.save(stem + "_lit.webp", "WEBP", quality=70, alpha_quality=45, method=6)
    J["lit"] = os.path.basename(stem) + "_lit.webp"
    if w == "base": J["lit_at"] = [o["lit"] for o in meta]          # (in the bulbs' own order)
    else: J["lights"] = meta
    json.dump(J, open(stem + ".json", "w"), separators=(",", ":"))
    print(f"{w:8} {k}: {len(meta)} lights, lit atlas {im.size} {os.path.getsize(stem + '_lit.webp') // 1024} KB")
    if dbg:
        bg = Image.new("RGBA", (W, H), (60, 60, 80, 255)); bg.alpha_composite(Image.fromarray(a, "RGBA")); d = ImageDraw.Draw(bg)
        for i, q in enumerate(L): r = q["pw"] / 2; d.ellipse([q["px"] - r, q["py"] - r, q["px"] + r, q["py"] + r], outline=(255, 0, 255, 255), width=4); d.text((q["px"], q["py"]), str(i), fill=(255, 255, 255))
        bg.convert("RGB").resize((W // 2, H // 2)).save(os.path.join(dbg, f"lights_{w}_{k}.jpg"))


if __name__ == "__main__":
    dbg = sys.argv[sys.argv.index("--debug") + 1] if "--debug" in sys.argv else None
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    for w in ([only] if only else ("base", "snowed", "naughty", "stash", "nog")):
        for k in ("wide", "sq"): run(w, k, dbg)
