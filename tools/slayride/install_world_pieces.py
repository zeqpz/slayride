"""The worlds' cells and the drawn pieces their transitions are made of (art/slayride/jobs/w2_tiles_pieces.json).

  python tools/slayride/install_world_pieces.py [--only tiles|flames|snow|gate|chain|lid|nog]

  assets/world/<w>/tiles_wide.webp, tiles_sq.webp   six cells each (3 x 2), at twice the CSS size of a cell. A cell is only
                                scaled evenly to its height; its width is reached by cutting a run out of its own calm
                                middle and cross-fading the join (never a stretch)
  assets/world/flames.webp      row 1: a candle's flame, six drawings, feet on the cell's foot; row 2: a fuse's spit
  assets/world/x/...            what flies past in a transition, already smeared along its flight (box average of the picture
                                along its path: no live blur): a sharp copy for the moment it lies still, a smeared one for
                                the flight. The snow and the nog never lie still, so they carry a light smear only."""
import os, sys
import cv2
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_world_frames import key

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW, A = os.path.join(ROOT, "art", "slayride", "raw"), os.path.join(ROOT, "frontend", "assets", "world")
TILES = {"base": "wt_base_a", "snowed": "wt_snowed_b", "naughty": "wt_naughty_a", "stash": "wt_stash_b", "nog": "wt_nog_b"}
CELL = {"wide": (150, 134), "sq": (106, 134)}
raw = lambda n: np.asarray(Image.open(os.path.join(RAW, n + ".png")).convert("RGB"))


def save(a, path, q=84, size=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA" if a.shape[2] == 4 else "RGB")
    im.save(path, "WEBP", quality=q, method=6)
    print(os.path.relpath(path, ROOT), im.size, os.path.getsize(path) // 1024, "KB")


def shrink(a, w, h):
    """Down by area, premultiplied. (w, h) must keep the picture's own shape."""
    f = a.astype(np.float32)
    if f.shape[2] == 3: return cv2.resize(f, (w, h), interpolation=cv2.INTER_AREA)
    q = f[..., 3:] / 255
    p = cv2.resize(np.dstack([f[..., :3] * q, q]), (w, h), interpolation=cv2.INTER_AREA)
    return np.dstack([p[..., :3] / np.maximum(p[..., 3:], 1e-3), p[..., 3] * 255])


def smear(a, n, axis):
    """A box average n px long along one axis, premultiplied: the picture as an open shutter saw it."""
    f = a.astype(np.float32); four = f.shape[2] == 4
    p = np.dstack([f[..., :3] * f[..., 3:] / 255, f[..., 3]]) if four else f
    k = np.ones((1, n) if axis == "x" else (n, 1), np.float32) / n
    p = cv2.filter2D(p, -1, k, borderType=cv2.BORDER_CONSTANT if four else cv2.BORDER_REPLICATE)
    return np.dstack([p[..., :3] / np.maximum(p[..., 3:] / 255, 1e-3), p[..., 3]]) if four else p


def keyed(n, small=.002):
    fg, al = key(raw(n), small)
    return np.dstack([fg, al * 255])


def tiles():
    for w, src in TILES.items():
        a = keyed(src)
        n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 128).astype(np.uint8), 8)
        big = sorted([st[i] for i in range(1, n) if st[i, 4] > 60000], key=lambda s: (s[1] > a.shape[0] * .4, s[0]))
        assert len(big) == 6, (w, len(big))
        for k, (cw, ch) in CELL.items():
            W, H = cw * 2, ch * 2
            sheet = np.zeros((H * 2, W * 3, 4), np.float32)
            for i, (x, y, tw, th, _) in enumerate(big):
                t = a[y:y + th, x:x + tw]
                if th / tw > H / W and tw * H / th >= W * .97:          # nearly the cell's own shape: by its width
                    s = W / tw
                else: s = H / th
                t = shrink(t, round(tw * s), round(th * s))
                hh, ww = t.shape[:2]
                if ww < W:                                              # too narrow by the height: a little bigger, trimmed top and foot in the middle rows
                    s = W / tw; t = shrink(a[y:y + th, x:x + tw], W, round(th * s)); hh, ww = t.shape[:2]
                if ww > W: t = cutrun(t, ww - W, 1)
                if hh > H: t = cutrun(t, hh - H, 0)
                hh, ww = t.shape[:2]
                sheet[i // 3 * H:i // 3 * H + min(H, hh), i % 3 * W:i % 3 * W + min(W, ww)] = t[:H, :W]
            save(sheet, os.path.join(A, w, f"tiles_{k}.webp"), 86)


def cutrun(t, n, axis):
    """Take n px out of the middle: the start of the run whose two ends look most alike, the join cross-faded."""
    if axis == 0: return cutrun(t.transpose(1, 0, 2), n, 1).transpose(1, 0, 2)
    W = t.shape[1]; ov = max(6, min(26, W // 12)); best = None
    for x in range(int(W * .16), int(W * .84) - n - ov):
        d = np.abs(t[:, x:x + ov] - t[:, x + n:x + n + ov]).mean()
        if best is None or d < best[0]: best = (d, x)
    x = best[1]; u = np.linspace(0, 1, ov)[None, :, None]
    return np.concatenate([t[:, :x], t[:, x:x + ov] * (1 - u) + t[:, x + n:x + n + ov] * u, t[:, x + n + ov:]], 1)


def flames():
    a = keyed("wx_flames_b"); H, W = a.shape[:2]
    a[..., 2] = np.minimum(a[..., 2], a[..., 1] * .96)     # (fire has no blue of its own: what is left is the key)
    fw, fh, sw = 96, 176, 176
    out = np.zeros((fh + sw, 6 * sw, 4), np.float32)
    cw = W / 6
    al = a[..., 3] > 60
    rows = al.any(1); mid = H // 2
    s_f = None
    boxes = []
    for r, (y0, y1) in enumerate(((0, int(H * .53)), (int(H * .53), H))):
        for i in range(6):
            m = al[y0:y1, int(i * cw):int((i + 1) * cw)]
            ys, xs = np.nonzero(m)
            boxes.append((int(i * cw) + xs.min(), y0 + ys.min(), int(i * cw) + xs.max() + 1, y0 + ys.max() + 1))
    tall = max(b[3] - b[1] for b in boxes[:6]); s = (fh - 4) / tall
    for i, (x0, y0, x1, y1) in enumerate(boxes[:6]):
        c = shrink(a[y0:y1, x0:x1], max(1, round((x1 - x0) * s)), max(1, round((y1 - y0) * s)))
        # the flame's foot: the middle of its lowest quarter stands on the wick
        low = c[int(c.shape[0] * .75):, :, 3]; fx = int((low.sum(0) * np.arange(c.shape[1])).sum() / max(1, low.sum()))
        x = i * sw + sw // 2 - fx; x = max(i * sw, min((i + 1) * sw - c.shape[1], x))
        out[fh - c.shape[0]:fh, x:x + c.shape[1]] = c
    big = max(max(b[2] - b[0], b[3] - b[1]) for b in boxes[6:]); s = (sw - 4) / big
    for i, (x0, y0, x1, y1) in enumerate(boxes[6:]):
        c = shrink(a[y0:y1, x0:x1], round((x1 - x0) * s), round((y1 - y0) * s))
        x, y = i * sw + (sw - c.shape[1]) // 2, fh + (sw - c.shape[0]) // 2
        out[y:y + c.shape[0], x:x + c.shape[1]] = c
    save(out, os.path.join(A, "flames.webp"), 88)


def tint(a, c): return np.dstack([a[..., :3] * np.array(c, np.float32), a[..., 3]])


def over(out, spr, x, y, wrap=True):
    """Lay a premultiplied picture on another at (x, y); past either side it comes back in at the other."""
    H, W = out.shape[:2]; h, w = spr.shape[:2]
    ys, xs = np.arange(h) + y, np.arange(w) + x
    ok = (ys >= 0) & (ys < H); spr = spr[ok]; ys = ys[ok]
    if wrap: xs = xs % W
    else: k = (xs >= 0) & (xs < W); spr = spr[:, k]; xs = xs[k]
    g = np.ix_(ys, xs); out[g] = spr + out[g] * (1 - spr[..., 3:] / 255)


def snow():
    """The avalanche, all of it the same drawing: a leading edge, a trailing edge (the other drawing, turned round), and an
    inside made of the edge again and again. Two depths: a wall of cloud fronts rolling one over another, right up to the
    edges of the screen, and torn clouds passing in front of it, faster. Both repeat along the flight.
    (Take 1 filled the inside with each row's mean colour: lines from side to side that read as blinds. Take 2: loose clouds
    over those lines. Take 3, this: no line anywhere.)"""
    H = 1000
    F = {n: keyed(src) for n, src in (("a", "wx_snowedge_a"), ("b", "wx_snowedge_b"))}
    pm = lambda a: np.dstack([a[..., :3] * a[..., 3:] / 255, a[..., 3]]).astype(np.float32)
    cache = {}
    def front(n, sc, flip):
        if (n, sc, flip) in cache: return cache[(n, sc, flip)]
        a = F[n][::-1] if flip else F[n]
        h = round(H * sc); cache[(n, sc, flip)] = r = pm(shrink(a, round(a.shape[1] * h / a.shape[0]), h))
        return r
    # the edges of the wall: fading, on the inside, into what rolls behind them
    for nm, n in (("lead", "a"), ("trail", "b")):
        p = front(n, 1.0, False); xs = np.nonzero((p[..., 3] > 8).any(0))[0]; p = p[:, :xs.max() + 4]
        u = np.clip((np.arange(p.shape[1]) / p.shape[1] - .26) / .26, 0, 1)
        n2 = cv2.GaussianBlur(np.random.default_rng(3).normal(size=(H, p.shape[1])).astype(np.float32), (0, 0), 34); n2 = n2 / np.abs(n2).max() * .22
        p = p * np.clip(u[None] * 1.44 - .22 + n2, 0, 1)[..., None]
        s_ = smear(np.dstack([p[..., :3] / np.maximum(p[..., 3:] / 255, 1e-3), p[..., 3]]), 16, "x")
        q = np.dstack([p[..., :3] / np.maximum(p[..., 3:] / 255, 1e-3), p[..., 3]])
        q = np.where(np.arange(q.shape[1])[None, :, None] > q.shape[1] * .6, q * .7 + s_ * .3, q)
        if nm == "trail": q = q[:, ::-1]
        save(q, os.path.join(A, "x", f"snow_{nm}.webp"), 84)
        save(shrink(q, round(q.shape[1] * .62), round(H * .62)), os.path.join(A, "x", f"snow_{nm}_m.webp"), 80)
    # the wall behind: fronts stacked from right to left, each throwing its shadow on the one it rolls over
    W = 1900; rng = np.random.default_rng(21)
    N = 7; items = []
    for i in range(N):
        sc = rng.uniform(1.0, 1.3); items.append((W * i / N + rng.uniform(-40, 40), "ab"[i % 2], sc, bool(rng.integers(2)), rng.uniform(0, 1), i))
    tones = [(1, 1, 1), (.84, .86, .97), (.95, .96, 1), (.78, .81, .95), (1, 1, 1), (.88, .9, .98), (.92, .93, 1)]
    out = np.zeros((H, W * 4, 4), np.float32)          # (four turns long, right to left; the third is cut out: each front lies over
    for rep in range(4, -2, -1):                       #  its right-hand neighbour all the way round, so it repeats without a seam)
        for x, n, sc, fl, oy, i in sorted(items, key=lambda q: -q[0]):
            p = tint(front(n, sc, fl), tones[i]); y = -int((p.shape[0] - H) * oy); X_ = int(x) + rep * W - round(p.shape[1] * .62)
            if X_ > W * 3 + 60 or X_ + p.shape[1] < W: continue
            sh = cv2.GaussianBlur(np.roll(p[..., 3], 26, 1), (0, 0), 17) * .5
            over(out, np.dstack([sh[..., None] / 255 * np.array([78, 84, 148]), sh]), X_, y, False)
            over(out, p, X_, y, False)
    out = out[:, W * 2:W * 3]
    assert out[..., 3].min() > 250
    Image.fromarray(np.clip(out[..., :3], 0, 255).astype(np.uint8)).save(os.path.join(RAW, "_snow_body_full.png"))      # (wisps() cuts from it)
    save(shrink(out[..., :3], round(W * .72), round(H * .72)), os.path.join(A, "x", "snow_body.webp"), 80)              # (it only ever flies past)
    save(shrink(out[..., :3], round(W * .5), round(H * .5)), os.path.join(A, "x", "snow_body_m.webp"), 78)


def wisps():
    """What passes in front of the avalanche's inside (snow() first)."""
    H = 1000
    body = np.asarray(Image.open(os.path.join(RAW, "_snow_body_full.png")).convert("RGB")).astype(np.float32)
    # torn drifts in front of it: heads of piled-up lobes cut from the same drawing (its inside, where the clouds are thickest),
    # inked round again, their tails blown thin behind them
    W2 = 1700; out = np.zeros((H, W2, 4), np.float32); rng = np.random.default_rng(8)
    for i, fy in enumerate([.12, .64, .36, .88, .22, .72, .5]):
        cw, ch = int(rng.uniform(330, 600)), int(rng.uniform(150, 270)); pad = 40
        m = np.zeros((ch + 2 * pad, cw + 2 * pad), np.uint8)
        for k in range(13):                                          # the head: lobes crowding to the right, smaller toward the tail
            t = k / 12; r = ch * (.17 + .2 * t) * rng.uniform(.8, 1.15)
            cv2.circle(m, (int(pad + cw * (.3 + .55 * t)), int(pad + ch * (.5 + rng.uniform(-.34, .34) * (1 - .4 * t)))), int(r), 1, -1)
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); edge = max(cs, key=len)[:, 0]     # small lobes all along its edge
        q = 0
        while q < len(edge):
            r = ch * rng.uniform(.07, .14); cv2.circle(m, tuple(int(v) for v in edge[q]), int(r), 1, -1); q += int(r * 1.5)
        m = m.astype(np.float32); hh, ww = m.shape
        # its drawing: the brightest stretch of the wall that size, lit more than what it passes
        L = cv2.blur(np.concatenate([body, body[:, :ww]], 1).mean(-1), (ww, hh)); best = L[hh // 2:H - hh // 2, ww // 2 + (i * 270) % 1500: ww // 2 + (i * 270) % 1500 + 380]
        y_, x_ = np.unravel_index(np.argmax(best), best.shape); X0 = x_ + (i * 270) % 1500; t = np.take(body[y_:y_ + hh], np.arange(X0, X0 + ww) % body.shape[1], axis=1)
        ink = np.clip((t.mean(-1, keepdims=True) - 95) / 80, 0, 1)      # (the snow lit, its ink left black)
        t = np.clip(255 - (255 - t) * (1 - ink * [.42, .2, .32][i % 3]), 0, 255)
        soft = cv2.GaussianBlur(m, (0, 0), 1.1); line = np.clip(cv2.GaussianBlur(cv2.dilate((m > .5).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32) - cv2.erode((m > .5).astype(np.uint8), np.ones((5, 5), np.uint8)), (0, 0), .8) * 1.4, 0, 1)
        n2 = cv2.GaussianBlur(rng.normal(size=(hh, ww)).astype(np.float32), (0, 0), sigmaX=60, sigmaY=5); n2 /= np.abs(n2).max()
        xx = np.arange(ww)[None] / ww; tail = np.clip((xx - .16 + n2 * .16) / .2, 0, 1)
        line *= np.clip((xx - .34) / .1, 0, 1)
        al = np.clip(soft * tail, 0, 1); c = np.dstack([(t[..., :3] * (1 - line[..., None]) + np.array([26, 32, 74]) * line[..., None]) * al[..., None], al * 255])
        sh = cv2.GaussianBlur(al, (0, 0), 14) * 120
        X_, Y_ = int(W2 * i / 7 + rng.uniform(-30, 30)), int(H * fy - hh / 2)
        over(out, np.dstack([sh[..., None] / 255 * np.array([70, 76, 140]), sh]), X_ + 16, Y_ + 18); over(out, c.astype(np.float32), X_, Y_)
    save(shrink(np.dstack([out[..., :3] / np.maximum(out[..., 3:] / 255, 1e-3), out[..., 3]]), round(W2 * .72), round(H * .72)), os.path.join(A, "x", "snow_wisps.webp"), 78)


def nog():
    W = 1600
    a = keyed("wx_nog_b"); a = shrink(a, W, round(a.shape[0] * W / a.shape[1])); H = a.shape[0]
    soft = smear(a, 22, "y"); q = .7
    p = np.dstack([a[..., :3] * a[..., 3:] / 255, a[..., 3:]]) * q + np.dstack([soft[..., :3] * soft[..., 3:] / 255, soft[..., 3:]]) * (1 - q)
    a = np.dstack([p[..., :3] / np.maximum(p[..., 3:] / 255, 1e-3), p[..., 3]])
    cut = int(H * .5)
    M = a[cut - 60:cut + 60, :, :3].mean(0)
    M = cv2.GaussianBlur(M[None], (0, 0), sigmaX=5)[0]
    n = 500
    rng = np.random.default_rng(3)
    var = cv2.GaussianBlur(rng.normal(size=(n * 3, W)).astype(np.float32), (0, 0), sigmaX=2.2, sigmaY=80)[n:2 * n]; var = var / np.abs(var).max() * 20
    fade = np.clip(np.minimum(np.arange(n), n - 1 - np.arange(n)) / 80, 0, 1)[:, None]
    body = M[None] + (var * fade)[..., None] * np.array([1, .95, .75])
    f = 220; u = np.linspace(0, 1, f)[:, None, None]
    top, low = a[:cut].copy(), a[cut:].copy()
    low[:f, :, :3] = M[None] * (1 - u) + low[:f, :, :3] * u; low[:f, :, 3] = 255
    top[-f:, :, :3] = top[-f:, :, :3] * (1 - u) + M[None] * u; top[-f:, :, 3] = np.maximum(top[-f:, :, 3], 255 * u[..., 0])
    ys = np.nonzero((a[..., 3] > 8).any(1))[0]; top = top[max(0, ys.min() - 2):]; low = low[:ys.max() + 4 - cut]
    save(low, os.path.join(A, "x", "nog_lead.webp"), 84)
    save(top, os.path.join(A, "x", "nog_trail.webp"), 84)
    save(body, os.path.join(A, "x", "nog_body.webp"), 84)


def gate():
    a = raw("wx_gate_a").astype(np.float32); H, W = a.shape[:2]
    # the seam: the darkest upright line near the middle
    col = a[int(H * .1):int(H * .9), int(W * .46):int(W * .54)].mean((0, 2)); sx = int(W * .46) + int(np.argmin(cv2.GaussianBlur(col[None], (0, 0), 3)[0]))
    half = min(sx, W - sx); a = a[:, sx - half:sx + half]
    w = 1920; a = shrink(a, w, round(a.shape[0] * w / a.shape[1]))
    save(a, os.path.join(A, "x", "gate.webp"), 82)
    s = smear(a, 110, "x"); save(shrink(s, w // 2, round(a.shape[0] / 2)), os.path.join(A, "x", "gate_mb.webp"), 78)


def lid():
    a = raw("wx_lid_b").astype(np.float32); H, W = a.shape[:2]
    a = a[int(H * .028):int(H * .965), int(W * .022):int(W * .978)]
    w = 1920; a = shrink(a, w, round(a.shape[0] * w / a.shape[1]))
    save(a, os.path.join(A, "x", "lid.webp"), 82)
    s = smear(a, 90, "y"); save(shrink(s, w // 2, round(a.shape[0] / 2)), os.path.join(A, "x", "lid_mb.webp"), 78)


def chain():
    a = keyed("wx_chain_b"); a[..., 0] = np.minimum(a[..., 0], a[..., 1] * 1.6 + 6); a[..., 2] = np.minimum(a[..., 2], a[..., 1] * 1.25 + 6); ys = np.nonzero((a[..., 3] > 60).any(1))[0]; a = a[ys.min():ys.max() + 1]
    # one repeat of two links, found by laying the chain over itself
    g = a[..., 3] / 255 * a[..., :3].mean(-1); W = a.shape[1]; best = None
    for p in range(120, 900):
        d = np.abs(g[:, 400:400 + W - 400 - 900] - g[:, 400 + p:400 + p + W - 400 - 900]).mean()
        if best is None or d < best[0] - .3: best = (d, p)
    p = best[1]; ov = 24; u = np.linspace(0, 1, ov)[None, :, None]; x = 700
    t = a[:, x:x + p].copy(); t[:, :ov] = a[:, x + p:x + p + ov] * (1 - u) + t[:, :ov] * u
    h = 128; t = shrink(t, round(p * h / a.shape[0]), h)
    print("chain period", p, "of", W)
    pad = 48
    c = np.zeros((h + 2 * pad, t.shape[1], 4), np.float32); c[pad:-pad] = t
    save(c, os.path.join(A, "x", "chain.webp"), 88)
    save(smear(c, 70, "y"), os.path.join(A, "x", "chain_mb.webp"), 82)


FLAKES = [(14, 3, 114, 125), (142, 6, 108, 120), (260, 3, 116, 125), (389, 4, 114, 123), (11, 132, 111, 118), (140, 135, 106, 112), (261, 133, 114, 116), (391, 135, 111, 112),
          (10, 259, 115, 107), (133, 266, 115, 93), (258, 259, 119, 100), (385, 268, 121, 94), (18, 396, 94, 80), (135, 403, 109, 71), (267, 391, 96, 90), (394, 396, 103, 83)]   # flakes.webp


def scatter(W, H, sprites, n, size, seed, axis, streak):
    """A sheet of small drawn things already in flight: each turned at random, smeared along the way it flies (a sharp head,
    a long tail), no two alike, wrapped so the sheet repeats along the flight."""
    rng = np.random.default_rng(seed); out = np.zeros((H, W, 4), np.float32)
    for i in range(n):
        spr = sprites[rng.integers(len(sprites))]
        s = size[0] + (size[1] - size[0]) * rng.random() ** 1.8
        h, w = spr.shape[:2]; k = s / max(h, w)
        q = np.dstack([spr[..., :3] * spr[..., 3:] / 255, spr[..., 3]]).astype(np.float32)
        L = int(s * streak * (.7 + .6 * rng.random())) + 1; R = int(s * 1.5) // 2 * 2 + 2 * L + 4
        M = cv2.getRotationMatrix2D((w / 2, h / 2), rng.random() * 360, k); M[:, 2] += R / 2 - np.array([w / 2, h / 2])
        c = cv2.warpAffine(q, M, (R, R), flags=cv2.INTER_AREA)
        ker = np.ones((1, L) if axis == "x" else (L, 1), np.float32) / L
        c = np.maximum(c * .0, cv2.filter2D(c, -1, ker)) * .75 + c * .55
        c = np.clip(c, 0, 255); c[..., 3] = np.maximum(c[..., 3], c[..., :3].max(-1))
        x, y = int(rng.integers(0, W)), int(rng.integers(0, H))
        if axis == "x": xs, ys = (np.arange(R) + x) % W, np.arange(R) + y - R // 2
        else: xs, ys = np.arange(R) + x - R // 2, (np.arange(R) + y) % H
        ok = (ys >= 0) & (ys < H) if axis == "x" else (xs >= 0) & (xs < W)
        if axis == "x": ys = ys[ok]; c = c[ok]
        else: xs = xs[ok]; c = c[:, ok]
        g = np.ix_(ys, xs); a = c[..., 3:] / 255
        out[g] = c + out[g] * (1 - a)
    return np.dstack([out[..., :3] / np.maximum(out[..., 3:] / 255, 1e-3), out[..., 3]])


def fields():
    F = np.asarray(Image.open(os.path.join(ROOT, "art", "slayride", "flakes.webp")).convert("RGBA")).astype(np.float32)
    F[..., :3] = F[..., :3] * .55 + 255 * .45
    sp = [F[y:y + h, x:x + w] for x, y, w, h in FLAKES]
    save(scatter(1400, 1000, sp, 150, (9, 34), 5, "x", 1.3), os.path.join(A, "x", "snow_field.webp"), 74)
    n = scatter(1400, 1000, sp[8:], 13, (60, 130), 9, "x", .8); n = np.dstack([n[..., :3], n[..., 3] * .8])
    q = np.dstack([n[..., :3] * n[..., 3:] / 255, n[..., 3]]).astype(np.float32); q = cv2.GaussianBlur(q, (0, 0), 4)   # (out of focus: right in front of the camera)
    save(shrink(np.dstack([q[..., :3] / np.maximum(q[..., 3:] / 255, 1e-3), q[..., 3]]), 700, 500), os.path.join(A, "x", "snow_near.webp"), 70)
    # the nog: drops and nutmeg, cut from its own drawing's top edge
    a = keyed("wx_nog_b", 0); top = a[:int(a.shape[0] * .24)]
    k, lab, st, _ = cv2.connectedComponentsWithStats((top[..., 3] > 90).astype(np.uint8), 8)
    dr = [top[st[i, 1]:st[i, 1] + st[i, 3], st[i, 0]:st[i, 0] + st[i, 2]].copy() for i in range(1, k) if 120 < st[i, 4] < 9000]
    print("nog drops:", len(dr))
    speck = np.zeros((40, 40, 4), np.float32); cv2.ellipse(speck, (20, 20), (13, 9), 20, 0, 360, (96, 52, 22, 255), -1, cv2.LINE_AA)
    save(scatter(1200, 1000, dr, 34, (12, 46), 4, "y", 1.6), os.path.join(A, "x", "nog_field.webp"), 74)
    save(scatter(1200, 1000, [speck], 210, (5, 15), 6, "y", 2.4), os.path.join(A, "x", "nog_specks.webp"), 60)


def pieces():
    """The frames in flight: each frame smeared sideways (its posts slam in from the sides) and up and down (its beams, and
    the whole board dropping in), a quarter of the size - nobody sees detail in a streak."""
    src = [("base", os.path.join(ROOT, "frontend", "assets"))] + [(w, os.path.join(A, w)) for w in ("naughty", "stash")]
    for w, d in src:
        for k in ("wide", "sq"):
            a = np.asarray(Image.open(os.path.join(d, f"frame_{k}.webp")).convert("RGBA")).astype(np.float32)
            a = shrink(a, a.shape[1] // 3, a.shape[0] // 3)
            for ax in (("y",) if w == "base" else ("x", "y")):
                save(smear(a, 34, ax), os.path.join(A, w, f"frame_{k}_mb{ax}.webp"), 66)


def lengthen(t, W2, lo=.2, hi=.8):
    """Longer by repeating a run of its own calm middle, the joins cross-faded (never a stretch)."""
    W = t.shape[1]; E = W2 - W
    if E <= 0: return t if E == 0 else cutrun(t, -E, 1)
    k = int(np.ceil(E / (W * (hi - lo) * .7))); L = E // k; rest = E - L * k; ov = max(10, min(34, L // 3)); best = None
    for st in range(int(W * lo), max(int(W * lo) + 2, int(W * hi) - L - ov), 2):
        d = np.abs(t[:, st:st + ov] - t[:, st + L:st + L + ov]).mean()
        if best is None or d < best[0]: best = (d, st)
    st = best[1]; u = np.linspace(0, 1, ov)[None, :, None]; out = t[:, :st + L]
    for i in range(k):
        j = t[:, st + L:st + L + ov] * (1 - u) + t[:, st:st + ov] * u          # (out of the run's end, back into its start)
        out = np.concatenate([out, j, t[:, st + ov:st + L]], 1)
    out = np.concatenate([out, t[:, st + L:]], 1)
    return lengthen(out, W2, lo, hi) if rest > 24 else cv2.resize(out, (W2, out.shape[0]), interpolation=cv2.INTER_AREA) if rest else out


def fsplates():
    """The free-spins counter's sign in each bonus's own material, two shapes (beside the board, and long on an upright
    phone): an ice slab, a riveted iron plate, a green panel in brass. Made of pieces already drawn: the reels' blank cells,
    and NAUGHTY LIST's own sign with its lettering plated over with iron from the gate."""
    def cell(n):
        a = keyed(n); _, _, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 128).astype(np.uint8), 8)
        x, y, w, h, _ = max((q for q in st[1:]), key=lambda q: q[4]); return a[y:y + h, x:x + w]
    # the iron plate
    a = raw("wf_naughty_wide_a.v2").astype(np.float32); g = raw("wx_gate_b").astype(np.float32)
    P = np.array([(761, 404), (996, 392), (1008, 405), (1016, 391), (1256, 387), (1263, 396), (1264, 424), (1298, 452), (1314, 454), (1313, 584), (1286, 591), (1264, 612), (1259, 641),
                  (780, 657), (768, 642), (762, 612), (744, 596), (715, 590), (709, 580), (712, 466), (744, 455), (760, 430)], np.int32)
    face = np.array([(800, 430), (1230, 418), (1240, 448), (1274, 486), (1274, 566), (1236, 596), (1228, 618), (806, 630), (798, 604), (756, 570), (754, 488), (792, 458)], np.int32)
    H, W = a.shape[:2]
    iron = np.concatenate([g[492:738, 462:770], g[492:738, 462:770][:, ::-1][:, 2:270]], 1)         # one sheet, mirrored on at its end
    src = np.zeros_like(a); y0, x0 = 402, 735; src[y0:y0 + iron.shape[0], x0:x0 + iron.shape[1]] = iron
    m = np.zeros((H, W), np.uint8); cv2.fillPoly(m, [face], 1); m = cv2.GaussianBlur(cv2.erode(m, np.ones((9, 9), np.uint8)).astype(np.float32), (0, 0), 3.5)[..., None]
    src = src * .82 + np.array([10, 10, 16])
    a = a * (1 - m) + src * m
    al = np.zeros((H, W), np.uint8); cv2.fillPoly(al, [P], 255); ln = np.zeros((H, W), np.uint8); cv2.polylines(ln, [P], True, 255, 7, cv2.LINE_AA)
    af = np.maximum(cv2.GaussianBlur(al.astype(np.float32), (0, 0), .7), ln); lf = (ln / 255.)[..., None]
    a = a * (1 - lf) + np.array([12, 10, 14]) * lf
    b = (704, 382, 1319, 663); plate = np.dstack([a, af])[b[1] - 12:b[3] + 24, b[0]:b[2]].astype(np.float32)
    # (the sign hangs a little askew in the frame: levelled, up and down only, so its edge can be lengthened)
    pm = np.dstack([plate[..., :3] * plate[..., 3:] / 255, plate[..., 3]]); k_ = 17 / 495
    pm = cv2.warpAffine(pm, np.array([[1, 0, 0], [k_, 1, 0]], np.float32), (pm.shape[1], pm.shape[0]), flags=cv2.INTER_CUBIC); pm = np.clip(pm, 0, 255)
    plate = np.dstack([pm[..., :3] / np.maximum(pm[..., 3:] / 255, 1e-3), pm[..., 3]]); ys = np.nonzero((plate[..., 3] > 60).any(1))[0]; plate = plate[ys.min():ys.max() + 1]
    kinds = {"snowed": cell("wt_snowed_b"), "naughty": plate, "stash": cell("wt_stash_b")}
    for w, t in kinds.items():
        for nm, hh, asp in (("a", 216, 2.1), ("b", 200, 3.45)):
            q = shrink(t, round(t.shape[1] * hh / t.shape[0]), hh); q = lengthen(q, round(hh * asp), *((.56, .86) if w == "naughty" else (.2, .8)))
            save(q, os.path.join(A, w, f"fs_{nm}.webp"), 88)
    c = np.asarray(Image.open(os.path.join(A, "x", "chain.webp")).convert("RGBA")).astype(np.float32)[48:-48]
    c = np.rot90(c).copy(); save(shrink(c, 30, round(c.shape[0] * 30 / c.shape[1])), os.path.join(A, "naughty", "chain_v.webp"), 90)


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else ["tiles", "flames", "snow", "wisps", "nog", "gate", "lid", "chain", "fields", "pieces", "fsplates"]
    for n in only: globals()[n]()
