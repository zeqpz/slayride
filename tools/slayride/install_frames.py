"""Fit the generated Slay Ride board frames (art/slayride/raw/frame_{sq,wide}.png: candy-cane beams, gold chain, holly,
a red enamel logo plaque on the top) to the board's two glass shapes, and write frontend/assets/frame_{sq,wide}.webp +
.json, and the page's --fo-* (the opening) and --sg-* (the logo plaque) in index.html, as fractions of the picture.

The inside of a generated frame is transparent but never exactly the glass's aspect: the picture is stretched on one
axis until its opening is (a few % at most), then trimmed to the frame's ink. The plaque is found by its colour: the
red enamel face inside the gold rim, in the middle of the top border.
"""
import json, os, re
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHAPES = {'sq': 1.283, 'wide': 1.4749}
OUT_W = {'sq': 1600, 'wide': 1978}


def clean(im):
    a = np.asarray(im.getchannel('A')).astype(np.float32)
    im.putalpha(Image.fromarray(np.clip((a - 100) * 255 / 140, 0, 255).astype(np.uint8)))
    return im


def opening(im):
    """The clear opening: the transparent region joined to the picture's centre (a flood fill)."""
    m = Image.fromarray(np.where(np.asarray(im.getchannel('A')) < 24, 255, 0).astype(np.uint8)).copy()   # (Pillow 13: a numpy-backed picture ignores floodfill)
    ImageDraw.floodfill(m, (m.width // 2, m.height // 2), 128)
    ys, xs = np.nonzero(np.asarray(m) == 128)
    return np.percentile(xs, 1), np.percentile(ys, 1), np.percentile(xs, 99), np.percentile(ys, 99)


def plaque(im, top):
    """The logo plaque's red enamel face: red pixels above the opening, in the middle 60% - rows and columns where
    the red runs at least a third of its longest run (holly berries and light bulbs drop out)."""
    p = np.asarray(im).astype(np.int32)
    r, g, b, a = p[..., 0], p[..., 1], p[..., 2], p[..., 3]
    red = (a > 200) & (r > 100) & (r > 2 * g) & (r > 2 * b)
    H, W = red.shape
    red[int(top):] = False
    red[:, :int(W * .2)] = False
    red[:, int(W * .8):] = False
    rows, cols = red.sum(1), red.sum(0)
    ys, xs = np.nonzero(rows > rows.max() / 3)[0], np.nonzero(cols > cols.max() / 3)[0]
    return xs.min(), ys.min(), xs.max(), ys.max()


css = {}
for name, aspect in SHAPES.items():
    im = clean(Image.open(os.path.join(ROOT, 'art', 'slayride', 'raw', f'frame_{name}.png')).convert('RGBA'))
    im = im.crop(im.getchannel('A').point(lambda v: 255 if v > 24 else 0).getbbox())
    x0, y0, x1, y1 = opening(im)
    a0 = (x1 - x0) / (y1 - y0)
    if a0 > aspect:
        im = im.resize((im.width, round(im.height * a0 / aspect)), Image.LANCZOS)
    else:
        im = im.resize((round(im.width * aspect / a0), im.height), Image.LANCZOS)
    k = OUT_W[name] / im.width
    im = im.resize((OUT_W[name], round(im.height * k)), Image.LANCZOS)
    x0, y0, x1, y1 = opening(im)
    W, H = im.size
    op = [round(x0 / W, 5), round(y0 / H, 5), round(x1 / W, 5), round(y1 / H, 5)]
    sx0, sy0, sx1, sy1 = plaque(im, y0)
    sg = [round(sx0 / W, 5), round(sy0 / H, 5), round(sx1 / W, 5), round(sy1 / H, 5)]
    im.save(os.path.join(ROOT, 'frontend', 'assets', f'frame_{name}.webp'), 'WEBP', quality=90, method=6)
    json.dump({'frame_size': [W, H], 'opening': op, 'sign': sg, 'source': 'slayride candy-cane frame (install_frames.py)'},
              open(os.path.join(ROOT, 'frontend', 'assets', f'frame_{name}.json'), 'w'))
    css[name] = (f'--fo-l: {op[0]:.5f}; --fo-t: {op[1]:.5f}; --fo-w: {op[2] - op[0]:.5f}; --fo-h: {op[3] - op[1]:.5f};',
                 f'--sg-l: {sg[0]:.5f}; --sg-t: {sg[1]:.5f}; --sg-w: {sg[2] - sg[0]:.5f}; --sg-h: {sg[3] - sg[1]:.5f};')
    print(name, (W, H), 'opening', op, 'aspect', round((x1 - x0) / (y1 - y0), 4), 'sign', sg)

p = os.path.join(ROOT, 'frontend', 'index.html')
s = open(p, encoding='utf-8', newline='').read()
fo = r'--fo-l: [.\d]+; --fo-t: [.\d]+; --fo-w: [.\d]+; --fo-h: [.\d]+;'
sgp = r'--sg-l: [.\d]+; --sg-t: [.\d]+; --sg-w: [.\d]+; --sg-h: [.\d]+;'
s, n1 = re.subn(r'(\n    )' + fo, lambda m: m.group(1) + css['sq'][0], s, count=1)
s, n2 = re.subn(r'(\n    )' + sgp, lambda m: m.group(1) + css['sq'][1], s, count=1)
s, n3 = re.subn(r':root \{ --cell-w: 150px; ' + fo + ' ' + sgp,
                lambda m: ':root { --cell-w: 150px; ' + css['wide'][0] + ' ' + css['wide'][1], s, count=1)
assert (n1, n2, n3) == (1, 1, 1), (n1, n2, n3)
open(p, 'w', encoding='utf-8', newline='').write(s)
print('index.html --fo-* / --sg-* updated')
