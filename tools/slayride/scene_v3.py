"""Slay Ride scenes v3 (owner, 2026-12-16: "the background should be setup around the santa character he doesn't look
like he belongs in the background especially the naughty list the tree is literally overlapping where he could be
standing we need to regenerate the background and create a foreground, midground, and background and we need them to
all blend smoothly we want santa to obviously be foreground and we want it to blend with the snow and make it look like
his feet or somewhat sunk into the snow").

Every scene is drawn AROUND Santa: where he stands at the reviewers' 16:9 sizes (plate px, measured in the game:
his box 2734,635 - 3661,1753, the reels 942,97 - 2897,1754) is kept open, and the snow bank in front of his boots is
drawn with him in the picture, so it is the scene's own snow his feet sink into.

    .venv/Scripts/python.exe tools/slayride/scene_v3.py guide           -> art/slayride/work/scene3/guide.png (+ santa_rgba.png)
    .venv/Scripts/python.exe tools/slayride/scene_v3.py install         the plates (art/slayride/raw/s3_<scene>_b.png) and the drifts
"""
import json, os, sys

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
WORK = os.path.join(ROOT, 'art', 'slayride', 'work', 'scene3')
RAW = os.path.join(ROOT, 'art', 'slayride', 'raw')
PW, PH = 3840, 2160
BOX = (2734, 635, 3661, 1753)          # Santa's box at 16:9 (index.html placeYeti), plate px
REELS = (942, 97, 2897, 1754)          # the board's frame
HUD = (830, 1790, 3010, 2081)          # the bet bar under it
HEADROOM, REST_H, GROUND_Y, CX = 1.04, 1521, 1525, 630


def santa_rgba():
    """Santa and Brutus in their rest pose (idle:0), as the game draws them at 16:9: flipped, his ground line on the
    box's bottom edge, centred - an RGBA picture the plate's size."""
    sys.path.insert(0, os.path.join(HERE, 'chars'))
    import qa_rig
    man, parts, clips = qa_rig.load('santa')
    M = clips['idle'][0]
    pad = 200
    sh = qa_rig.shown(man, parts, 'idle', 0)
    a = qa_rig.draw_pad(man, sh, M, pad).astype(np.float32)
    b1 = a
    # qa_rig.draw paints on (60,64,80); a second pass on white is made by patching its backdrop colour
    src = open(qa_rig.__file__, encoding='utf-8').read()
    ns = {'__file__': qa_rig.__file__}
    exec(compile(src.replace('out[..., :3] = (60, 64, 80)', 'out[..., :3] = (255, 255, 255)').replace('if __name__ == "__main__":', 'if False:'), 'qa_w', 'exec'), ns)
    b2 = ns['draw_pad'](man, sh, M, pad).astype(np.float32)
    alpha = 1 - (b2 - b1).mean(axis=2) / (255 - np.array([60, 64, 80]).mean())
    alpha = alpha.clip(0, 1)
    rgb = np.where(alpha[..., None] > 1e-3, (b1 - (1 - alpha[..., None]) * np.array([60, 64, 80])) / np.maximum(alpha[..., None], 1e-3), 0)
    rgba = np.dstack([rgb.clip(0, 255), alpha * 255]).astype(np.uint8)
    im = Image.fromarray(rgba, 'RGBA').transpose(Image.FLIP_LEFT_RIGHT)   # flip: true
    s = (BOX[3] - BOX[1]) / HEADROOM / REST_H
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    # art x (flipped about the padded canvas) -> plate: cx lands on the box centre, the ground line on its bottom
    W = man['art'][0] + 2 * pad
    cx_flipped = (W - (CX + pad)) * s
    gy = (GROUND_Y + pad) * s
    ox, oy = round((BOX[0] + BOX[2]) / 2 - cx_flipped), round(BOX[3] - gy)
    plate = Image.new('RGBA', (PW, PH), (0, 0, 0, 0))
    plate.alpha_composite(im, (ox, oy)) if ox >= 0 and oy >= 0 else plate.paste(im, (ox, oy), im)
    return plate


def guide():
    os.makedirs(WORK, exist_ok=True)
    sa = santa_rgba()
    sa.save(os.path.join(WORK, 'santa_rgba.png'))
    base = Image.open(os.path.join(ROOT, 'frontend', 'assets', 'scene', 'layers', 'back.webp')).convert('RGBA').resize((PW, PH))
    g = base.copy()
    d = ImageDraw.Draw(g)
    d.rectangle(REELS, fill=(92, 92, 100, 255))
    d.rectangle(HUD, fill=(92, 92, 100, 255))
    g.alpha_composite(sa)
    g.convert('RGB').save(os.path.join(WORK, 'guide.png'))
    print(os.path.join(WORK, 'guide.png'))




SCENES = ['normal', 'midnight', 'zombie', 'nitro', 'stash']
A = os.path.join(ROOT, 'frontend', 'assets')


def _lab_stats(rgb, mask):
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    px = lab[mask]
    return px.mean(0), px.std(0) + 1e-3


def drift_for(scene, plate):
    """The drift his boots and Brutus's paws sink into (s3_santa_drift: drawn on its own, on transparency), its snow
    matched to the snow this scene's plate has under him (mean and spread of the bright snow in Lab), trimmed to its
    ink, and faded out over its lower part so it melts into the snowfield wherever the window puts him."""
    d = Image.open(os.path.join(RAW, 's3_santa_drift.png')).convert('RGBA')
    d = d.crop(d.getbbox())
    a = np.asarray(d).copy()
    rgb, al = a[..., :3], a[..., 3]
    p = np.asarray(plate.convert('RGB'))[1660:2080, 2720:3700]
    lp = cv2.cvtColor(p, cv2.COLOR_RGB2LAB)[..., 0]
    ld = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2LAB)[..., 0]
    mp, sp = _lab_stats(p, lp > 150)
    md, sd = _lab_stats(np.ascontiguousarray(rgb), (al > 200) & (ld > 150))
    lab = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2LAB).astype(np.float32)
    lab = (lab - md) * (sp / sd) + mp
    out = cv2.cvtColor(lab.clip(0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    h = a.shape[0]
    # the crest's lowest point is ~58 % down; below it the bank fades to nothing (the plate's own snow is under it)
    ramp = np.clip((np.arange(h) / h - .6) / .4, 0, 1)
    fade = 1 - ramp * ramp * (3 - 2 * ramp)
    al2 = (al.astype(np.float32) * fade[:, None]).astype(np.uint8)
    return Image.fromarray(np.dstack([out, al2]), 'RGBA')


def install():
    sizes = {}
    for k in SCENES:
        src = Image.open(os.path.join(RAW, f's3_{k}_b.png')).convert('RGB')
        if k == 'normal':
            for dst in [os.path.join(A, 'bonus_wall.webp'), os.path.join(A, 'scene', 'layers', 'back.webp')]:
                src.save(dst, 'WEBP', quality=86, method=6)
            for dst in [os.path.join(A, 'bonus_wall_m.webp'), os.path.join(A, 'scene', 'layers', 'back_m.webp')]:
                src.resize((1600, 900), Image.LANCZOS).save(dst, 'WEBP', quality=86, method=6)
        else:
            src.resize((2560, 1440), Image.LANCZOS).save(os.path.join(A, 'scene', f'plate_{k}.webp'), 'WEBP', quality=86, method=6)
            src.resize((1600, 900), Image.LANCZOS).save(os.path.join(A, 'scene', f'plate_{k}_m.webp'), 'WEBP', quality=86, method=6)
        d = drift_for(k, src)
        d = d.resize((1200, round(1200 * d.height / d.width)), Image.LANCZOS)
        d.save(os.path.join(A, 'scene', 'layers', f'drift_{k}.webp'), 'WEBP', quality=88, method=6, alpha_quality=92)
        sizes[k] = d.size
    print(json.dumps(sizes))


if __name__ == '__main__':
    {'guide': guide, 'install': install}[sys.argv[1]](*sys.argv[2:])
