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


def keyed(n):
    fg, al = key(raw(n))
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


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else ["tiles", "flames", "snow", "nog", "gate", "lid", "chain"]
    for n in only: globals()[n]()
