"""Santa's coin-flip hands (owner, 2026-12-14: "generate a seperate art for his hands of his hand holding the coin then
flicking it with his fingers instead of just using the same hand image"): cut the two drawings of
art/slayride/raw/santa_flick_hand.png (art/slayride/jobs/b13_sleigh_frame.json - LEFT the fist with a coin balanced on
its thumbnail, RIGHT the thumb just snapped up, the hand empty) into rig pieces laid exactly over his raised forearm.

  .venv/Scripts/python.exe tools/slayride/chars/cut_hands.py

Each drawing is fitted to the rig's own forearm piece (art/slayride/chars/santa/parts/fore_r.png) by its gold watch:
the watch's middle onto the watch's middle, its width onto its width - the same wrist, so the drawing can be swapped
for the forearm on any frame (char_rig.py: the "hold" and "flick" faces of the toss) without a jump. The forearm below
the watch is cut where the rig's forearm ends (it goes into his sleeve there), feathered.

Writes parts/fore_r_hold.png and parts/fore_r_flick.png (and their boxes in parts.json, in the master drawing's px),
the coin's spot on the "hold" hand (printed: char_rig.py's "toss" point, where a flicked coin leaves him), and
qa/hands_check.png (his body and head with the rig's forearm, then each new hand, laid in).
"""
import json, os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PARTS = os.path.join(ROOT, "art", "slayride", "chars", "santa", "parts")
FEATHER = 14


def clean(im):
    a = np.asarray(im.getchannel("A")).astype(np.float32)
    im.putalpha(Image.fromarray(np.clip((a - 60) * 255 / 160, 0, 255).astype(np.uint8)))
    return im.crop(im.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox())


def watch(im, below=.35):
    """The watch: the band of rows (in the drawing's lower part, under the rings) with the most gold in it, its middle
    (the cream dial's middle where there is one) and its width (the gold's horizontal extent at that band)."""
    p = np.asarray(im).astype(np.int32)
    r, g, b, a = p[..., 0], p[..., 1], p[..., 2], p[..., 3]
    gold = (a > 200) & (r > 170) & (g > 110) & (b < 100) & (r > b + 90)
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    cream = (a > 200) & (mn > 180) & (mx - mn < 50)
    H, W = gold.shape
    y0 = int(H * below)
    rows = np.convolve(gold.sum(1).astype(float), np.ones(max(3, H // 20)) / max(3, H // 20), "same")
    rows[:y0] = 0
    yc = int(rows.argmax())
    band = rows > rows[yc] * .45
    ys = np.nonzero(band)[0]
    ys = ys[(ys > yc - H * .15) & (ys < yc + H * .15)]
    top, bot = ys.min(), ys.max()
    cols = np.nonzero(gold[top:bot + 1].any(0) | cream[top:bot + 1].any(0))[0]
    cy, cx = np.nonzero(cream[top:bot + 1])
    cx = (cx.mean() if len(cx) > 20 else (cols.min() + cols.max()) / 2)
    return dict(cx=float(cx), cy=float((top + bot) / 2), w=float(np.percentile(cols, 98) - np.percentile(cols, 2)), top=int(top), bot=int(bot))


def coin(im):
    """The coin balanced on the "hold" fist: the gold pixels at the very top of the drawing (above the rings)."""
    p = np.asarray(im).astype(np.int32)
    r, g, b, a = p[..., 0], p[..., 1], p[..., 2], p[..., 3]
    gold = (a > 200) & (r > 170) & (g > 110) & (b < 110) & (r > b + 80)
    H = gold.shape[0]
    ys, xs = np.nonzero(gold[:int(H * .25)])
    return float(xs.mean()), float(ys.mean())


meta = json.load(open(os.path.join(PARTS, "parts.json")))
fx, fy, fw, fh = meta["parts"]["fore_r"]["box"]
fore = Image.open(os.path.join(PARTS, "fore_r.png")).convert("RGBA")
fw0 = watch(fore)
cut_y = fy + fh - 4                      # the rig forearm's own end (into his sleeve), master px
sheet = Image.open(os.path.join(ROOT, "art", "slayride", "raw", "santa_flick_hand.png")).convert("RGBA")
W2 = sheet.width // 2
master = Image.new("RGBA", tuple(meta["art"]))
checks, out = [], {}
for name, half in (("fore_r_hold", (0, 0, W2, sheet.height)), ("fore_r_flick", (W2, 0, sheet.width, sheet.height))):
    im = clean(sheet.crop(half))
    w = watch(im)
    s = fw0["w"] / w["w"]
    im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    # where its top-left lands in the master: its watch's middle on the forearm's
    ox = fx + fw0["cx"] - w["cx"] * s
    oy = fy + fw0["cy"] - w["cy"] * s
    x0, y0 = int(np.floor(ox)), int(np.floor(oy))
    canvas = Image.new("RGBA", (im.width + 2, im.height + 2))
    canvas.alpha_composite(im, (1, 0))
    # (subpixel: shift by resampling the whole piece once)
    canvas = canvas.transform(canvas.size, Image.AFFINE, (1, 0, -(ox - x0) + 1, 0, 1, -(oy - y0)), Image.BICUBIC)
    # cut where the rig's forearm ends, feathered upward
    a = np.asarray(canvas.getchannel("A")).astype(np.float32)
    yy = np.arange(a.shape[0])[:, None] + y0
    a *= np.clip((cut_y - yy) / FEATHER, 0, 1)
    canvas.putalpha(Image.fromarray(a.astype(np.uint8)))
    bb = canvas.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    piece = canvas.crop(bb)
    bx, by = x0 + bb[0], y0 + bb[1]
    piece.save(os.path.join(PARTS, name + ".png"))
    meta["parts"][name] = {"box": [bx, by, piece.width, piece.height]}
    out[name] = dict(box=[bx, by, piece.width, piece.height], scale=round(s, 4), watch_err=0.0)
    if name == "fore_r_hold":
        c = coin(im)
        out["coin"] = [round(ox + c[0], 1), round(oy + c[1], 1)]
    checks.append((piece, bx, by))
open(os.path.join(PARTS, "parts.json"), "w", newline="\n").write(json.dumps(meta, indent=1))   # the layout cut_parts.py writes
qa = os.path.join(ROOT, "art", "slayride", "chars", "santa", "qa")
os.makedirs(qa, exist_ok=True)
# the rig's pieces as they stack (body, head, then the forearm) with each of the three forearms in turn
base = Image.new("RGBA", master.size, (52, 46, 70, 255))
for piece in ("body", "head"):
    bx, by, _, _ = meta["parts"][piece]["box"]
    base.alpha_composite(Image.open(os.path.join(PARTS, piece + ".png")).convert("RGBA"), (bx, by))
CROP = (560, 60, 1024, 760)
row = Image.new("RGBA", ((CROP[2] - CROP[0]) * 3, CROP[3] - CROP[1]))
for i, (pc, bx, by) in enumerate([(fore, fx, fy)] + checks):
    m = base.copy()
    m.alpha_composite(pc, (bx, by))
    row.alpha_composite(m.crop(CROP), (i * (CROP[2] - CROP[0]), 0))
row.save(os.path.join(qa, "hands_check.png"))
print(json.dumps({"fore_r": dict(box=[fx, fy, fw, fh], watch=fw0), **out}))
