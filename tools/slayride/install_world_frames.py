"""The four bonus worlds' board frames (docs/rework/BRIEF.md, stream Worlds): keyed, laid exactly over the base frame.

Each world's frame was drawn as an edit of the base frame (art/slayride/jobs/w1_frames_*.json: the base frame is image 1,
a crop of the locked concept image 2). A drawing never comes back on the very same pixels, so it is registered here: the
clear part of its opening is measured and one scale and one shift (never a stretch) put it over the base frame's glass.
Horns, padlocks and barrels may stand out past the base frame's box, so each picture has a box of its own, given as
fractions of the base picture ("box" in the json).

  python tools/slayride/install_world_frames.py [--only naughty] [--k wide|sq] [--debug DIR]

Writes frontend/assets/world/<world>/frame_<k>.webp and frame_<k>.json: box, the sacks' feet on this world's top beam, and
its lights (kind, place, size - marked in LIGHTS below, or found where the base frame's bulbs hang), and an unlit atlas
frame_<k>_off.webp for the lights whose glass is drawn lit (framelights.js draws them)."""
import json, os, sys
import cv2
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_wood_frames import GLASS, LEVELS, HIDE, fill_holes, pack

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW, A = os.path.join(ROOT, "art", "slayride", "raw"), os.path.join(ROOT, "frontend", "assets")
WORLDS = ("snowed", "naughty", "stash", "nog")
SRC = {"wide": {"snowed": "wf_snowed_wide_c.v2", "naughty": "wf_naughty_wide_a.v2", "stash": "wf_stash_wide_b.v2", "nog": "wf_nog_wide_b.v2"},
       "sq": {"snowed": "wf_snowed_sq_b", "naughty": "wf_naughty_sq_b.v2", "stash": "wf_stash_sq_b", "nog": "wf_nog_sq_b.v2"}}
QUALITY = {"wide": 86, "sq": 82}
SQ_W = 1400          # (a phone's board is at most ~1100 device px wide)


def key(a, small=.002):
    """Alpha from the distance to the picture's own key colour, read off its border; the key taken back out of the edges."""
    f = a.astype(np.float32)
    e = np.concatenate([f[:8].reshape(-1, 3), f[-8:].reshape(-1, 3), f[:, :8].reshape(-1, 3), f[:, -8:].reshape(-1, 3)])
    k = np.median(e, 0)
    # how magenta: red and blue over green. Violet wax and lilac snow are far less so than the key
    mg = np.minimum(f[..., 0], f[..., 2]) - f[..., 1]
    kmg = min(k[0], k[2]) - k[1]
    bal = np.clip(1 - np.abs((f[..., 0] - f[..., 2]) - (k[0] - k[2])) / 95, 0, 1)
    m = np.clip(mg / kmg, 0, 1) * bal
    al = np.clip(1 - (m - .10) / (.86 - .10), 0, 1)
    # only next to the key: inside the drawing a violet stays solid
    bg = m > .55          # (the wax and the lilac snow stay under .4; a small pocket of the key can come back a little weak)
    near = cv2.dilate(bg.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    al = np.where(near, al, 1.0)
    fg = (f - (1 - al[..., None]) * k) / np.maximum(al[..., None], .05)
    fg = np.clip(fg, 0, 255)
    # what is left of the key's cast on a half-clear edge: pulled to its own grey (every edge is black ink)
    half = (al < .97) & near
    cast = np.clip(np.minimum(fg[..., 0], fg[..., 2]) - fg[..., 1], 0, None)
    fg[..., 0] -= np.where(half, cast, 0); fg[..., 2] -= np.where(half, cast, 0)
    # specks
    n, lab, st, _ = cv2.connectedComponentsWithStats((al > .4).astype(np.uint8), 8)
    big = st[1:, 4].max()
    keep = np.isin(lab, [i for i in range(1, n) if st[i, 4] > big * small])
    al = np.where(cv2.dilate(keep.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0, al, 0)
    al[al < .02] = 0
    return np.clip(fg, 0, 255), al


def opening(solid):
    """The drawn opening's straight sides: along the middle of each side, the median first solid pixel from the centre."""
    H, W = solid.shape
    cy, cx = H // 2, W // 2
    n, lab, st, cen = cv2.connectedComponentsWithStats((~solid).astype(np.uint8), 4)
    c = [i for i in range(1, n) if st[i, 0] > 0 and st[i, 1] > 0 and st[i, 0] + st[i, 2] < W and st[i, 1] + st[i, 3] < H]
    i = max(c, key=lambda i: st[i, 4])
    x, y, w, h = st[i][:4]
    hole = lab == i
    rows, cols = range(y + h // 6, y + 5 * h // 6), range(x + w // 6, x + 5 * w // 6)
    L = np.array([np.argmax(hole[r]) for r in rows]); R = np.array([W - np.argmax(hole[r][::-1]) for r in rows])
    T = np.array([np.argmax(hole[:, c]) for c in cols]); B = np.array([H - np.argmax(hole[:, c][::-1]) for c in cols])
    return np.median(L), np.percentile(T, 20), np.median(R), np.percentile(B, 80)   # (icicles and drips hang below the beam's own edge)


def base(k):
    j = json.load(open(os.path.join(A, f"frame_{k}.json")))
    al = np.asarray(Image.open(os.path.join(A, f"frame_{k}.webp")))[..., 3] > 127
    return j, al


def tuck_horns(a, l, r):
    """NAUGHTY LIST, upright phones: the rams' outer horn tips stood past the screen's edge. Curled in: the last stretch on
    each side is drawn shorter, more and more toward the tip, so the horn keeps its thickness and its ink. l, r: the columns
    nothing may pass."""
    H, W = a.shape[:2]; x = np.arange(W, dtype=np.float32); mp = x.copy()
    for lim, sg, piv in ((l, -1, 150.0), (W - r, 1, 150.0)):
        D = piv - lim; k = (piv - D) / D ** 2; d = (piv - x) if sg < 0 else (x - (W - 1 - piv))
        f = np.where(d > 0, d + k * d * d, d); mp = np.where(d > 0, (piv - f) if sg < 0 else (W - 1 - piv) + f, mp)
    f = a.astype(np.float32); pm = np.dstack([f[..., :3] * f[..., 3:] / 255, f[..., 3]])
    o = cv2.remap(pm, np.repeat(mp[None].astype(np.float32), H, 0), np.repeat(np.arange(H, dtype=np.float32)[:, None], W, 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return np.clip(np.dstack([o[..., :3] / np.maximum(o[..., 3:] / 255, 1e-3), o[..., 3]]), 0, 255).astype(np.uint8)


def nog_tops(a):
    """NOG BOMB, wide: the gauges and the fuses stood on the barrels' tops, above what a window shows (the board is fitted to
    the base frame's height). Repainted by hand: each gauge now sits on its barrel's face, each fuse comes out of the
    cinnamon bundle, and the nog behind them is closed over. (Places: px of the 1981-wide installed picture.)"""
    H, W = a.shape[:2]
    assert W == 1981, W
    src = a.copy().astype(np.float32); out = src.copy()
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    top = [(60, 122), (100, 95), (140, 80), (175, 69), (215, 72), (255, 86), (290, 106), (312, 128), (322, 152)]
    for side in (0, 1):
        X = (lambda x: x) if not side else (lambda x: 1970 - x)
        gx, gy = (241, 68) if not side else (1707, 68)
        disc = (xx - gx) ** 2 + (yy - gy) ** 2 < 73 ** 2
        stem = (np.abs(xx - (gx + (3 if not side else -3))) < 38) & (yy > 118) & (yy < 168)
        fx0, fx1 = sorted((X(44), X(164)))
        tx, ty = zip(*sorted((X(x), y) for x, y in top))
        fuse = (xx > fx0) & (xx < fx1) & (yy < np.minimum(np.interp(xx, tx, ty) - 3, 90))       # (the rope above the nog; the nog under it is left alone)
        # the pieces, lifted off
        g = src[0:140, gx - 70:gx + 70].copy(); g[..., 3] *= np.clip(68.5 - np.hypot(*(np.mgrid[0:140, 0:140].astype(np.float32) - np.array([gy, 70])[:, None, None])), 0, 1)
        f = src[0:90, fx0:fx1].copy()
        # (the fuse alone: what of the dome's outline came along at its root goes)
        dome_y = np.interp(np.arange(fx0, fx1), *zip(*sorted((X(x), y) for x, y in top)))
        f[..., 3] *= np.clip(dome_y[None] - 12 - np.arange(90)[:, None], 0, 1)
        er = disc | stem | fuse
        # the nog closed over them
        poly = np.array([(X(x), y) for x, y in top] + [(X(322), 240), (X(60), 240)], np.float32)
        dome = np.zeros((H, W), np.uint8); cv2.fillPoly(dome, [np.round(poly * 8).astype(np.int32)], 1, cv2.LINE_8, 3)
        need = (er & (dome > 0)).astype(np.uint8)
        rgb = cv2.inpaint(np.clip(src[..., :3], 0, 255).astype(np.uint8)[:300], cv2.dilate(need, np.ones((5, 5), np.uint8))[:300], 6, cv2.INPAINT_TELEA).astype(np.float32)
        cream = np.array([246, 222, 170], np.float32); shade = np.clip((yy[:300] - 95) / 90, 0, 1)[..., None]
        rgb = np.where(rgb.mean(-1, keepdims=True) < 170, cream * (1 - .16 * shade), rgb * .45 + cream * (1 - .12 * shade) * .55)     # (no ink dragged into it)
        n = need[:300, :, None] > 0
        out[:300, :, :3] = np.where(n, rgb, out[:300, :, :3])
        out[..., 3] = np.where(er, np.where(dome > 0, 255, 0), out[..., 3])
        rng = np.random.default_rng(5 + side)
        for _ in range(34):                                       # nutmeg
            x, y = gx + rng.uniform(-62, 62), rng.uniform(84, 160)
            if need[int(y), int(x)]: cv2.ellipse(out, (int(x), int(y)), (int(rng.integers(2, 6)), int(rng.integers(2, 4))), float(rng.uniform(0, 180)), 0, 360, (128, 66, 30, 255), -1, cv2.LINE_AA)
        line = np.zeros((H, W), np.float32); cv2.polylines(line, [np.round(poly[:len(top)] * 8).astype(np.int32)], False, 1.0, 7, cv2.LINE_AA, 3)
        near = cv2.dilate(er.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
        line = line * near * (np.abs(xx - gx) < 76)
        if side: cv2.polylines(line, [np.array([(1723, 172), (1725, 152), (1733, 136), (1750, 124)], np.int32)], False, 1.0, 5, cv2.LINE_AA)
        line = line[..., None]
        al = np.maximum(out[..., 3:], line * 255)
        out[..., :3] = out[..., :3] * (1 - line) + np.array([20, 12, 8]) * line; out[..., 3:] = al
        def put(spr, cx, cy, sc):
            h, w = round(spr.shape[0] * sc), round(spr.shape[1] * sc)
            q = np.dstack([spr[..., :3] * spr[..., 3:] / 255, spr[..., 3]]); q = cv2.resize(q, (w, h), interpolation=cv2.INTER_AREA)
            x0, y0 = int(round(cx)), int(round(cy)); d = out[y0:y0 + h, x0:x0 + w]; qa = q[..., 3:] / 255
            dp = d[..., :3] * d[..., 3:] / 255 * (1 - qa) + q[..., :3]; da = d[..., 3:] * (1 - qa) + q[..., 3:]
            out[y0:y0 + h, x0:x0 + w] = np.dstack([dp / np.maximum(da / 255, 1e-3), da])
        # the gauge on the barrel's face, a soft ink shadow under it; the fuse out of the bundle's top
        cx, cy = (112, 226) if not side else (1854, 232)
        sh = np.clip(1 - (np.hypot(xx - cx - 5, yy - cy - 8) - 52) / 14, 0, 1)[..., None] * .55 * (out[..., 3:] / 255)
        out[..., :3] *= 1 - sh
        rx = (X(135) - fx0) * .9; put(f, (232 if not side else 1738) - rx, 186 - 84 * .9, .9)
        put(g, cx - 70 * .84, cy - 68 * .84, .84)
    # the sticks' own tops go back over the fuses' roots
    return np.clip(out, 0, 255).astype(np.uint8)


def install(w, k, dbg):
    j, bal = base(k)
    BH, BW = bal.shape
    bo = opening(bal)
    a = np.asarray(Image.open(os.path.join(RAW, SRC[k][w] + ".png")).convert("RGB"))
    fg, al = key(a)
    o = opening(al > .5)
    sx, sy = (o[2] - o[0]) / (bo[2] - bo[0]), (o[3] - o[1]) / (bo[3] - bo[1])     # source px per base px
    s = (sx + sy) / 2
    ox, oy = (o[0] + o[2]) / 2 - (bo[0] + bo[2]) / 2 * s, (o[1] + o[3]) / 2 - (bo[1] + bo[3]) / 2 * s   # base (0,0) in the source
    ys, xs = np.nonzero(al > .3)
    x0, y0, x1, y1 = xs.min() - 2, ys.min() - 2, xs.max() + 3, ys.max() + 3
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(a.shape[1], x1), min(a.shape[0], y1)
    f = min(1.0, (SQ_W / (BW * s)) if k == "sq" else 1.0)          # scaled DOWN only
    Wo, Ho = round((x1 - x0) * f), round((y1 - y0) * f)
    pm = np.dstack([fg * al[..., None], al * 255]).astype(np.float32)[y0:y1, x0:x1]
    pm = cv2.resize(pm, (Wo, Ho), interpolation=cv2.INTER_AREA) if f < 1 else pm
    q = np.clip(pm[..., 3:] / 255, 0, 1)
    out = np.dstack([np.clip(pm[..., :3] / np.maximum(q, 1e-3), 0, 255), pm[..., 3]]).astype(np.uint8)
    if (w, k) == ("nog", "wide"): out = nog_tops(out)
    if (w, k) == ("naughty", "sq"):
        left, wide = (ox - x0) * f, BW * s * f                      # the base frame's own edges in this picture
        out = tuck_horns(out, left - wide * .013, left + wide * 1.013)
    box = [float(v) for v in ((x0 - ox) / s / BW, (y0 - oy) / s / BH, (x1 - ox) / s / BW, (y1 - oy) / s / BH)]
    os.makedirs(os.path.join(A, "world", w), exist_ok=True)
    p = os.path.join(A, "world", w, f"frame_{k}")
    Image.fromarray(out, "RGBA").save(p + ".webp", "WEBP", quality=QUALITY[k], method=6)
    # the sacks' feet: this world's own top edge under each sack
    solid = al > .5
    sacks = {}
    for lv in LEVELS:
        b = j["sacks"][lv]
        cx, cell = b["x"] * BW * s + ox, b["w"] * BW * s
        cols = range(int(cx - cell * .3), int(cx + cell * .3))
        top = np.median([np.argmax(solid[:, c]) for c in cols])
        sacks[lv] = {"x": b["x"], "y": round(float(((top + cell * HIDE) - oy) / s / BH), 5), "w": b["w"]}
    J = {"size": [Wo, Ho], "box": [round(v, 5) for v in box], "sacks": sacks}
    old = json.load(open(p + ".json")) if os.path.exists(p + ".json") else {}
    for q_ in ("lights", "off", "lit"):
        if q_ in old: J[q_] = old[q_]
    json.dump(J, open(p + ".json", "w"))
    print(f"{w:8} {k}: {Wo}x{Ho}, scale {s:.4f} (x {sx:.4f}, y {sy:.4f}: {abs(sx / sy - 1) * 100:.1f} % off square), box {J['box']}, {os.path.getsize(p + '.webp') // 1024} KB")
    if dbg:
        b = Image.open(os.path.join(A, f"frame_{k}.webp")).convert("RGBA")
        pad = int(BW * .12); C = Image.new("RGBA", (BW + 2 * pad, BH + 2 * pad), (90, 90, 110, 255)); C.alpha_composite(b, (pad, pad))
        im = Image.fromarray(out, "RGBA").resize((round((box[2] - box[0]) * BW), round((box[3] - box[1]) * BH)), Image.LANCZOS)
        im.putalpha(im.getchannel("A").point(lambda v: v * 6 // 10)); C.alpha_composite(im, (pad + round(box[0] * BW), pad + round(box[1] * BH)))
        C.convert("RGB").resize((C.width // 2, C.height // 2)).save(os.path.join(dbg, f"reg_{w}_{k}.jpg"))


if __name__ == "__main__":
    av = sys.argv[1:]
    g = lambda n, d=None: av[av.index(n) + 1] if n in av else d
    for k in ([g("--k")] if g("--k") else ["wide", "sq"]):
        for w in ([g("--only")] if g("--only") else WORLDS):
            if w in SRC[k]: install(w, k, g("--debug"))
