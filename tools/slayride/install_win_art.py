"""Slay Ride's win art, the bonus's handwritten list and the buy cards (owner, 2026-12-17).

  "The backgrounds for the big win through xtreme win and total win should all have backgrounds that match the font /
  coloring and the total win doesn't even have a background ... also the number background needs to be redone it's
  stretched ... all the backgrounds for the win and numbers"
  "the screen in the you won with the information box should be redone with a font and background art generated with
  openrouter in the correct generation resolution to look like a hand written list"
  "The bonus banners look to much like AI simplify them more and make them less like AI the titles for them are fine"

Every picture was drawn by Gemini 3 Pro Image (OpenRouter, 2K) at the shape it is shown at, on a flat magenta key
(art/slayride/raw/): keyed by the background's own colour, trimmed, and scaled evenly - never squeezed.

  splash     splash_total: TOTAL WIN's ice, behind every headline (BIG, EPIC, TOTAL) -> assets/win/splash_ice.webp;
             splash_mega_ice: the same ice redrawn rounder for MEGA's two lines -> splash_ice_round.webp
  plates     numplate_ice: the figure's plate, made in four lengths by repeating a run of its own middle
             (the banner's way: install_boxes.py), cross-faded at each join, so a short figure and a long one each
             get a plate of their own shape -> assets/win/plate_<1-4>.webp; the game picks the nearest
  papers     paper_wide (16:9) and paper_square (1:1): the list's sheet -> assets/list/paper_{wide,square}.webp, with
             the writing area (the plain paper inside the torn edge, clear of the holly) measured into the stylesheet
  cards      card_*_simple: the buy menu's pictures redrawn plainer -> assets/menu/<mode>.webp

  .venv/Scripts/python.exe tools/slayride/install_win_art.py [--debug DIR]
"""
import os, re, sys
import numpy as np
import cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
A = os.path.join(ROOT, "frontend", "assets")
HTML = os.path.join(ROOT, "frontend", "index.html")
LEAF_GAP = 0.45    # the list's left edge, past the holly's lower leaf (% of the paper)


def raw(name):
    vs = sorted([f for f in os.listdir(RAW) if re.fullmatch(re.escape(name) + r"(\.v\d+)?\.png", f)],
                key=lambda f: int(re.search(r"\.v(\d+)\.png$", f).group(1)) if ".v" in f else 1)
    return np.asarray(Image.open(os.path.join(RAW, vs[-1])).convert("RGB")).astype(np.float32)


def key(a):
    """alpha from how far each pixel is from the background's own colour (read off the picture's border); the
    background taken back out of the edge pixels; the drawing's inside made solid"""
    H, W = a.shape[:2]
    border = np.concatenate([a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)])
    bg = np.median(border, 0)
    d = np.sqrt(((a - bg) ** 2).sum(2))
    al = np.clip((d - 38) / (120 - 38), 0, 1)
    solid = (al > .5).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(solid)
    if n > 1:
        big = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])
        keep = np.zeros_like(solid)
        for i in range(1, n):   # the drawing and anything of size near it (a drip, an icicle); no specks
            if st[i, cv2.CC_STAT_AREA] > max(400, st[big, cv2.CC_STAT_AREA] * .002):
                keep[lab == i] = 1
        # holes: background-free gaps the drawing closes round. A gap touching the picture's edge, or one that is mostly
        # the key's own colour (between slime drips, say), is background and stays keyed
        m, hl, hs, _ = cv2.connectedComponentsWithStats((keep == 0).astype(np.uint8))
        inside = keep.copy()
        for i in range(1, m):
            x, y, w, h = hs[i, :4]
            if x == 0 or y == 0 or x + w == W or y + h == H:
                continue
            sel = hl == i
            if d[sel].mean() > 60:
                inside[sel] = 1
        al = np.where(cv2.erode(inside, np.ones((5, 5), np.uint8)) > 0, 1, al * cv2.dilate(keep, np.ones((7, 7), np.uint8)))
    fg = (a - (1 - al[..., None]) * bg) / np.maximum(al[..., None], .05)
    return np.dstack([np.clip(fg, 0, 255), al * 255])


def trim(rgba, pad=6):
    ys, xs = np.where(rgba[..., 3] > 8)
    y0, y1, x0, x1 = max(0, ys.min() - pad), min(rgba.shape[0], ys.max() + pad + 1), max(0, xs.min() - pad), min(rgba.shape[1], xs.max() + pad + 1)
    return rgba[y0:y1, x0:x1]


def even(rgba, w=None, h=None):
    H, W = rgba.shape[:2]
    k = (w / W) if w else (h / H)
    k = min(k, 1.0)   # never up
    im = Image.fromarray(rgba.round().clip(0, 255).astype(np.uint8), "RGBA" if rgba.shape[2] == 4 else "RGB")
    return np.asarray(im.resize((round(W * k), round(H * k)), Image.LANCZOS)).astype(np.float32)


def save(rgba, rel, q=88):
    p = os.path.join(A, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    mode = "RGBA" if rgba.shape[2] == 4 else "RGB"
    tmp = p + ".tmp"
    Image.fromarray(rgba.round().clip(0, 255).astype(np.uint8), mode).save(tmp, "WEBP", quality=q, method=6)
    os.replace(tmp, p)
    print("  ", rel, rgba.shape[1], "x", rgba.shape[0], os.path.getsize(p) // 1024, "KB")
    return rgba.shape[1] / rgba.shape[0]


def join(pieces, overlaps):
    out = pieces[0]
    for pc, o in zip(pieces[1:], overlaps):
        w = np.linspace(0, 1, o)[None, :, None]
        out = np.concatenate([out[:, :-o], out[:, -o:] * (1 - w) + pc[:, :o] * w, pc[:, o:]], 1)
    return out


def lengthen(a, width):
    """`a` made `width` long without stretching: a run of its middle repeated after itself, the run cut where its two
    ends look most alike, each join cross-faded; its own two ends kept as drawn"""
    H, W = a.shape[:2]
    if width <= W:
        return a
    best = None
    for m1 in range(1, 10):
        base = (width - W) / m1
        for o in range(10, 40, 2):
            L = int(round(base + o))
            if L < 60 or L > W * .5:
                continue
            for st in range(int(W * .2), int(W * .8) - L, 2):
                c = np.abs(a[:, st + L - o:st + L] - a[:, st:st + o]).mean()
                if best is None or c < best[0]:
                    best = (c, m1, L, o, st)
    c, m1, L, o, st = best
    tot = W + m1 * L - width
    ov = [tot // m1 + (1 if i < tot % m1 else 0) for i in range(m1)]
    out = join([a[:, :st + L]] + [a[:, st:st + L]] * m1, ov)
    out = np.concatenate([out, a[:, st + L:]], 1)
    assert out.shape[1] == width, (out.shape, width)
    return out


def writing_area(rgba):
    """the plain paper's box inside the torn edge and clear of the holly, as shares of the picture"""
    rgb_ = rgba[..., :3].astype(np.uint8)
    hsv = cv2.cvtColor(np.ascontiguousarray(rgb_), cv2.COLOR_RGB2HSV).astype(int)
    plain = (rgba[..., 3] > 250) & (hsv[..., 1] < 70) & (hsv[..., 2] > 170)
    plain = cv2.erode(plain.astype(np.uint8), np.ones((9, 9), np.uint8))
    H, W = plain.shape
    rows = plain.mean(1); ys = np.where(rows > .8)[0]
    y0, y1 = ys.min(), ys.max()
    cols = plain[y0:y1].mean(0); xs = np.where(cols > .6)[0]   # (the holly lowers the corner columns: it is written round)
    x0, x1 = xs.min(), xs.max()
    # the holly: the coloured blob in the top-left corner; text starts below it or right of it - below is simpler
    hue = hsv[..., 0]
    hol = (hsv[..., 1] > 90) & (rgba[..., 3] > 200) & (((hue > 30) & (hue < 95)) | (hue < 8) | (hue > 170))   # holly green, berry red
    hol[int(H * .45):] = False
    hol = cv2.morphologyEx(hol.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0
    hy = np.where(hol[:, :int(W * .3)].any(1))[0]
    hx = np.where(hol[:int(H * .45), :int(W * .3)].any(0))[0]
    # the writing starts at the paper's top and flows round the holly: a float its size, in the writing box's own
    # shares (the stylesheet's insets: + 2.5% each side, + 1.5% top, + 2.5% bottom)
    l, r, t, b = x0 / W, 1 - x1 / W, y0 / H, 1 - y1 / H
    pl, pr, pt, pb = l + .025, r + .025, t + .015, b + .025
    fw = max(0, (hx.max() + 1) / W + .012 - pl) / (1 - pl - pr) if len(hx) else 0
    fh = max(0, (hy.max() + 1) / H + .01 - pt) / (1 - pt - pb) if len(hy) else 0
    return dict(l=l, r=r, t=t, b=b, fw=fw, fh=fh)


def css_block(name, body):
    s = open(HTML, encoding="utf-8").read()
    a, b = f"/* {name}-BEGIN */", f"/* {name}-END */"
    i, j = s.index(a), s.index(b)
    s = s[:i + len(a)] + "\n" + body + "  " + s[j:]
    import time
    tmp = HTML + ".tmp"
    open(tmp, "w", encoding="utf-8", newline="").write(s)
    for k in range(40):   # (the local server can hold the page open for a moment)
        try:
            os.replace(tmp, HTML); return
        except OSError:
            time.sleep(.5)
    raise SystemExit("could not write " + HTML)


def main():
    dbg = sys.argv[sys.argv.index("--debug") + 1] if "--debug" in sys.argv else None
    css = []
    # the headlines' splash: every tier on TOTAL WIN's ice (owner, 2026-12-17: "get rid of the color idea make them all
    # have the same color / background as the total win"); MEGA's two-line lettering on a rounder copy of the same ice
    r_ice = save(even(trim(key(raw("splash_total"))), w=1600), "win/splash_ice.webp")
    r_rnd = save(even(trim(key(raw("splash_mega_ice"))), w=1600), "win/splash_ice_round.webp")
    for t, f, r in (("big", "splash_ice", r_ice), ("mega", "splash_ice_round", r_rnd), ("epic", "splash_ice", r_ice), ("total", "splash_ice", r_ice)):
        css.append(f'  .totalwin .twhead[data-tier="{t}"] {{ --splash: url("assets/win/{f}.webp"); --sar: {r:.4f}; }}\n')
    # the figure's plates
    plate = even(trim(key(raw("numplate_ice"))), h=440)
    print("   plate drawn", plate.shape[1], "x", plate.shape[0], "aspect %.3f" % (plate.shape[1] / plate.shape[0]))
    ars = []
    for i, ar in enumerate((None, 3.3, 4.3, 5.6), 1):   # the first as drawn (about 2.36)
        w = plate.shape[1] if ar is None else max(plate.shape[1], round(plate.shape[0] * ar))
        ars.append(save(lengthen(plate, w), f"win/plate_{i}.webp", 86))
    css.append("  /* the plates' shapes, for the figure's pick (numPlate) */\n")
    css.append("  :root { --plate-ars: \"" + ",".join("%.3f" % x for x in ars) + "\"; }\n")
    # the list's paper: the bare sheets are the source, ink_papers.py draws the holly and the outline on them
    import ink_papers
    flat = {}
    for nm, w in (("paper_wide", 1600), ("paper_square", 1100)):
        p = even(trim(key(raw(nm)), pad=2), w=w)
        save(p, f"../../art/slayride/papers/{nm[6:]}_flat.webp", 86); flat[nm] = p
    leaf = ink_papers.both()
    for nm, p in flat.items():
        r, wa = p.shape[1] / p.shape[0], writing_area(p)
        sel = ".bonusintro .bhow" if nm == "paper_wide" else ".bonusintro .bhow.sq"
        css.append(f'  {sel} {{ --paper: url("assets/list/{nm}.webp"); --par: {r:.4f}; '
                   f'--wl: {100 * wa["l"]:.2f}%; --wr: {100 * wa["r"]:.2f}%; --wt: {100 * wa["t"]:.2f}%; --wb: {100 * wa["b"]:.2f}%; '
                   f'--leaf: {100 * leaf[nm[6:]] + LEAF_GAP:.1f}%; }}\n')
    css_block("WINART", "".join(css))
    # the buy cards
    for nm, mode, w in (("card_fillup_simple", "fillup", 800), ("card_premium_simple", "premium", 800), ("card_midnight_simple", "midnight", 800),
                        ("card_chance_simple", "chance", 1280), ("card_nitro_simple", "nitro", 1280)):
        a = raw(nm)
        save(even(a, w=w), f"menu/{mode}.webp", 86)
    if dbg:
        os.makedirs(dbg, exist_ok=True)
        for i in range(1, 5):
            im = Image.open(os.path.join(A, f"win/plate_{i}.webp")).convert("RGBA")
            bg = Image.new("RGBA", im.size, (60, 70, 110, 255)); bg.alpha_composite(im); bg.convert("RGB").save(os.path.join(dbg, f"plate_{i}.jpg"), quality=85)


if __name__ == "__main__":
    main()
