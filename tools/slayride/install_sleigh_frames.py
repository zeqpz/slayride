"""Fit the sleigh-top board frames (art/slayride/raw/frame_{wide,sq}_sleigh.png, art/slayride/jobs/b13_sleigh_frame.json:
the candy-cane posts, chain and bottom beam, and a top border rebuilt as the side of Santa's sleigh, its load bed left
empty) to the board's two glass shapes, and find where Santa's four sacks ride in it.

  .venv/Scripts/python.exe tools/slayride/install_sleigh_frames.py

Owner, 2026-12-14: "We want the bags to be sitting ontop of the board on all screens ... remake the board outline and
make something that makes sense for the bags to be sitting ontop". The sacks stand in the sleigh's bed, their feet
tucked behind its side panel (the frame is drawn over them):
  * wide (landscape windows): the logo plaque stands up in the middle of the side panel, two sacks either side of it
  * sq (upright and squarer windows): the plaque is on the panel's face, all four sacks in a row along the rim; the
    picture gets empty rows on top so the fattest sack stays inside it

Writes frontend/assets/frame_{sq,wide}.webp + .json (opening, sign, rim and the four sacks' slots, as fractions of the
picture) and, in index.html, the page's --fo-* (the opening), --sg-* (the plaque) and the sacks' --sk* for each frame.
As install_frames.py: the picture is stretched on one axis until its opening has the glass's aspect (a few % at most).
"""
import json, os, re
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHAPES = {'sq': 1.283, 'wide': 1.4749}
OUT_W = {'sq': 1600, 'wide': 1978}
LEVELS = ['mini', 'minor', 'major', 'max']
# a sack's cell (cut_sacks.py: 256 px, the "full" look 212 wide, its foot 12 px over the cell's bottom); how much of
# the cell is hidden behind the sleigh's side (its foot and the bottom of its belly); the cell over the slot's spacing
FOOT, HIDE, SPREAD = 12 / 256, .09, 1.12
# the drawings used (art/slayride/jobs/b13_sleigh_frame.json): the wide one redrawn with a slim side panel (_b), so the
# reels lose as little height as can be on a landscape screen
SRC = {'sq': 'frame_sq_sleigh', 'wide': 'frame_wide_sleigh_b'}


def clean(im):
    a = np.asarray(im.getchannel('A')).astype(np.float32)
    im.putalpha(Image.fromarray(np.clip((a - 100) * 255 / 140, 0, 255).astype(np.uint8)))
    return im


def opening(im):
    """The clear opening: the transparent region joined to the picture's centre (a flood fill)."""
    m = Image.fromarray(np.where(np.asarray(im.getchannel('A')) < 24, 255, 0).astype(np.uint8)).copy()
    ImageDraw.floodfill(m, (m.width // 2, m.height // 2), 128)
    ys, xs = np.nonzero(np.asarray(m) == 128)
    return np.percentile(xs, 1), np.percentile(ys, 1), np.percentile(xs, 99), np.percentile(ys, 99)


def plaque(im, top):
    """The logo plaque's red enamel face: the red region round the middle of the longest red run on the picture's
    centre line above the opening, flood-filled (the sleigh's red side is shut out by the plaque's gold rim)."""
    p = np.asarray(im).astype(np.int32)
    r, g, b, a = p[..., 0], p[..., 1], p[..., 2], p[..., 3]
    red = ((a > 200) & (r > 90) & (r > 1.8 * g) & (r > 1.8 * b)).astype(np.uint8) * 255
    # close the enamel's ink flecks so the fill runs over them, not through the rim
    m = Image.fromarray(red).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    col = np.asarray(m)[:int(top), im.width // 2] > 0
    best, cur, start = (0, 0), 0, 0
    for y, v in enumerate(col):
        if v:
            if not cur:
                start = y
            cur += 1
            if cur > best[1] - best[0]:
                best = (start, y + 1)
        else:
            cur = 0
    seed = (im.width // 2, (best[0] + best[1]) // 2)
    f = m.copy()
    ImageDraw.floodfill(f, seed, 128)
    ys, xs = np.nonzero(np.asarray(f) == 128)
    return np.percentile(xs, .5), np.percentile(ys, .5), np.percentile(xs, 99.5), np.percentile(ys, 99.5)


def rim(im, top, sign):
    """The sleigh's rim over its bed: per column, the first solid row from the top. The bed is the run(s) of columns
    whose rim is near the rim's typical height - not the corner curls or the plaque, which stand above it."""
    a = np.asarray(im.getchannel('A')) > 160
    H, W = a.shape
    first = np.where(a[:int(top)].any(0), a[:int(top)].argmax(0), int(top))
    mid = np.median(first[int(W * .1):int(W * .9)])
    # (the snow's lumps stand a few % over it; the curls and a plaque standing on the panel far more)
    bed = (first > mid - H * .045) & (first < mid + H * .045)
    bed[:int(W * .02)] = bed[int(W * .98):] = False
    runs, x = [], 0
    while x < W:
        if bed[x]:
            x0 = x
            while x < W and bed[x]:
                x += 1
            if runs and x0 - runs[-1][1] < W * .03:     # a gap between two lumps of snow: the same bed
                runs[-1] = (runs[-1][0], x)
            else:
                runs.append((x0, x))
        x += 1
    runs = [r for r in runs if r[1] - r[0] > W * .08]
    return mid, runs, first


css = {}
for name, aspect in SHAPES.items():
    im = clean(Image.open(os.path.join(ROOT, 'art', 'slayride', 'raw', SRC[name] + '.png')).convert('RGBA'))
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
    sign = plaque(im, y0)
    line, runs, first = rim(im, y0, sign)
    W, H = im.size
    # the slots: two a side of the plaque (wide), or four along the one bed (sq), evenly spaced in their run(s)
    if name == 'wide':
        assert len(runs) == 2, runs
        xs = [r0 + (r1 - r0) * q for r0, r1 in runs for q in (.25, .75)]
        cell = min((r1 - r0) / 2 for r0, r1 in runs) * SPREAD
    else:
        r0, r1 = max(runs, key=lambda r: r[1] - r[0])
        xs = [r0 + (r1 - r0) * q for q in (.125, .375, .625, .875)]
        cell = (r1 - r0) / 4 * SPREAD
    # each sack's foot a little under the rim just there (the snow on it is lumpy), hidden behind the side panel
    feet = [float(np.median(first[int(x - cell * .3):int(x + cell * .3)])) + cell * (HIDE - FOOT) for x in xs]
    # the fattest look stands as tall as its cell: the picture gets empty rows on top until every cell is inside it
    pad = max(0, int(np.ceil(max(cell - f for f in feet) + H * .01)))
    if pad:
        big = Image.new('RGBA', (W, H + pad))
        big.alpha_composite(im, (0, pad))
        im = big
        y0, y1, line = y0 + pad, y1 + pad, line + pad
        sign = (sign[0], sign[1] + pad, sign[2], sign[3] + pad)
        feet = [f + pad for f in feet]
    W, H = im.size
    op = [round(x0 / W, 5), round(y0 / H, 5), round(x1 / W, 5), round(y1 / H, 5)]
    sg = [round(sign[0] / W, 5), round(sign[1] / H, 5), round(sign[2] / W, 5), round(sign[3] / H, 5)]
    # a slot: the cell's middle (x) and bottom (y) as fractions of the picture, its width as a fraction of the width
    slots = {l: {'x': round(x / W, 5), 'y': round((f + cell * FOOT) / H, 5), 'w': round(cell / W, 5)} for l, x, f in zip(LEVELS, xs, feet)}
    im.save(os.path.join(ROOT, 'frontend', 'assets', f'frame_{name}.webp'), 'WEBP', quality=90, method=6)
    json.dump({'frame_size': [W, H], 'opening': op, 'sign': sg, 'rim': round(line / H, 5), 'sacks': slots,
               'source': 'slayride sleigh-top frame (install_sleigh_frames.py)'},
              open(os.path.join(ROOT, 'frontend', 'assets', f'frame_{name}.json'), 'w'))
    css[name] = (f'--fo-l: {op[0]:.5f}; --fo-t: {op[1]:.5f}; --fo-w: {op[2] - op[0]:.5f}; --fo-h: {op[3] - op[1]:.5f};',
                 f'--sg-l: {sg[0]:.5f}; --sg-t: {sg[1]:.5f}; --sg-w: {sg[2] - sg[0]:.5f}; --sg-h: {sg[3] - sg[1]:.5f};',
                 f'--skw: {cell / W:.5f}; ' + ' '.join(f'--skx-{l}: {s["x"]:.5f}; --sky-{l}: {s["y"]:.5f};' for l, s in slots.items()))
    print(name, (W, H), 'pad', pad, 'opening', op, 'aspect', round((x1 - x0) / (y1 - y0), 4), 'sign', sg, 'rim', round(line / H, 4),
          'bed', [(round(r0 / W, 3), round(r1 / W, 3)) for r0, r1 in runs], 'cell', round(cell / W, 4), 'slots', slots)

p = os.path.join(ROOT, 'frontend', 'index.html')
s = open(p, encoding='utf-8', newline='').read()
fo = r'--fo-l: [.\d]+; --fo-t: [.\d]+; --fo-w: [.\d]+; --fo-h: [.\d]+;'
sgp = r'--sg-l: [.\d]+; --sg-t: [.\d]+; --sg-w: [.\d]+; --sg-h: [.\d]+;'
skp = r'--skw: [.\d]+;(?: --sk[xy]-\w+: [.\d]+;)+'
s, n1 = re.subn(r'(\n    )' + fo, lambda m: m.group(1) + css['sq'][0], s, count=1)
s, n2 = re.subn(r'(\n    )' + sgp, lambda m: m.group(1) + css['sq'][1], s, count=1)
s, n3 = re.subn(r'(\n    )' + skp, lambda m: m.group(1) + css['sq'][2], s, count=1)
s, n4 = re.subn(r':root \{ --cell-w: 150px; ' + fo + ' ' + sgp + ' ' + skp,
                lambda m: ':root { --cell-w: 150px; ' + css['wide'][0] + ' ' + css['wide'][1] + ' ' + css['wide'][2], s, count=1)
assert (n1, n2, n3, n4) == (1, 1, 1, 1), (n1, n2, n3, n4)
open(p, 'w', encoding='utf-8', newline='').write(s)
print('index.html: --fo-*, --sg-* and --sk* written for both frames')
