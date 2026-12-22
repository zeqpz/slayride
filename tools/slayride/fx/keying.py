"""Cut a generated picture off its flat magenta background (Slay Ride effects, 2026-12-22).

glass(im)   clear glass drawn in black, grey and white over magenta: the magenta IS what shows through. With a neutral
            foreground the mix solves exactly (pixel = a*g + (1-a)*key): a = 1 - (min(R,B) - G) / 255, g = G / a.
solid(im)   an opaque drawing: alpha from the distance to the key read off the border, the edge un-mixed, no fringe."""
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def key_of(a):
    e = np.concatenate([a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)])
    return np.median(e, 0)


def glass(im):
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    K = key_of(a)                                     # e.g. 253, 2, 249
    m = np.minimum(a[..., 0] / K[0], a[..., 2] / K[2]) * 255
    g = a[..., 1]
    al = np.clip(1 - (m - g) / 255, 0, 1)
    al = np.where(al < .05, 0, al)
    fg = np.clip(g / np.maximum(al, 1e-3), 0, 255)
    return Image.fromarray(np.dstack([fg, fg, fg, al * 255]).astype(np.uint8), "RGBA")


def solid(im, lo=40, hi=130, despill=True, holes=True):
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    K = key_of(a)
    d = np.sqrt(((a - K) ** 2).sum(-1))
    al = np.clip((d - lo) / (hi - lo), 0, 1)
    if holes:                                         # purple shadows inside the drawing can sit near the key: only
        bgm = al < .5                                 # what joins the outside, or is really key-coloured, is a hole
        lab, n = ndi.label(bgm)
        edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])))
        if n:
            md = ndi.mean(d, lab, range(n + 1))
            keep = np.array([(i not in edge) and md[i] > lo * .8 for i in range(n + 1)]); keep[0] = False
            al = np.where(keep[lab], 1, al)
    A = np.maximum(al, 1e-3)[..., None]
    fg = np.clip((a - (1 - al[..., None]) * K) / A, 0, 255)
    if despill:                                       # what magenta is left on the rim goes to the drawing's own grey
        rim = ndi.binary_dilation(al < .98, iterations=3) & (al > 0)
        sp = np.clip(np.minimum(fg[..., 0], fg[..., 2]) - fg[..., 1], 0, None)
        k = np.where(rim & (sp > 30), .85, 0)[..., None]
        ex = np.dstack([sp, np.zeros_like(sp), sp])
        fg = np.clip(fg - ex * k, 0, 255)
    fg = np.where(al[..., None] > 0, fg, 0)
    return Image.fromarray(np.dstack([fg, al * 255]).astype(np.uint8), "RGBA")


def parts(im, min_area=.0004, join=9):
    """The separate drawings on a sheet, as cut-outs in reading order: [(crop RGBA, (x, y, w, h))]."""
    al = np.asarray(im.getchannel("A"))
    m = cv2.dilate((al > 60).astype(np.uint8), np.ones((join, join), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for i in range(1, n):
        x, y, w, h, ar = st[i]
        if ar < min_area * al.size: continue
        c = np.asarray(im.crop((x, y, x + w, y + h))).copy()
        c[..., 3] = np.where(lab[y:y + h, x:x + w] == i, c[..., 3], 0)
        ci = Image.fromarray(c, "RGBA"); bb = ci.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
        out.append((ci.crop(bb), (x + bb[0], y + bb[1], bb[2] - bb[0], bb[3] - bb[1])))
    out.sort(key=lambda p: p[1][1] + p[1][3] / 2)      # rows by centre, then left to right
    rows = []
    for p in out:
        cy = p[1][1] + p[1][3] / 2
        if rows and cy - rows[-1][0] < rows[-1][1] * .45: rows[-1][2].append(p)
        else: rows.append([cy, max(p[1][3], 40), [p]])
    return [q for r in rows for q in sorted(r[2], key=lambda p: p[1][0])]


def defringe(im):
    """Colour under fully clear pixels copied out from the nearest solid one, so scaling never drags in black or key."""
    a = np.asarray(im).copy()
    al = a[..., 3]
    idx = ndi.distance_transform_edt(al < 200, return_distances=False, return_indices=True)
    near = a[..., :3][idx[0], idx[1]]
    a[..., :3] = np.where((al < 8)[..., None], near, a[..., :3])
    return Image.fromarray(a, "RGBA")


def fit(im, w=None, h=None):
    """Scale DOWN by one factor for both axes (premultiplied, so no fringe)."""
    k = min((w or 1e9) / im.width, (h or 1e9) / im.height)
    size = (max(1, round(im.width * k)), max(1, round(im.height * k)))
    a = np.asarray(im).astype(np.float32) / 255
    a[..., :3] *= a[..., 3:]
    r = cv2.resize(a, size, interpolation=cv2.INTER_AREA)
    r[..., :3] /= np.maximum(r[..., 3:], 1e-4)
    return Image.fromarray((np.clip(r, 0, 1) * 255 + .5).astype(np.uint8), "RGBA")
