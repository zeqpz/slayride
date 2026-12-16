"""Slay Ride transitions v3 (owner, 2026-12-16): the drawn pieces the new transitions move (index.html Trans).

  assets/trans/scroll.webp      the NAUGHTY LIST scroll (art/slayride/raw/s3_list_scroll.png), trimmed to its ink
  assets/trans/scroll_zb.webp   the same scroll ZOOM-smeared toward the point the camera rushes into (FOCUS): faded in
                                while the rush is fast (the rule: a moving picture's blur is a smeared copy, never a
                                CSS filter)
  assets/trans/wrap_mbv.webp    the gift wrap smeared DOWN its fall (it drops onto the screen)

    .venv/Scripts/python.exe tools/slayride/trans_v3.py
"""
import os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T = os.path.join(ROOT, 'frontend', 'assets', 'trans')
FOCUS = (.5, .3)   # index.html listNow: the rush's transform-origin on the scroll


def premul(a):
    a = a.astype(np.float32)
    a[..., :3] *= a[..., 3:4] / 255
    return a


def unpremul(a):
    out = a.copy()
    al = np.maximum(a[..., 3:4], 1e-3)
    out[..., :3] = np.where(a[..., 3:4] > .5, a[..., :3] * 255 / al, 0)
    return out.clip(0, 255).astype(np.uint8)


def main():
    sc = Image.open(os.path.join(ROOT, 'art', 'slayride', 'raw', 's3_list_scroll.png')).convert('RGBA')
    sc = sc.crop(sc.getbbox())
    sc = sc.resize((1000, round(1000 * sc.height / sc.width)), Image.LANCZOS)
    sc.save(os.path.join(T, 'scroll.webp'), 'WEBP', quality=88, method=6, alpha_quality=90)
    # the zoom smear: the scroll at growing scales about FOCUS, averaged (premultiplied), the newest weighing most
    W, H = sc.size
    fx, fy = FOCUS[0] * W, FOCUS[1] * H
    acc = np.zeros((H, W, 4), np.float32); tw = 0
    n = 18
    for i in range(n):
        s = 1 + .42 * i / (n - 1)
        im = sc.resize((round(W * s), round(H * s)), Image.BILINEAR)
        ox, oy = round(fx - fx * s), round(fy - fy * s)
        cv = Image.new('RGBA', (W, H), (0, 0, 0, 0)); cv.paste(im, (ox, oy))
        w = 1 - .6 * i / (n - 1)
        acc += premul(np.asarray(cv)) * w; tw += w
    Image.fromarray(unpremul(acc / tw), 'RGBA').save(os.path.join(T, 'scroll_zb.webp'), 'WEBP', quality=80, method=6, alpha_quality=80)
    # the wrap smeared along a fall: each row the average of the rows above it (a one-sided box, 9 % of its height)
    wr = np.asarray(Image.open(os.path.join(T, 'wrap.webp')).convert('RGB')).astype(np.float32)
    L = round(wr.shape[0] * .09)
    c = np.cumsum(np.pad(wr, ((L, 0), (0, 0), (0, 0)), mode='edge'), axis=0)
    sm = (c[L:] - np.vstack([np.zeros((1,) + c.shape[1:]), c[:-L - 1]])[:c.shape[0] - L]) / (L + 1)
    Image.fromarray(sm.clip(0, 255).astype(np.uint8)).save(os.path.join(T, 'wrap_mbv.webp'), 'WEBP', quality=78, method=6)
    for n_ in ['scroll.webp', 'scroll_zb.webp', 'wrap_mbv.webp']:
        p = os.path.join(T, n_); print(n_, Image.open(p).size, os.path.getsize(p))


if __name__ == '__main__':
    main()
