"""The Lighter's fire (raw art: art/slayride/jobs/e4_fire.json) -> frontend/assets/fx/fire.webp/.json

big0-15    one wide blaze, sixteen drawings: it catches, roars, dies to embers and smoke
fire0-15   a small fire of the same life, for the first contact and the cells' own edges
scorch0-3  what it leaves on a cell; ash, coal, lick: the loose bits; er0-7 how far a thing has burnt through (alpha)"""
import os, sys
import cv2
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import keying as K
from atlas import pack, ROOT
raw = lambda n: Image.open(os.path.join(ROOT, "art", "slayride", "raw", n + ".png"))


def u8(a): return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def warm(im):
    """Fire has no pink and no blue: what the key left on a rim goes to the fire's own red."""
    a = np.asarray(im).astype(np.float32).copy()
    a[..., 2] = np.minimum(a[..., 2], np.maximum(a[..., 1] * .92, a[..., 0] * .22))
    return u8(a)


def sheet(name, w, keep):
    im = K.solid(raw(name), lo=60, hi=150, holes=False); n = im.width // 4; out = []
    for i in keep:
        c = im.crop((i % 4 * n, i // 4 * n, i % 4 * n + n, i // 4 * n + n)); a = np.asarray(c).copy()
        if n == 512:                                    # (a neighbour's loose sparks at the cell's edge are not ours)
            m = cv2.dilate((a[..., 3] > 60).astype(np.uint8), np.ones((3, 3))); k, lab, st, cen = cv2.connectedComponentsWithStats(m)
            for j in range(1, k):
                x, y, ww, h, ar = st[j]
                if ar < 900 and (x < 3 or y < 3 or x + ww > n - 3 or y + h > n - 3): a[lab == j] = 0
        out.append(warm(K.fit(Image.fromarray(a, "RGBA"), w=w)))
    return out


def ragged(im, seed=3):
    """The blaze was drawn cut off flat along the ground: give it a drawn foot, a wavy inked edge."""
    a = np.asarray(im).copy(); h, w = a.shape[:2]; r = np.random.default_rng(seed)
    x = np.arange(w); wave = cv2.resize(r.random((1, 15)).astype(np.float32), (w, 1), interpolation=cv2.INTER_CUBIC)[0]
    foot = np.array([np.where(a[:, i, 3] > 90)[0].max() if (a[:, i, 3] > 90).any() else 0 for i in x]); base = np.percentile(foot[foot > 0], 60)
    cut = np.minimum(foot, base) - 2 - 15 * wave; yy = np.arange(h)[:, None]
    a[..., 3] = np.where(yy > cut, 0, a[..., 3]); ink = (yy > cut - 3.6) & (yy <= cut) & (a[..., 3] > 60); a[ink, :3] = (38, 12, 8)
    return Image.fromarray(a, "RGBA")


def erode(n=112, steps=8):
    r = np.random.default_rng(4); f = np.zeros((n, n))
    for s, w in ((5, 1), (10, .6), (22, .35)):
        f += w * cv2.resize(r.random((s, s)).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC)
    f = (f - f.min()) / (f.max() - f.min()); yy, xx = np.mgrid[:n, :n]
    f = f * .75 + .25 * np.clip(yy / n, 0, 1)            # it goes from the top down: heat climbs
    q = np.quantile(f, np.linspace(.10, 1, steps)); out = {}
    for i in range(steps):
        a = np.clip((q[i] - f) * 26 + .5, 0, 1) if i < steps - 1 else np.ones((n, n))
        out[f"er{i}"] = u8(np.dstack([np.full((n, n), 255)] * 3 + [a * 255]))
    return out


if __name__ == "__main__":
    P = {}
    for i, c in enumerate(sheet("e4_flame2_a", 372, range(16))): P[f"big{i}"] = ragged(c, i % 3) if i < 13 else c
    for i, c in enumerate(sheet("e4_flame_a", 236, range(16))): P[f"fire{i}"] = c
    s = K.solid(raw("e4_scorch_a"), lo=150, hi=235)       # (soot fades into the key: only the soot itself, its rim gone to ink)
    q = np.asarray(s).astype(np.float32).copy(); t = np.clip((q[..., 3:] / 255 - .75) * 4, 0, 1); q[..., :3] = q[..., :3] * t + np.array([26, 17, 14]) * (1 - t)
    g = (q[..., 1] > q[..., 0]) | (q[..., 2] > q[..., 0] * 1.1); q[g, :3] = q[g, :3].mean(-1, keepdims=True) * .6; s = u8(q)
    ps = K.parts(s, join=15); top = [p for p in ps if p[1][3] > 330][:4]
    for i, (c, b) in enumerate(top):
        x, y, w, h = b; cx, cy = x + w // 2, y + h // 2; P[f"scorch{i}"] = K.fit(s.crop((cx - 310, cy - 290, cx + 310, cy + 290)), w=190)
    low = sorted([p for p in ps if p[1][1] > 950 and p[1][3] > 90], key=lambda p: p[1][0]); print([p[1] for p in low])
    for i, (c, b) in enumerate(low): P[(["ash"] * 4 + ["coal"] * 3 + ["lick"] * 3)[i] + str([0, 1, 2, 3, 0, 1, 2, 0, 1, 2][i])] = K.fit(c, h=[34, 34, 34, 34, 22, 22, 22, 46, 46, 46][i])
    P.update(erode())
    n = 160; yy, xx = np.mgrid[:n, :n]; q = np.hypot(xx - n / 2 + .5, yy - n / 2 + .5) / (n / 2)
    a = np.clip(1 - q, 0, 1) ** 2 * 170 + (np.random.default_rng(1).random((n, n)) - .5) * 1.6
    P["glow"] = u8(np.dstack([np.full((n, n), v) for v in (255, 120, 30)] + [np.where(q < 1, a, 0)]))
    pack("fire", P, 2048)
