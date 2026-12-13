"""Cut the Santa's Sacks art (art/slayride/jobs/b12_sacks.json, b12b_sack_rack.json) into the game's assets.

    .venv/Scripts/python.exe tools/slayride/cut_sacks.py [piece ...]   (through a short path to the repo: it
                                          imports cv2; pieces: sacks coin pick label rack shelf - none = all)

SANTA'S SACKS (owner, 2026-12-12: "we want a mini minor major max pot like before but we want them like santa bags and
everytime you get a fs / xfs or line santa tosses a coin into it and the bag slowly fills up"; docs/santa_sacks_DESIGN.md).
Every sheet the model drew is a grid of separate drawings; each drawing is lifted out whole (its connected pieces, so a
coin that strays over a cell's edge stays with its own frame), stood on one ground line and centred on the sack's body.
-> frontend/assets/sacks/
   <lvl>.webp     the sack's five looks in a row - empty, a few coins, half, full, stuffed - CW x CH cells, a soft
                  contact shadow drawn under each (no CSS filter on them). Phones show this one.
   <lvl>_s.webp   desktops' sheet, three rows of the five looks: at rest (the row above again), squashed as a coin
                  lands, sprung up after it. Real warps of the drawing (the mouth dips and the belly spreads, the foot
                  stays put), not a scale of the picture; one sheet, so a frame is only a background position
   <lvl>_b.webp   the burst, nine frames in a 3 x 3 sheet of BW x BH cells: the wind-up, the drawn "about to burst"
                  sack, then the seam ripping, the blow-out, the coins flying, falling, the heap, the last scraps
   coin.webp      the coin's flip, eight frames in a row (COIN px cells); coin_mb.webp its streak in flight - smeared
                  along its path here, faded in while it flies fast (an animated CSS blur stalls: cut_b10.py)
   pick.webp      the highlight that hops from sack to sack: the drawn burst twice, the second turned half a ray and a
                  little smaller - flipped between, it flickers like a hand-drawn flash
   rack.webp      the shelf rack the sacks stand in beside the board, the reels' backing boards (board_bg.webp) behind
                  its two shelves; shelf.webp the snowy plank they stand on above the board (upright and squarer
                  screens), laid across the top of the frame - its brackets taken off
   ../jackpot/max.webp   the MAX lettering (the top sack; GRAND until the math is rebuilt)
It prints SACK_GEO, the numbers index.html lays them out with.
"""
import json, os, sys, time

import cv2
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
OUT = os.path.join(ROOT, "frontend", "assets", "sacks")
LEVELS = ["mini", "minor", "major", "max"]
CW, CH, PAD = 256, 256, 12          # a look's cell, and the room under its ground line (the shadow)
BW, BH = 320, 368                   # a burst frame's cell (the same px per sack px as the looks)
FULL_W = 212                        # the "full" look's width in its cell: every sack is drawn to this
COIN = 96


def save(im, rel, q=86, lossless=False):
    p = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    im.save(p, "WEBP", quality=q, method=6, lossless=lossless)
    print(f"  {rel}: {im.size[0]}x{im.size[1]} {os.path.getsize(p) / 1024:.0f} KB")


def frames(name, cols, rows):
    """The sheet's drawings, in reading order: each an RGBA array the size of the sheet with only its own pieces."""
    a = np.array(Image.open(os.path.join(RAW, name)).convert("RGBA"))
    H, W = a.shape[:2]
    solid = (a[..., 3] > 28).astype(np.uint8)
    n, lab, stats, cen = cv2.connectedComponentsWithStats(solid, connectivity=8)
    cell = np.full(n, -1)
    ok = np.where(stats[:, cv2.CC_STAT_AREA] >= 14)[0]
    ok = ok[ok > 0]
    cw, chh = W / cols, H / rows
    cell[ok] = np.minimum(rows - 1, (cen[ok, 1] / chh).astype(int)) * cols + np.minimum(cols - 1, (cen[ok, 0] / cw).astype(int))
    # A piece near a cell's edge may belong to the drawing next door (a coin hopping out of the sack below lands in the
    # cell above). Those are given to whichever drawing they are nearest, piece by piece, nearest first - so a coin
    # reaches its sack through the coins between them.
    fx, fy = (cen[ok, 0] / cw) % 1, (cen[ok, 1] / chh) % 1
    col, row = (cen[ok, 0] / cw).astype(int), (cen[ok, 1] / chh).astype(int)
    edge = (((fx < .14) & (col > 0)) | ((fx > .86) & (col < cols - 1)) | ((fy < .14) & (row > 0)) | ((fy > .86) & (row < rows - 1)))
    edge &= stats[ok, cv2.CC_STAT_AREA] < 4000                     # (never a sack itself)
    U = list(ok[edge])
    if U:
        x0, y0 = stats[:, cv2.CC_STAT_LEFT].astype(float), stats[:, cv2.CC_STAT_TOP].astype(float)
        x1, y1 = x0 + stats[:, cv2.CC_STAT_WIDTH], y0 + stats[:, cv2.CC_STAT_HEIGHT]
        ua = np.array(U)
        dx = np.maximum(0, np.maximum(x0[ua][:, None], x0[ok][None, :]) - np.minimum(x1[ua][:, None], x1[ok][None, :]))
        dy = np.maximum(0, np.maximum(y0[ua][:, None], y0[ok][None, :]) - np.minimum(y1[ua][:, None], y1[ok][None, :]))
        D = np.hypot(dx, dy)                                         # every edge piece to every piece
        placed = ~edge
        todo = np.ones(len(U), bool)
        while todo.any():
            Dm = np.where(placed[None, :], D, 1e9)
            Dm[~todo] = 1e9
            u, j = np.unravel_index(np.argmin(Dm), Dm.shape)
            if Dm[u, j] >= 1e9:
                break
            cell[ua[u]] = cell[ok[j]]
            todo[u] = False
            placed[np.where(ok == ua[u])[0][0]] = True
    out = []
    for k in range(cols * rows):
        m = np.isin(lab, np.where(cell == k)[0]).astype(np.uint8)
        m = cv2.dilate(m, np.ones((5, 5), np.uint8))              # the soft edge round each piece comes with it
        f = a.copy()
        f[..., 3] = np.where(m > 0, f[..., 3], 0)
        f[f[..., 3] < 6] = 0
        out.append(f)
    return out


def runs(mask):
    """[(start, end)] of the True runs in a 1-D mask."""
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def box(f, thr=28):
    ys, xs = np.where(f[..., 3] > thr)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def body_cx(f, band=(.3, .7)):
    """The middle of the sack's body: the alpha's centre across the middle band of its height (coins spilled at its
    foot and coins hopping over its mouth do not pull it)."""
    x0, y0, x1, y1 = box(f)
    a, b = int(y0 + (y1 - y0) * band[0]), int(y0 + (y1 - y0) * band[1])
    col = f[a:max(b, a + 1), :, 3].astype(np.float64).sum(0)
    return float((col * np.arange(len(col))).sum() / max(1.0, col.sum()))


def body_w(f):
    """How wide the sack's body is: the longest solid run across each row of its middle band, the median of them (a
    rope flung out beside it, a coin in the air and the coins at its foot do not count)."""
    x0, y0, x1, y1 = box(f)
    ws = []
    for y in range(int(y0 + (y1 - y0) * .4), int(y0 + (y1 - y0) * .78), 3):
        r = runs(f[y, :, 3] > 60)
        if r:
            ws.append(max(b - a for a, b in r))
    return float(np.median(ws))


def place(f, scale, cw, ch, cx=None):
    """The drawing scaled by `scale`, its ground line PAD above the cell's bottom, centred on cx (sheet px)."""
    x0, y0, x1, y1 = box(f)
    cx = body_cx(f) if cx is None else cx
    crop = Image.fromarray(f[y0:y1, x0:x1], "RGBA")
    w, h = max(1, round((x1 - x0) * scale)), max(1, round((y1 - y0) * scale))
    crop = crop.resize((w, h), Image.LANCZOS)
    cellim = Image.new("RGBA", (cw, ch))
    ox, oy = round(cw / 2 - (cx - x0) * scale), ch - PAD - h
    if ox < 0 or oy < 0 or ox + w > cw or oy + h > ch:
        print(f"    (clipped: at {ox},{oy} size {w}x{h} in {cw}x{ch})")
    cellim.alpha_composite(crop, (max(0, ox), max(0, oy)), (max(0, -ox), max(0, -oy), min(w, cw - ox), min(h, ch - oy)))
    return cellim


def shadow(cellim, spread=1.0):
    """A soft cool contact shadow on the ground line, under the drawing (drawn in: no filter at run time)."""
    a = np.array(cellim.getchannel("A")).astype(np.float32) / 255
    gy = cellim.size[1] - PAD
    foot = a[gy - 40:gy].max(0)                                  # how wide it stands
    xs = np.where(foot > .3)[0]
    if not len(xs):
        return cellim
    cx, hw = (xs.min() + xs.max()) / 2, (xs.max() - xs.min()) / 2 * 1.04 * spread
    yy, xx = np.mgrid[0:cellim.size[1], 0:cellim.size[0]]
    e = np.clip(1 - ((xx - cx) / max(1, hw)) ** 2 - ((yy - gy + 1) / 9.0) ** 2, 0, 1) ** .8
    sh = Image.fromarray((e * 150).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(3.2))
    under = Image.new("RGBA", cellim.size, (14, 10, 46, 0))
    under.putalpha(sh)
    under.alpha_composite(cellim)
    return under


def warp(cellim, a, b):
    """The sack squashed (a, b > 0) or sprung up (< 0): pressed down from its mouth - more at the top than at the foot
    - and spread at the belly, about its own middle; its foot and anything lying at it stay where they are."""
    f = np.array(cellim).astype(np.float32)
    f[..., :3] *= f[..., 3:4] / 255                               # premultiplied: no dark fringes
    Hc, Wc = f.shape[:2]
    gy = Hc - PAD
    ys, xs = np.where(f[..., 3] > 28)
    top, cx = ys.min(), (xs.min() + xs.max()) / 2
    hs = max(8.0, gy - top)
    yo, xo = np.mgrid[0:Hc, 0:Wc].astype(np.float32)
    h = np.clip((gy - yo) / hs, 0, 1.3)
    ysrc = gy - (gy - yo) / (1 - a * (.55 + .45 * np.minimum(h, 1)))
    xsrc = cx + (xo - cx) / (1 + b * np.sin(np.pi * np.clip(h, 0, 1)) ** .8)
    ysrc = np.where(yo >= gy, yo, ysrc)
    xsrc = np.where(yo >= gy, xo, xsrc)
    o = cv2.remap(f, xsrc.astype(np.float32), ysrc.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    o = np.clip(o, 0, 255)
    al = np.maximum(o[..., 3:4], 1e-3)
    o[..., :3] = np.clip(o[..., :3] * 255 / al, 0, 255)
    return Image.fromarray(o.astype(np.uint8), "RGBA")


def sacks():
    geo = {}
    for lvl in LEVELS:
        print(lvl, time.strftime("%H:%M:%S"), flush=True)
        L = frames(f"sack_looks_{lvl}.png", 3, 2)
        x0, y0, x1, y1 = box(L[3])
        s = FULL_W / (x1 - x0)
        looks = [place(f, s, CW, CH) for f in L[:5]]
        row = Image.new("RGBA", (CW * 5, CH))
        two = Image.new("RGBA", (CW * 5, CH * 3))
        tops = []
        for i, im in enumerate(looks):
            rest = shadow(im)
            row.alpha_composite(rest, (i * CW, 0))
            two.alpha_composite(rest, (i * CW, 0))
            two.alpha_composite(shadow(warp(im, .09, .055), 1.05), (i * CW, CH))
            two.alpha_composite(shadow(warp(im, -.04, -.022), .97), (i * CW, CH * 2))
            b = im.getbbox()
            tops.append(round(1 - b[1] / CH, 3))
        save(row, f"{lvl}.webp", 88)
        save(two, f"{lvl}_s.webp", 84)
        # the burst: drawn to the looks' own scale - its swollen sack (frame 2) as wide as the "about to burst" look
        B = frames(f"sack_burst_{lvl}.png", 4, 2)
        sb = s * body_w(L[5]) / body_w(B[1])
        sheet = Image.new("RGBA", (BW * 3, BH * 3))
        # the sack's middle while it is still a sack; the whole picture's once it is a cloud of coins
        seq = [place(f, sb, BW, BH, cx=body_cx(f) if i < 3 else body_cx(f, (0, 1))) for i, f in enumerate(B)]
        # in order: the wind-up (squashed, its seam still holding), the drawn "about to burst" sack (swollen, the
        # seam starting to go), then the seam ripped open, the blow-out, the coins flying, falling, the heap, the scraps
        seq.insert(1, place(L[5], s, BW, BH))
        for i, im in enumerate(seq):
            sheet.alpha_composite(shadow(im) if i < 3 else im, ((i % 3) * BW, (i // 3) * BH))
        save(sheet, f"{lvl}_b.webp", 82)
        geo[lvl] = {"top": tops, "burst": round(sb / s, 3)}
    return geo


def coin():
    F = frames("sack_coin.png", 4, 2)
    hs = [box(f)[3] - box(f)[1] for f in F]
    s = (COIN - 8) / max(hs)
    row = Image.new("RGBA", (COIN * 8, COIN))
    cells = []
    for i, f in enumerate(F):
        x0, y0, x1, y1 = box(f)
        im = Image.fromarray(f[y0:y1, x0:x1], "RGBA").resize((max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s))), Image.LANCZOS)
        c = Image.new("RGBA", (COIN, COIN))
        c.alpha_composite(im, ((COIN - im.width) // 2, (COIN - im.height) // 2))
        cells.append(c)
        row.alpha_composite(c, (i * COIN, 0))
    save(row, "coin.webp", 88)
    # its streak: the coin a quarter turned, smeared along its path (twice: soft ends), the gold kept strong
    W = COIN * 3
    a = np.zeros((COIN, W, 4), np.float64)
    src = np.array(cells[1]).astype(np.float64)
    src[..., :3] *= src[..., 3:4] / 255
    a[:, COIN:2 * COIN] = src
    n = int(COIN * 1.15)
    for _ in range(2):
        pad = np.pad(a, ((0, 0), (n // 2, n - n // 2), (0, 0)))
        c = np.cumsum(pad, axis=1)
        c = np.concatenate([np.zeros_like(c[:, :1]), c], axis=1)
        a = (c[:, n:] - c[:, :-n])[:, :W] / n
    al = np.maximum(a[..., 3:4], 1e-3)
    a[..., :3] = np.clip(a[..., :3] * 255 / al, 0, 255)
    a[..., 3] = np.clip(a[..., 3] * 2.1, 0, 255)
    save(Image.fromarray(a.astype(np.uint8), "RGBA"), "coin_mb.webp", 80)


def trimmed(name):
    im = Image.open(os.path.join(RAW, name)).convert("RGBA")
    a = np.array(im)
    a[a[..., 3] < 10] = 0
    im = Image.fromarray(a, "RGBA")
    return im.crop(im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox())


def pick():
    im = trimmed("sack_pick.v2.png")
    S = 384
    k = S / max(im.size)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    a = Image.new("RGBA", (S, S)); a.alpha_composite(im, ((S - im.width) // 2, (S - im.height) // 2))
    b = a.rotate(7.5, Image.BICUBIC).resize((round(S * .93), round(S * .93)), Image.LANCZOS)
    sheet = Image.new("RGBA", (S * 2, S))
    sheet.alpha_composite(a, (0, 0))
    sheet.alpha_composite(b, (S + (S - b.width) // 2, (S - b.height) // 2))
    save(sheet, "pick.webp", 82)


def rack():
    im = trimmed("sack_rack.png")
    W = 600
    im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
    H = im.height
    A = np.array(im.getchannel("A")) > 128
    mid = A[:, int(W * .42):int(W * .58)].mean(1) > .5            # down the middle: the planks
    planks = [r for r in runs(mid) if r[1] - r[0] > 12]
    gaps = [(planks[i][1], planks[i + 1][0]) for i in range(len(planks) - 1)]
    assert len(gaps) == 2, (planks, gaps)
    rowm = A[(gaps[0][0] + gaps[0][1]) // 2 - 6:(gaps[0][0] + gaps[0][1]) // 2 + 6].mean(0) > .5
    posts = [r for r in runs(rowm) if r[1] - r[0] > 8]
    assert len(posts) >= 2, posts
    lp, rp = posts[0], posts[-1]
    # the reels' own backing boards behind the shelves, from inside the top plank to inside the bottom shelf, post
    # centre to post centre (the rack's own art covers its edges)
    bg = Image.open(os.path.join(ROOT, "frontend", "assets", "board_bg.webp")).convert("RGB")
    bx0, bx1 = (lp[0] + lp[1]) // 2, (rp[0] + rp[1]) // 2
    by0, by1 = (planks[0][0] + planks[0][1]) // 2, (planks[2][0] + planks[2][1]) // 2
    k = (bx1 - bx0) / (bg.width * .46)
    bgs = bg.resize((round(bg.width * k), round(bg.height * k)), Image.LANCZOS)
    tile = Image.new("RGB", (bx1 - bx0, by1 - by0))
    for y in range(0, tile.height, bgs.height):
        tile.paste(bgs.crop((40, 0, 40 + tile.width, bgs.height)), (0, y))
    out = Image.new("RGBA", (W, H))
    out.paste(tile, (bx0, by0))
    out.alpha_composite(im)
    save(out, "rack.webp", 86)
    return {"w": W, "h": H, "x": [round(lp[1] / W, 4), round(rp[0] / W, 4)],
            "floor": [round(gaps[0][1] / H, 4), round(gaps[1][1] / H, 4)], "ceil": [round(gaps[0][0] / H, 4), round(gaps[1][0] / H, 4)]}


def shelf():
    im = trimmed("sack_shelf.png")
    W = 1000
    im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
    A = np.array(im.getchannel("A")) > 128
    mid = A[:, int(W * .3):int(W * .7)].mean(1) > .6
    top, bot = runs(mid)[0]                                       # the snow's top line, the plank's bottom edge
    # Its two iron brackets come off: above the board the plank lies across the top of the frame, and brackets
    # hanging in the air under it read as nothing. They are the big pieces under the plank's ends; the icicles stay.
    a = np.array(im)
    under = (a[bot + 2:, :, 3] > 24).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(under, connectivity=8)
    for i in range(1, n):
        x0, x1 = stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_LEFT] + stats[i, cv2.CC_STAT_WIDTH]
        if stats[i, cv2.CC_STAT_AREA] > 900 and (x0 < W * .14 or x1 > W * .86):
            a[bot + 2:][lab == i] = 0
    im = Image.fromarray(a, "RGBA")
    im = im.crop((0, 0, W, im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()[3]))
    save(im, "shelf.webp", 86)
    return {"w": W, "h": im.height, "top": round(top / im.height, 4), "bottom": round(bot / im.height, 4)}


def label():
    im = trimmed("jp_label_max.png")
    w, h = 480, 160
    k = min(w / im.width, h / im.height)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    out = Image.new("RGBA", (w, h))
    out.alpha_composite(im, ((w - im.width) // 2, (h - im.height) // 2))
    save(out, os.path.join("..", "jackpot", "max.webp"), 90)


if __name__ == "__main__":
    only = sys.argv[1:]                                            # e.g. "shelf rack": just those pieces
    if only:
        for name in only:
            print(name, {"sacks": sacks, "coin": coin, "pick": pick, "label": label, "rack": rack, "shelf": shelf}[name]())
        sys.exit(0)
    geo = {"cell": [CW, CH, PAD], "burstCell": [BW, BH], "coin": COIN, "sacks": sacks()}
    coin(); pick(); label()
    geo["rack"] = rack()
    geo["shelf"] = shelf()
    print("SACK_GEO =", json.dumps(geo))
