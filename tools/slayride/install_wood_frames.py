"""The board's frame: rough-cut wood beams and posts under snow and icicles, a pine garland with pinecones and holly,
a sign board for the logo, and a string of C9 Christmas bulbs all the way round (owner, 2026-12-17: "we want the
border to be animated and different / more simple not candy cane but ice / wood with christmas stuff but we want
christmas lights on it aswell that react to hits multiplers spins etc").

Resolution (owner, same day): "we should never stretch the resolution of the image or sizing we should just make sure
the images are generated in the right resolution / size". The old sleigh frames were 1536 x 1024 pictures pulled out
to 1978 x 1855 and then stretched again by the board's box (11 % wider than the picture on a wide screen). These two
were generated big (Gemini 3 Pro Image through OpenRouter, 4K, on a flat magenta key: art/slayride/raw/
frame_wood_wide_4k.png 4096 x 4096, frame_wood_sq_4k.png 3712 x 4608) with openings drawn to the board's own glass
shapes, so here they are only keyed, cropped to the drawing and scaled DOWN by one factor on both axes. The glass is
fitted inside the drawn opening at its exact shape, and the opening's fractions go to the stylesheet (--fo-*). The
board's box is then exactly the picture's shape, and nothing is ever stretched.

Writes, for each of wide and sq:
  frontend/assets/frame_<k>.webp        the frame, keyed (alpha), at OUT_W wide
  frontend/assets/frame_<k>_bulbs.webp  every bulb's glass as a dark silhouette (an atlas): drawn over a bulb, it is
                                        that bulb switched off (framelights.js)
  frontend/assets/frame_<k>.json        opening, sign, sacks (as before), and bulbs: where each one is, its colour,
                                        its place round the ring, and its silhouette in the atlas
and the matching CSS variables in frontend/index.html.

    .venv/Scripts/python.exe tools/slayride/install_wood_frames.py [--debug DIR]
"""
import json, os, re, sys
import numpy as np
import cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
A = os.path.join(ROOT, "frontend", "assets")
SRC = {"wide": "frame_wood_wide_4k", "sq": "frame_wood_sq_4k"}
# the board's glass (the icon grid and 6 px round it), in CSS px: 7 reels of (cell + 10) and 6 gaps of 6 across,
# 5 rows of 134 and 4 gaps + 10 down, +12 both ways - --cell-w is 150 on a wide screen, 106 on the squarer board
GLASS = {"wide": (7 * 160 + 36 + 12) / (5 * 134 + 24 + 10 + 12), "sq": (7 * 116 + 36 + 12) / (5 * 134 + 24 + 10 + 12)}
OUT_W = {"wide": 2048, "sq": 1400}     # the picture's width: a desktop's board at DPR 2, a phone's at 3 (~1100 px)
QUALITY = {"wide": 86, "sq": 82}       # the squarer one goes to phones: its wood grain is dense, ~0.9 MB at 82
KEY = np.array([243, 6, 246], np.float32)
# the sign board's face (where the logo goes), as fractions of the generated picture
SIGN = {"wide": (.345, .165, .655, .278), "sq": (.282, .098, .716, .246)}
# Santa's sacks: their middles on the frame's top (fractions of the generated picture's width) and a sack's width.
# Wide: two on the top beam each side of the sign, between it and the post's snowy top; sq: four along the top beam.
SACKS = {"wide": {"w": .132, "x": (.1825, .2775, .7225, .8175)}, "sq": {"w": .215, "x": (.125, .375, .625, .875)}}
LEVELS = ("mini", "minor", "major", "max")
FOOT, HIDE = 12 / 256, .09      # the sack art's empty strip under its foot; how deep a sack sits in the snow
COLOURS = ("red", "green", "gold", "blue", "white")
OFF = .26                         # an unlit bulb: its glass at this share of its lit brightness


def key_alpha(a):
    """Alpha and the colour without the key. Every edge of the drawing is black ink, so an edge pixel is ink and
    magenta mixed: alpha comes straight from how magenta it is, and the magenta is taken back out of its colour."""
    f = a.astype(np.float32)
    m = np.clip(np.minimum(f[..., 0], f[..., 2]) - f[..., 1], 0, 255) / 255 * np.clip(1 - np.abs(f[..., 0] - f[..., 2]) / 90, 0, 1)
    al = np.clip(1 - (m - .05) / (.88 - .05), 0, 1)
    al[al < .02] = 0
    fg = (f - (1 - al[..., None]) * KEY) / np.maximum(al[..., None], .05)
    return np.clip(fg, 0, 255), al


def fill_holes(m):
    h, w = m.shape
    ff = np.pad(m.astype(np.uint8), 1)          # (a clear edge all round: a tight box's corners are outside too, not holes)
    cv2.floodFill(ff, np.zeros((h + 4, w + 4), np.uint8), (0, 0), 1)
    return m | (ff[1:-1, 1:-1] == 0)


def find_bulbs(a, solid):
    """The bulbs: blobs of glass colour of a bulb's size and shape with a brass socket just above."""
    hsv = cv2.cvtColor(a, cv2.COLOR_RGB2HSV).astype(np.float32)
    hh, ss, vv = hsv[..., 0] * 2, hsv[..., 1] / 255, hsv[..., 2] / 255
    cls = {"red": ((hh < 12) | (hh > 340)) & (ss > .5) & (vv > .45),
           "green": (hh > 80) & (hh < 160) & (ss > .35) & (vv > .45),
           "gold": (hh > 30) & (hh < 62) & (ss > .45) & (vv > .62),
           "blue": (hh > 195) & (hh < 245) & (ss > .4) & (vv > .4),
           "white": (ss < .22) & (vv > .78)}
    sock = (hh > 25) & (hh < 55) & (ss > .45) & (vv > .45)
    out = []
    for c, m in cls.items():
        m = cv2.morphologyEx((m & solid).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        n, lab, st, cen = cv2.connectedComponentsWithStats(m, 8)
        for i in range(1, n):
            x, y, w, h, area = st[i]
            if not (4500 < area < 40000 and .4 < w / h < 1.15 and 70 < w < 230 and 100 < h < 300):
                continue
            comp = fill_holes(lab[y:y + h, x:x + w] == i)
            if comp.sum() / (w * h) < .55:
                continue
            if sock[max(0, y - int(.45 * h)):y + int(.1 * h), x + w // 4:x + 3 * w // 4].mean() < .08:
                continue          # no socket: a holly berry, a lump of snow
            mask = np.zeros(m.shape, bool)
            mask[y:y + h, x:x + w] = comp
            out.append(dict(c=c, cx=float(cen[i][0]), cy=float(cen[i][1]), box=(int(x), int(y), int(w), int(h)), mask=mask))
    # a gold bulb's socket is the same brass as its glass: where two gold blobs stack, keep the bigger (the glass)
    keep = []
    for b in sorted(out, key=lambda b: -b["mask"].sum()):
        if all(abs(b["cx"] - k["cx"]) > 40 or abs(b["cy"] - k["cy"]) > 120 for k in keep):
            keep.append(b)
    return keep


def ring_order(bulbs, op):
    """Clockwise from the top left: the top string left to right, the right post down, the bottom string right to left,
    the left post up - the order a chase runs in."""
    l, t, r, b = op
    def side(q):
        if q["cy"] < t: return 0
        if q["cy"] > b: return 2
        return 1 if q["cx"] > (l + r) / 2 else 3
    key = {0: lambda q: q["cx"], 1: lambda q: q["cy"], 2: lambda q: -q["cx"], 3: lambda q: -q["cy"]}
    out = []
    for s in range(4):
        out += sorted([q for q in bulbs if side(q) == s], key=key[s])
    return out


def pack(sprites, width=1024):
    """Shelf-pack (w, h) boxes: their atlas positions and the atlas's size."""
    x = y = row = 0
    pos = []
    for w, h in sprites:
        if x + w > width:
            x, y, row = 0, y + row + 2, 0
        pos.append((x, y))
        x += w + 2
        row = max(row, h)
    return pos, (width, y + row)


def install(k, dbg):
    a = np.asarray(Image.open(os.path.join(RAW, SRC[k] + ".png")).convert("RGB"))
    H0, W0 = a.shape[:2]
    fg, al = key_alpha(a)
    solid = al > .5
    # the drawn opening: the key's largest pocket inside the drawing, and the part of it that is clear right across
    n, lab, st, _ = cv2.connectedComponentsWithStats((~solid).astype(np.uint8), 4)
    inner = [i for i in range(1, n) if st[i, 0] > 0 and st[i, 1] > 0 and st[i, 0] + st[i, 2] < W0 and st[i, 1] + st[i, 3] < H0]
    hole = lab == max(inner, key=lambda i: st[i, 4])
    x, y, w, h = st[max(inner, key=lambda i: st[i, 4])][:4]
    rows = np.nonzero(hole[:, x + w // 4:x + 3 * w // 4].mean(1) > .995)[0]
    cols = np.nonzero(hole[y + h // 4:y + 3 * h // 4, :].mean(0) > .995)[0]
    cl, ct, cr, cb = cols.min(), rows.min(), cols.max() + 1, rows.max() + 1
    # the glass at its own shape, as big as fits in there, in the middle of it
    g = GLASS[k]
    if (cr - cl) / (cb - ct) > g:
        gh = cb - ct; gw = gh * g
    else:
        gw = cr - cl; gh = gw / g
    gl, gt = (cl + cr - gw) / 2, (ct + cb - gh) / 2
    # the drawing's own box, then the sacks: they stand on the top edge and may need room above it
    ys, xs = np.nonzero(solid)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    s = OUT_W[k] / (x1 - x0)                       # the one scale, both ways
    top = np.array([np.argmax(solid[:, c]) for c in range(W0)])
    sk = SACKS[k]
    cell = sk["w"] * (x1 - x0)                     # a sack's box, source px (it is square)
    feet = {}
    for lv, fx in zip(LEVELS, sk["x"]):
        c = fx * W0
        feet[lv] = (c, float(np.median(top[int(c - cell * .3):int(c + cell * .3)])) + cell * HIDE)
    pad = max(0, int(np.ceil(y0 - min(f for _, f in feet.values()) + cell + 8 / s)))
    y0p = y0 - pad                                  # (rows above the drawing: padding, not a stretch)
    Wc, Hc = x1 - x0, y1 - y0p
    Wo, Ho = int(round(Wc * s)), int(round(Hc * s))
    # the picture, premultiplied for the downscale so no key colour bleeds into the edges
    rgba = np.zeros((Hc, Wc, 4), np.float32)
    ylo = max(0, y0p)
    rgba[ylo - y0p:, :, :3] = fg[ylo:y1, x0:x1] * al[ylo:y1, x0:x1, None]
    rgba[ylo - y0p:, :, 3] = al[ylo:y1, x0:x1]
    small = cv2.resize(rgba, (Wo, Ho), interpolation=cv2.INTER_AREA)
    alpha = np.clip(small[..., 3], 0, 1)
    rgb = small[..., :3] / np.maximum(alpha[..., None], 1e-4)
    out = np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(os.path.join(A, f"frame_{k}.webp"), "WEBP", quality=QUALITY[k], method=6)
    fx_ = lambda X: round((X - x0) / Wc, 5)
    fy_ = lambda Y: round((Y - y0p) / Hc, 5)
    opening = [fx_(gl), fy_(gt), fx_(gl + gw), fy_(gt + gh)]
    sg = SIGN[k]
    sign = [fx_(sg[0] * W0), fy_(sg[1] * H0), fx_(sg[2] * W0), fy_(sg[3] * H0)]
    sacks = {lv: {"x": fx_(c), "y": fy_(f), "w": round(cell / Wc, 5)} for lv, (c, f) in feet.items()}
    # the bulbs, round the ring, each one's glass cut out as its unlit self
    bulbs = ring_order(find_bulbs(a, solid), (cl, ct, cr, cb))
    sprites, meta = [], []
    for b in bulbs:
        bx, by, bw, bh = b["box"]
        X0, Y0 = int(np.floor((bx - x0 - 4) * s)), int(np.floor((by - y0p - 4) * s))
        X1, Y1 = int(np.ceil((bx + bw - x0 + 4) * s)), int(np.ceil((by + bh - y0p + 4) * s))
        m = np.zeros((Hc, Wc), np.float32)
        yy0 = by - y0p
        m[yy0:yy0 + bh, bx - x0:bx - x0 + bw] = b["mask"][by:by + bh, bx:bx + bw]
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
        ms = cv2.resize(m[int(Y0 / s):int(np.ceil(Y1 / s)), int(X0 / s):int(np.ceil(X1 / s))], (X1 - X0, Y1 - Y0), interpolation=cv2.INTER_AREA)
        ms = cv2.GaussianBlur(ms, (0, 0), .6)
        glass = out[Y0:Y1, X0:X1, :3].astype(np.float32)
        lum = glass.mean(-1, keepdims=True)
        dark = (glass * .7 + lum * .3) * OFF        # a touch greyer as well as darker: glass with no lamp in it
        spr = np.dstack([np.clip(dark, 0, 255), np.clip(ms, 0, 1) * 255]).astype(np.uint8)
        sprites.append(spr)
        meta.append((X0, Y0, X1 - X0, Y1 - Y0, COLOURS.index(b["c"]), b["cx"], b["cy"]))
    pos, (aw, ah) = pack([(sp.shape[1], sp.shape[0]) for sp in sprites])
    atlas = np.zeros((ah, aw, 4), np.uint8)
    for (px, py), sp in zip(pos, sprites):
        atlas[py:py + sp.shape[0], px:px + sp.shape[1]] = sp
    Image.fromarray(atlas, "RGBA").save(os.path.join(A, f"frame_{k}_bulbs.webp"), "WEBP", quality=90, method=6)
    bl = [[round(X / Wo, 5), round(Y / Ho, 5), round(w_ / Wo, 5), round(h_ / Ho, 5), c, px, py, w_, h_,
           fx_(cx), fy_(cy)] for (X, Y, w_, h_, c, cx, cy), (px, py) in zip(meta, pos)]
    j = {"frame_size": [Wo, Ho], "opening": opening, "sign": sign, "rim": fy_(float(np.mean([f for _, f in feet.values()])) - cell * HIDE),
         "sacks": sacks, "colours": list(COLOURS), "bulb_atlas": f"frame_{k}_bulbs.webp",
         "bulbs": bl, "bulb_fields": ["x", "y", "w", "h", "colour", "ax", "ay", "aw", "ah", "cx", "cy"],
         "source": "slayride wood-and-ice frame (install_wood_frames.py)"}
    json.dump(j, open(os.path.join(A, f"frame_{k}.json"), "w"))
    print(k, "picture", (Wo, Ho), "scale %.4f" % s, "pad", pad, "glass", round((opening[2] - opening[0]) * Wo / ((opening[3] - opening[1]) * Ho), 4),
          "vs", round(g, 4), "bulbs", len(bl), "atlas", (aw, ah))
    if dbg:
        from PIL import ImageDraw
        os.makedirs(dbg, exist_ok=True)
        bg = Image.new("RGBA", (Wo, Ho), (30, 40, 70, 255))
        bg.alpha_composite(Image.fromarray(out, "RGBA"))
        d = ImageDraw.Draw(bg)
        d.rectangle([opening[0] * Wo, opening[1] * Ho, opening[2] * Wo, opening[3] * Ho], outline=(0, 255, 255), width=3)
        d.rectangle([sign[0] * Wo, sign[1] * Ho, sign[2] * Wo, sign[3] * Ho], outline=(255, 255, 0), width=3)
        for lv, q in sacks.items():
            cw = q["w"] * Wo
            d.rectangle([q["x"] * Wo - cw / 2, q["y"] * Ho - cw, q["x"] * Wo + cw / 2, q["y"] * Ho], outline=(255, 0, 255), width=3)
        for i, b_ in enumerate(bl):
            d.text((b_[9] * Wo - 6, b_[10] * Ho - 6), str(i), fill=(255, 255, 255))
        # every bulb switched off, beside
        off = Image.fromarray(out, "RGBA").copy()
        for b_, sp in zip(bl, sprites):
            off.alpha_composite(Image.fromarray(sp, "RGBA"), (int(round(b_[0] * Wo)), int(round(b_[1] * Ho))))
        bg2 = Image.new("RGBA", (Wo, Ho), (30, 40, 70, 255)); bg2.alpha_composite(off)
        both = Image.new("RGB", (Wo * 2, Ho)); both.paste(bg.convert("RGB"), (0, 0)); both.paste(bg2.convert("RGB"), (Wo, 0))
        both.resize((Wo, Ho // 2)).save(os.path.join(dbg, f"install_{k}.jpg"), quality=85)
    return j


def css_vars(j):
    o, sg, sk = j["opening"], j["sign"], j["sacks"]
    v = {"fo-l": o[0], "fo-t": o[1], "fo-w": o[2] - o[0], "fo-h": o[3] - o[1],
         "sg-l": sg[0], "sg-t": sg[1], "sg-w": sg[2] - sg[0], "sg-h": sg[3] - sg[1], "skw": sk["mini"]["w"]}
    for l in LEVELS:
        v["skx-" + l], v["sky-" + l] = sk[l]["x"], sk[l]["y"]
    return v


def set_vars(text, v):
    """Each --name: value; in text set to v[name] (the first one of each name)."""
    for n, x in v.items():
        text, c = re.subn(r"--%s: -?[\d.]+;" % re.escape(n), "--%s: %.5f;" % (n, x), text, count=1)
        assert c == 1, n
    return text


def main():
    dbg = sys.argv[sys.argv.index("--debug") + 1] if "--debug" in sys.argv else None
    jw, js = install("wide", dbg), install("sq", dbg)
    p = os.path.join(ROOT, "frontend", "index.html")
    h = open(p, encoding="utf-8").read()
    # the squarer frame's variables (the first :root's) and the wide one's (the one line in its media query)
    i = h.index(":root {")
    j_ = h.index(":root { --cell-w: 150px;")
    e = h.index("}", j_)
    h = h[:i] + set_vars(h[i:j_], css_vars(js)) + set_vars(h[j_:e], css_vars(jw)) + h[e:]
    open(p, "w", encoding="utf-8", newline="").write(h)
    print("index.html: --fo-*, --sg-*, --sk* written for both frames")


if __name__ == "__main__":
    main()
