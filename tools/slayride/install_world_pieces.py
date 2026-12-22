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


def snow():
    """The avalanche: a leading edge, a body of nothing but speed, a trailing edge (the other drawing, turned round)."""
    H = 1080
    pic = {}
    for nm, src in (("lead", "wx_snowedge_a"), ("trail", "wx_snowedge_b")):
        a = keyed(src); a = shrink(a, round(a.shape[1] * H / a.shape[0]), H)
        soft = smear(a, 46, "x")
        q = .62                                                 # mostly the drawing, with its own streak drawn out behind it
        p = np.dstack([a[..., :3] * a[..., 3:] / 255, a[..., 3:]]) * q + np.dstack([soft[..., :3] * soft[..., 3:] / 255, soft[..., 3:]]) * (1 - q)
        pic[nm] = np.dstack([p[..., :3] / np.maximum(p[..., 3:] / 255, 1e-3), p[..., 3]])
    # the body: every row one long streak (the row's own mean at the drawings' solid end), a little uneven along its length
    L = pic["lead"][:, :120, :3].mean(1); T = pic["trail"][:, :120, :3].mean(1)
    n = 640
    rng = np.random.default_rng(7)
    var = cv2.GaussianBlur(rng.normal(size=(H, n * 3)).astype(np.float32), (0, 0), sigmaX=70, sigmaY=1.1)[:, n:2 * n]
    var = var / np.abs(var).max() * 26
    fade = np.clip(np.minimum(np.arange(n), n - 1 - np.arange(n)) / 90, 0, 1)
    body = L[:, None] + (var * fade)[..., None] * np.array([1, .96, .8])
    for nm in ("lead", "trail"):
        p = pic[nm]; w = 260; u = (np.linspace(0, 1, w) ** 1.2)[None, :, None]
        p[:, :w, :3] = L[:, None] * (1 - u) + p[:, :w, :3] * u; p[:, :w, 3] = np.maximum(p[:, :w, 3], 255 * (1 - u[..., 0] * .999)); p[:, :40, 3] = 255
        xs = np.nonzero((p[..., 3] > 8).any(0))[0]; pic[nm] = p[:, :xs.max() + 4]
    save(pic["lead"], os.path.join(A, "x", "snow_lead.webp"), 84)
    save(pic["trail"][:, ::-1], os.path.join(A, "x", "snow_trail.webp"), 84)
    save(body, os.path.join(A, "x", "snow_body.webp"), 84)
    for nm in ("lead", "trail"):
        p = pic[nm] if nm == "lead" else pic[nm][:, ::-1]
        save(shrink(p, round(p.shape[1] * .6), round(p.shape[0] * .6)), os.path.join(A, "x", f"snow_{nm}_m.webp"), 80)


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
    save(scatter(1400, 1000, sp, 150, (9, 34), 5, "x", 2.2), os.path.join(A, "x", "snow_field.webp"), 74)
    n = scatter(1400, 1000, sp[8:], 13, (60, 130), 9, "x", 1.6); n = np.dstack([n[..., :3], n[..., 3] * .8])
    q = np.dstack([n[..., :3] * n[..., 3:] / 255, n[..., 3]]).astype(np.float32); q = cv2.GaussianBlur(q, (0, 0), 4)   # (out of focus: right in front of the camera)
    save(shrink(np.dstack([q[..., :3] / np.maximum(q[..., 3:] / 255, 1e-3), q[..., 3]]), 700, 500), os.path.join(A, "x", "snow_near.webp"), 70)
    # inside the avalanche: whole clouds of powder tearing past (they give the white its speed while it covers the screen)
    Pf = np.asarray(Image.open(os.path.join(ROOT, "art", "slayride", "puffs.webp")).convert("RGBA")).astype(np.float32)
    rng = np.random.default_rng(12); Wp, Hp = 1500, 1000; out = np.zeros((Hp, Wp, 4), np.float32)
    boxes = [(6, 98, 394, 264), (400, 174, 400, 175), (800, 99, 400, 258), (4, 532, 396, 182), (400, 455, 400, 271), (800, 466, 400, 252)]
    for i in range(15):
        x, y, w, h = boxes[i % 6]; c = Pf[y:y + h, x:x + w]; k = rng.uniform(.5, 1.05)
        c = shrink(c, int(w * k), int(h * k)); c = np.dstack([c[..., :3], np.clip((c[..., 3] - 46) * 255 / 209, 0, 255)])     # (without the haze that fills its box)
        fe = np.minimum(np.arange(c.shape[1]), np.arange(c.shape[1])[::-1]) / 40; fv = np.minimum(np.arange(c.shape[0]), np.arange(c.shape[0])[::-1]) / 12
        c[..., 3] *= np.clip(fe, 0, 1)[None] * np.clip(fv, 0, 1)[:, None]
        c = np.pad(c, ((0, 0), (70, 70), (0, 0))); c = smear(c, 64, "x") * .6 + c * .4
        q = np.dstack([c[..., :3] * c[..., 3:] / 255, c[..., 3]]) * .9
        X, Y = int(i * Wp / 15 + rng.uniform(-40, 40)), int(rng.uniform(-60, Hp - 90)); hh, ww = q.shape[:2]
        ys = np.arange(hh) + Y; ok = (ys >= 0) & (ys < Hp); g = np.ix_(ys[ok], (np.arange(ww) + X) % Wp); q = q[ok]
        out[g] = q + out[g] * (1 - q[..., 3:] / 255)
    save(np.dstack([out[..., :3] / np.maximum(out[..., 3:] / 255, 1e-3), out[..., 3]]), os.path.join(A, "x", "snow_wisps.webp"), 70)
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


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else ["tiles", "flames", "snow", "nog", "gate", "lid", "chain", "fields", "pieces"]
    for n in only: globals()[n]()
