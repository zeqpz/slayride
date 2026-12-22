"""Shared picture work for the layered scenes: registering an edited take back onto its master, keying flat magenta,
finding the separate pieces on a cut-out sheet, and packing an atlas. Uniform scale only: nothing is ever stretched."""
import cv2, numpy as np
from PIL import Image

W, H = 3840, 2160                       # the plate space every scene is described in


def load(path, size=(W, H)):
    """A picture as float32 RGB(A) 0..1, scaled evenly to cover `size` and cropped to it from the middle."""
    im = Image.open(path)
    if size:
        s = max(size[0] / im.width, size[1] / im.height)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        x, y = (im.width - size[0]) // 2, (im.height - size[1]) // 2
        im = im.crop((x, y, x + size[0], y + size[1]))
    return np.asarray(im, np.float32) / 255


def save(a, path, **kw):
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(path, **kw)


def register(src, ref, mask=None, n=9000):
    """Warp `src` onto `ref` (ORB + RANSAC, rotation / even scale / shift only). Returns the picture and the fit."""
    g = lambda a: (cv2.cvtColor((a[..., :3] * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY))
    orb = cv2.ORB_create(n, fastThreshold=8)
    m = None if mask is None else (mask * 255).astype(np.uint8)
    ka, da = orb.detectAndCompute(g(src), m); kb, db = orb.detectAndCompute(g(ref), m)
    ms = sorted(cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(da, db), key=lambda q: q.distance)[:2500]
    A = np.float32([ka[q.queryIdx].pt for q in ms]); B = np.float32([kb[q.trainIdx].pt for q in ms])
    M, inl = cv2.estimateAffinePartial2D(A, B, method=cv2.RANSAC, ransacReprojThreshold=2.0)
    fit = dict(scale=round(float(np.hypot(M[0, 0], M[1, 0])), 5), dx=round(float(M[0, 2]), 2), dy=round(float(M[1, 2]), 2), inliers=int(inl.sum()), of=len(ms))
    return cv2.warpAffine(src, M, (ref.shape[1], ref.shape[0]), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), fit


def key(path, size=None, lo=.2, hi=.62):
    """Cut a drawing off its flat magenta: RGBA float, edges un-mixed from the key so no pink rim is left."""
    a = load(path, size)[..., :3]
    e = np.concatenate([a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)])
    bg = np.median(e, 0)
    al = np.clip((np.linalg.norm(a - bg, axis=2) - lo) / (hi - lo), 0, 1)
    fg = np.where(al[..., None] > .02, (a - (1 - al[..., None]) * bg) / np.maximum(al[..., None], .02), 0)
    # what is still pinker than the paint near an edge is the key shining through soft ink: take that much out of red and blue
    near = cv2.dilate((al < .985).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    pink = np.clip(np.minimum(fg[..., 0], fg[..., 2]) - fg[..., 1] - .045, 0, 1) * near
    fg = np.clip(fg - pink[..., None] * np.array([1, 0, 1], np.float32), 0, 1)
    return np.dstack([fg, al]).astype(np.float32)


def pieces(rgba, min_share=.004, join=9):
    """The separate drawings on a sheet, reading order: [(x, y, w, h, mask)]"""
    m = (rgba[..., 3] > .3).astype(np.uint8)
    d = cv2.dilate(m, np.ones((join, join), np.uint8))
    n, lab, st, c = cv2.connectedComponentsWithStats(d, connectivity=8)
    big = max(st[1:, 4]); out = []
    for i in range(1, n):
        if st[i, 4] < big * min_share: continue
        x, y, w, h = st[i, :4]; out.append((int(x), int(y), int(w), int(h), lab == i))
    rows = []
    for p in sorted(out, key=lambda p: p[1] + p[3] / 2):
        if rows and p[1] + p[3] / 2 < rows[-1][0][1] + rows[-1][0][3]: rows[-1].append(p)
        else: rows.append([p])
    return [p for r in rows for p in sorted(r, key=lambda p: p[0])]


def cut(rgba, p, pad=6):
    x, y, w, h, m = p; H0, W0 = rgba.shape[:2]
    x0, y0, x1, y1 = max(0, x - pad), max(0, y - pad), min(W0, x + w + pad), min(H0, y + h + pad)
    a = rgba[y0:y1, x0:x1].copy(); a[..., 3] *= m[y0:y1, x0:x1]
    return a


def fit(a, scale):
    """Scale evenly (premultiplied, so no dark or light fringe)"""
    q = a.copy(); q[..., :3] *= q[..., 3:]
    w, h = max(1, round(a.shape[1] * scale)), max(1, round(a.shape[0] * scale))
    q = np.clip(cv2.resize(q, (w, h), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC), 0, 1)
    q[..., :3] = np.where(q[..., 3:] > .003, q[..., :3] / np.maximum(q[..., 3:], .003), 0)
    return np.clip(q, 0, 1)


def over(dst, src, x, y, op=1.0):
    """src RGBA over dst (RGB or RGBA) at integer x, y"""
    H0, W0 = dst.shape[:2]; h, w = src.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W0, x + w), min(H0, y + h)
    if x1 <= x0 or y1 <= y0: return dst
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]; a = s[..., 3:] * op; d = dst[y0:y1, x0:x1]
    if dst.shape[2] == 4:
        oa = a + d[..., 3:] * (1 - a)
        d[..., :3] = np.where(oa > 1e-4, (s[..., :3] * a + d[..., :3] * d[..., 3:] * (1 - a)) / np.maximum(oa, 1e-4), 0); d[..., 3:] = oa
    else: d[...] = s[..., :3] * a + d * (1 - a)
    return dst


def pack(items, width, pad=4):
    """Shelf-pack [(name, rgba)]: returns the atlas and {name: [x, y, w, h]}"""
    rects, x, y, sh = {}, pad, pad, 0
    for n, a in sorted(items, key=lambda q: -q[1].shape[0]):
        h, w = a.shape[:2]
        if x + w + pad > width: x, y, sh = pad, y + sh + pad, 0
        rects[n] = [x, y, w, h]; x += w + pad; sh = max(sh, h)
    H0 = y + sh + pad
    A = np.zeros((H0, width, 4), np.float32)
    for n, a in items: x, y, w, h = rects[n]; A[y:y + h, x:x + w] = a
    return A, rects


def bleed(a, n=6):
    """Spread the colour of the drawing's edge into the clear pixels round it (no dark fringe when the GPU filters)"""
    rgb, al = a[..., :3].copy(), a[..., 3]; known = (al > .02).astype(np.float32); rgb *= known[..., None]
    for _ in range(n):
        s = cv2.blur(rgb, (3, 3)); k = cv2.blur(known, (3, 3)); new = (known == 0) & (k > 0)
        rgb[new] = s[new] / k[new][:, None]; known[new] = 1
    return np.dstack([rgb, al])


def recolour(a, lo, hi):
    """White snow drawn in lilac and ink, moved into another world's light: dark to `lo`, light to `hi`, by its own value"""
    v = (a[..., :3] @ np.float32([.3, .59, .11]))[..., None]; lo, hi = np.float32(lo), np.float32(hi)
    return np.dstack([lo + (hi - lo) * np.clip(v, 0, 1) ** 1.05, a[..., 3]]).clip(0, 1)
