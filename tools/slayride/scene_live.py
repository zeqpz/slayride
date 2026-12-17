"""Slay Ride: the base scene's clouds lifted off the sky so they can move (owner, 2026-12-17: "find more details to add
like the house window lights flickering, the christmas lights hanging from the house flickering, the clouds moving").

The plate (art/slayride/raw/s3_normal_b.png, as drawn) has two big cloud banks in its top corners, each partly behind a
stand of pines, and a small wisp at the top in the middle. This cuts them out on their own pixels and fills the sky
under them, so skyfx.js can move them over it:

  * THE SKY UNDER THEM: the sky is concentric red rings round one centre (found by a search: the centre where the
    sky's colour varies least along each circle). Unwrapped round that centre every ring is a row, so a hole is filled
    along its own ring from the sky beside it - the pixels next to the hole on each side MIRRORED into it (the paper's
    real grain, not a smear), cross-faded in the middle. Rings beyond any visible sky take the ring one period inside.
  * WHAT MOVES: each bank's cloud pixels in the open sky. Where a bank goes behind its pines (a band round the pines'
    green, its snow included) it stays in the plate and does not move: skyfx.js warps a bank in vertical strips whose
    shift is nothing at the pines and grows toward its free end, so the moving part and the still part always meet.
  * THE SKY MASK: where the sky shows on the new plate (not the pines, the cabin, the chimney or the ground), at half
    size: the clouds are drawn on a canvas masked with it, so they pass behind the pines and the cabin.

Writes frontend/assets/scene/layers/{back,back_m}.webp, cloud_l.webp, cloud_r.webp, cloud_w.webp (and cloud_wb.webp,
the same wisp inked for the bonus skies), skymask.webp and
layers.json "clouds". Run tools/slayride/scene_cut.py afterwards (its light maps and snow mask read back.webp).

    .venv/Scripts/python.exe tools/slayride/scene_live.py [--debug OUTDIR]
"""
import json, os, sys

import numpy as np
from PIL import Image
import cv2

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "art", "slayride", "raw", "s3_normal_b.png")
L = os.path.join(ROOT, "frontend", "assets", "scene", "layers")
PW, PH = 3840, 2160
CENTRE = (1918.0, 546.0)       # the rings' centre (a search: least variance of the sky's red along each circle)
TOP = 1150                     # the sky ends above here (the far snowfield's horizon is lower everywhere)

# each bank: the box it lies in (plate px), which side its pines are on, and the band its strips ramp over
BANKS = {
    "l": dict(box=(0, 0, 1260, 470), pines="left", ramp=460),
    "r": dict(box=(2540, 0, 3840, 700), pines="right", ramp=520),
}
WISP = (1000, 0, 1540, 150)    # the small wisp at the top in the middle (nothing behind it but sky)
PINE_PAD = 34                  # how far round the pines' green their snow and needles reach
# little lives (skyfx.js): icicle tips a drop of meltwater forms on and falls from, and bough tips a clump of snow slides
# off now and then (read off the plate zoomed, with a crosshair on each)
DRIPS = [(390, 783), (427, 741), (688, 873), (722, 905), (547, 1122), (584, 1097), (623, 1060), (989, 1188),
         (1128, 1242), (1156, 1268)]
BOUGHS = [(233, 345), (245, 452), (280, 560), (300, 690), (330, 790),
          (3237, 1000), (3312, 925), (3337, 731), (3356, 619), (3419, 550), (3225, 1112)]


def k_(n):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * n + 1, 2 * n + 1))


def is_sky(a):
    """The red ring sky (both of its reds), not ink, cloud, snow or pine."""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return (r > 118) & (g < 48) & (b < 82)


def reddish(a):
    """The sky's own reds, however dark (its darker ring, grain, flecks): red well above green and blue."""
    r, g, b = a[..., 0].astype(np.int16), a[..., 1].astype(np.int16), a[..., 2].astype(np.int16)
    return (r > g + 50) & (r > b + 30)


def pine_zone(a, side, box):
    """Columns from the pines' outer edge in: per row, from the green farthest into the sky (smoothed over rows, with
    a pad for the snow on the boughs) to the picture's edge. Returned as a mask of the whole plate and, per row, x."""
    x0, y0, x1, y1 = box
    r, g, b = a[..., 0].astype(np.int16), a[..., 1].astype(np.int16), a[..., 2].astype(np.int16)
    green = (g > r + 25) & (g > 55) & (b < g + 40)
    green = cv2.morphologyEx(green.astype(np.uint8), cv2.MORPH_OPEN, k_(2)) > 0
    edge = np.full(PH, np.nan)
    for y in range(y0, min(y1 + 200, PH)):
        xs = np.nonzero(green[y, x0:x1])[0]
        if len(xs) > 3:
            edge[y] = (xs.max() if side == "left" else xs.min()) + x0
    # rows without green above the pines' tips: none of their own (nan); spread each row's edge to its neighbours
    # (a bough's snow overhangs the green above and below it)
    out = np.full(PH, -1e9 if side == "left" else 1e9)
    for y in range(PH):
        lo, hi = max(0, y - 40), min(PH, y + 41)
        w = edge[lo:hi]
        w = w[~np.isnan(w)]
        if len(w):
            out[y] = (w.max() + PINE_PAD) if side == "left" else (w.min() - PINE_PAD)
    xs = np.arange(PW)[None, :]
    zone = (xs <= out[:, None]) if side == "left" else (xs >= out[:, None])
    return zone, out


def polar_fill(a, valid, hole, centre=CENTRE, n_theta=8192, r_max=2400):
    """The sky drawn on under `hole`, ring by ring (see the module's note). a: HxWx3 uint8; valid: sky to copy from."""
    cx, cy = centre
    th = np.linspace(-np.pi, np.pi, n_theta, endpoint=False).astype(np.float32)
    rr = np.arange(r_max, dtype=np.float32)
    mapx = (cx + rr[:, None] * np.cos(th)[None, :]).astype(np.float32)
    mapy = (cy + rr[:, None] * np.sin(th)[None, :]).astype(np.float32)
    P = cv2.remap(a, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT).astype(np.float32)
    V = cv2.remap(valid.astype(np.uint8), mapx, mapy, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0) > 0
    inside = (mapx >= 0) & (mapx < PW) & (mapy >= 0) & (mapy < PH)
    need = cv2.remap(cv2.dilate(hole.astype(np.uint8), k_(3)), mapx, mapy, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT) > 0
    F = P.copy()
    done = V.copy()
    # one row (ring) at a time: each run of missing samples it needs filled, mirrored in from both sides
    for ri in range(r_max):
        if not need[ri].any():
            continue
        v = V[ri]
        if v.sum() < 16:
            continue
        miss = ~v
        idx = np.nonzero(np.diff(np.concatenate([[0], miss.astype(np.int8), [0]])))[0]
        for a0, b0 in zip(idx[::2], idx[1::2]):
            if not need[ri, a0:b0].any():
                continue
            n = b0 - a0
            k = np.arange(n)
            li, rj = a0 - 1 - k, b0 + (n - 1 - k)          # the mirror images: left side for the run's left part
            lok = (li >= 0) & v[np.clip(li, 0, n_theta - 1)]
            rok = (rj < n_theta) & v[np.clip(rj, 0, n_theta - 1)]
            u = (k + .5) / n
            wr = np.clip((u - .35) / .3, 0, 1); wr = wr * wr * (3 - 2 * wr)
            wl = 1 - wr
            wl = np.where(lok, wl, 0); wr = np.where(rok, wr, 0)
            s = wl + wr
            col = (P[ri, np.clip(li, 0, n_theta - 1)] * wl[:, None] + P[ri, np.clip(rj, 0, n_theta - 1)] * wr[:, None]) / np.maximum(s, 1e-6)[:, None]
            ok = s > 0
            F[ri, a0:b0][ok] = col[ok]
            done[ri, a0:b0] |= ok
    # rings with no sky of their own to copy (out in the corners): the ring one period in, filled already
    prof = np.array([P[ri][V[ri]][:, 0].mean() if V[ri].sum() > 50 else np.nan for ri in range(r_max)])
    seen = np.nonzero(~np.isnan(prof))[0]
    lo, hi = seen.min(), seen.max()
    x = prof[lo:hi + 1].copy(); x = np.where(np.isnan(x), np.nanmean(x), x) - np.nanmean(x)
    ac = np.correlate(x, x, "full")[len(x) - 1:]
    period = int(np.argmax(ac[60:400]) + 60)
    for ri in range(r_max):
        lack = need[ri] & ~done[ri]
        if not lack.any():
            continue
        src = ri - period
        while src >= 0 and not done[src][lack].all():
            src -= period
        if src < 0:
            continue
        F[ri][lack] = F[src][lack]
        done[ri][lack] = True
    # back onto the plate: every hole pixel looks itself up in the filled rings
    yy, xx = np.nonzero(hole)
    rad = np.hypot(xx - cx, yy - cy)
    ang = np.arctan2(yy - cy, xx - cx)
    ti = (ang + np.pi) / (2 * np.pi) * n_theta
    N, C = len(ti), 4096                                   # (remap's maps must stay under 32k a side: rows of 4096)
    pad = (-N) % C
    mx = np.pad(ti, (0, pad)).astype(np.float32).reshape(-1, C)
    my = np.pad(rad, (0, pad)).astype(np.float32).reshape(-1, C)
    vals = np.stack([cv2.remap(np.ascontiguousarray(F[..., c]), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).reshape(-1)[:N]
                     for c in range(3)], -1)
    out = a.copy()
    out[yy, xx] = np.clip(vals, 0, 255).astype(np.uint8)
    return out, period


def inked(im):
    """The wisp for the bonus skies (blue, purple, yellow, green): its colours were laid over the red sky (a pink body,
    a dark-red rim), so it is redrawn by its brightness in the bonus plates' own cloud colours - navy ink, lilac
    shadow, cream light."""
    a = np.asarray(im.convert("RGBA")).astype(np.float32)
    lum = (a[..., 0] * .3 + a[..., 1] * .59 + a[..., 2] * .11) / 255
    stops = [(0.0, (24, 30, 62)), (.3, (40, 44, 86)), (.55, (166, 154, 214)), (.8, (238, 230, 240)), (1.0, (255, 249, 236))]
    out = np.zeros(a.shape[:2] + (3,), np.float32)
    for (u0, c0), (u1, c1) in zip(stops, stops[1:]):
        m = (lum >= u0) & (lum <= u1)
        k = ((lum - u0) / (u1 - u0))[..., None]
        out[m] = (np.array(c0) + (np.array(c1) - np.array(c0)) * k)[m]
    return Image.fromarray(np.dstack([np.clip(out, 0, 255), a[..., 3]]).astype(np.uint8), "RGBA")


def cut(a, mask, box, feather=1.0):
    """An RGBA sprite of `mask` inside box, its edge softened a hair."""
    x0, y0, x1, y1 = box
    m = cv2.GaussianBlur(mask[y0:y1, x0:x1].astype(np.float32), (0, 0), feather)
    rgba = np.dstack([a[y0:y1, x0:x1], np.clip(m * 255, 0, 255).astype(np.uint8)])
    im = Image.fromarray(rgba, "RGBA")
    bb = im.getbbox()
    im = im.crop(bb)
    return im, [x0 + bb[0], y0 + bb[1], bb[2] - bb[0], bb[3] - bb[1]]


def main():
    dbg = sys.argv[sys.argv.index("--debug") + 1] if "--debug" in sys.argv else None
    if dbg:
        os.makedirs(dbg, exist_ok=True)
    a = np.asarray(Image.open(SRC).convert("RGB"))
    assert a.shape[:2] == (PH, PW), a.shape
    sky = is_sky(a)
    ys = np.arange(PH)[:, None]
    hole = np.zeros((PH, PW), bool)
    sprites, cfg_banks = {}, {}
    for key, bk in BANKS.items():
        x0, y0, x1, y1 = bk["box"]
        zone, edge = pine_zone(a, bk["pines"], bk["box"])
        inbox = np.zeros_like(hole); inbox[y0:y1, x0:x1] = True
        # the cloud is its cream, lilac and ink - not red: the sky's darker ring and its grain fail the sky test too
        red = reddish(a)
        cloud = inbox & ~sky & ~red & ~zone & (ys < TOP)
        # only the bank itself: the big pieces
        n, lab, st, _ = cv2.connectedComponentsWithStats(cloud.astype(np.uint8), connectivity=8)
        keep = np.zeros_like(cloud)
        for i in range(1, n):
            if st[i][4] > 4000:
                keep |= lab == i
        # and every hair of ink near it (the tails' thin tips, curls off its edge): they go with it
        keep |= cloud & (cv2.dilate(keep.astype(np.uint8), k_(60)) > 0)
        # with the thin dark-red rim the bank is drawn with against the sky
        keep |= inbox & ~sky & red & (cv2.dilate(keep.astype(np.uint8), k_(5)) > 0)
        keep = cv2.morphologyEx(keep.astype(np.uint8), cv2.MORPH_CLOSE, k_(2)) > 0
        keep = cv2.dilate(keep.astype(np.uint8), k_(2)) > 0           # its outline's soft fringe
        keep &= ~zone & inbox
        # the sprite reaches into the pine zone a little (the warp is still there): no seam where the two meet
        reach = inbox & ~sky & (ys < TOP) & cv2.dilate(keep.astype(np.uint8), k_(24)).astype(bool) & zone
        im, rect = cut(a, keep | reach, bk["box"])
        sprites[key] = im
        # the anchor: the column where the strips stop moving (the pines' edge nearest the open sky, over the bank's rows)
        rows = slice(y0, max(y0 + 1, min(y1, int(np.nonzero(keep.any(1))[0].max()) + 1)))
        e = edge[rows]
        anchor = float(np.max(e[np.isfinite(e) & (np.abs(e) < 1e8)])) if bk["pines"] == "left" else float(np.min(e[np.isfinite(e) & (np.abs(e) < 1e8)]))
        cfg_banks[key] = dict(src=f"cloud_{key}.webp", rect=rect, anchor=round(anchor, 1), side=bk["pines"], ramp=bk["ramp"])
        hole |= keep
        print(key, "rect", rect, "anchor", round(anchor), "px", int(keep.sum()))
    # the wisp
    x0, y0, x1, y1 = WISP
    w = np.zeros_like(hole); w[y0:y1, x0:x1] = ~sky[y0:y1, x0:x1] & ~reddish(a[y0:y1, x0:x1])
    n, lab, st, _ = cv2.connectedComponentsWithStats(w.astype(np.uint8), connectivity=8)
    big = max(range(1, n), key=lambda i: st[i][4])
    w = lab == big
    w |= np.pad(~sky[y0:y1, x0:x1], ((y0, PH - y1), (x0, PW - x1))) & (cv2.dilate(w.astype(np.uint8), k_(5)) > 0)
    w = cv2.dilate(w.astype(np.uint8), k_(2)) > 0
    sprites["w"], wrect = cut(a, w, WISP)
    sprites["wb"] = inked(sprites["w"])
    hole |= w

    valid = sky & ~cv2.dilate(hole.astype(np.uint8), k_(4)).astype(bool) & (ys < TOP)
    plate, period = polar_fill(a, valid, hole)
    print("ring period", period, "px; filled", int(hole.sum()), "px")

    Image.fromarray(plate).save(os.path.join(L, "back.webp"), "WEBP", quality=86, method=6)
    Image.fromarray(plate).resize((1600, 900), Image.LANCZOS).save(os.path.join(L, "back_m.webp"), "WEBP", quality=86, method=6)
    for key, im in sprites.items():
        im.save(os.path.join(L, f"cloud_{key}.webp"), "WEBP", quality=86, method=6, alpha_quality=90)
    # the sky mask: the new plate's sky (the cabin's red neon and door are not sky), half size, a soft edge
    sk = is_sky(plate.astype(np.int16)) & (ys < TOP)
    sk = cv2.morphologyEx(sk.astype(np.uint8), cv2.MORPH_CLOSE, k_(1)) > 0
    from PIL import ImageDraw
    cab = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(cab).polygon([(0, 700), (380, 560), (680, 560), (900, 600), (1000, 760), (1230, 820), (1260, 1100), (1260, 1400), (0, 1400)], fill=255)
    sk &= ~(np.asarray(cab) > 0)
    m = cv2.GaussianBlur(sk.astype(np.float32), (0, 0), 1.2)
    small = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8), "L").resize((PW // 2, PH // 2), Image.LANCZOS)
    am = Image.new("RGBA", small.size, (255, 255, 255, 0)); am.putalpha(small)
    am.save(os.path.join(L, "skymask.webp"), "WEBP", quality=70, method=6, alpha_quality=70)

    cfg_path = os.path.join(L, "layers.json")
    cfg = json.load(open(cfg_path))
    cfg["clouds"] = dict(mask="skymask.webp", banks=cfg_banks, wisp=dict(src="cloud_w.webp", rect=wrect), period=period)
    cfg["drips"] = [list(d) for d in DRIPS]
    cfg["boughs"] = [list(b) for b in BOUGHS]
    json.dump(cfg, open(cfg_path, "w"), indent=1)
    for f in ["back.webp", "back_m.webp", "cloud_l.webp", "cloud_r.webp", "cloud_w.webp", "cloud_wb.webp", "skymask.webp"]:
        print(f, os.path.getsize(os.path.join(L, f)), "bytes")
    if dbg:
        Image.fromarray(plate).crop((0, 0, PW, 1200)).resize((1920, 600)).save(os.path.join(dbg, "sky_filled.jpg"), quality=88)
        Image.fromarray(plate).crop((2400, 0, 3840, 760)).save(os.path.join(dbg, "sky_filled_r.jpg"), quality=90)
        Image.fromarray(plate).crop((0, 0, 1400, 700)).save(os.path.join(dbg, "sky_filled_l.jpg"), quality=90)
        for key, im in sprites.items():
            bg = Image.new("RGBA", im.size, (0, 160, 90, 255)); bg.alpha_composite(im); bg.convert("RGB").save(os.path.join(dbg, f"cloud_{key}_on_green.jpg"), quality=88)


if __name__ == "__main__":
    main()
