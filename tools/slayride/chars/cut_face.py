"""Slay Ride faces (2026-12-17, owner: "give our santa claus and the dog some more dynamic animations and different
faces make santa claus blink and the dog blink and give thme some different facial expressions").

The faces stay the drawing: what moves is the drawing itself, bent by face bones (brows, glasses, cheek, mouth corner,
lower lip / jaw, Brutus's lip), plus a few pieces painted here from the characters' own pixels where a bone cannot do
it - the closed lids, and the dark of a mouth opened wider than it is drawn. No new picture is generated.

  .venv/Scripts/python.exe tools/slayride/chars/cut_face.py [santa] [brutus]
-> art/slayride/chars/<char>/parts_face/<piece>.png (cropped, box in parts.json, in that character's own master px) and
   parts.json "geo" (the lens circles, each lid's top edge and height: char_rig.py weights the lids by them),
   art/slayride/chars/<char>/qa/face_cut.png (each piece on grey, the lids over the eyes, the mouth's under-paint).

Santa (master px)
  face_s   his face from the brows to under the lower lip (not the cigar): a fine mesh laid over the body's coarse one,
           shown only while a face bone is off its rest (charrig.js), so at rest it costs nothing. Under the lower lip
           the drawing is painted over with the dark of his open mouth (lip_s covers it at rest).
  lip_s    the lower lip and the beard under it, cut along the dark line under his teeth: it drops on the jaw bone and
           the dark under-paint shows between it and his teeth.
  lid_sn / lid_sf   each lens with his eye closed behind it: the lid's skin as the lens already shows it above the eye
           (its own colours and grain), a lash line in the eye's own dark, the glass's glints kept on top. The lid comes
           down column by column inside the lens's rim (char_rig.py "lidcol" weights).
Brutus (his master px)
  face_b   brow, eyes, muzzle, upper lip and teeth; under the lower lip, the dark red of his mouth
  jaw_b    the lower lip and the chin, cut along the lower lip's ink
  lid_bn / lid_bf   his lids: the fur of his brow reflected down over each eye, darkened toward the lash line, with a
           lash line in his own ink along the eye's lower edge
"""
import json, math, os, sys

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cut_parts as cp  # noqa: E402

OUT = cp.OUT

# ---------------------------------------------------------------------------------------------- the regions
SANTA = dict(
    master="santa_master_nosmoke",
    # the face overlay: brows, both lenses, nose, the near cheek, the mustache, teeth and lower lip, the beard under it
    # (inside his silhouette all round; the cigar left out)
    face=[(452, 138), (478, 126), (512, 110), (548, 98), (590, 96), (614, 106), (624, 138), (628, 178), (632, 214),
          (612, 240), (596, 262), (560, 270), (522, 268), (507, 258), (504, 238), (494, 225), (468, 218), (444, 214),
          (438, 176)],
    # the lower lip: found by its colour in this box, under the teeth; the beard under it down to `lip_bottom`
    lip_box=(498, 214, 584, 252), lip_x=(503, 592), lip_bottom=290,
    lens={"n": ((556, 163), 24), "f": ((483, 173), 22)},
)
BRUTUS = dict(
    master="brutus_master",
    face=[(296, 300), (360, 286), (420, 284), (480, 292), (515, 310), (522, 350), (508, 392), (482, 430), (466, 470),
          (458, 500), (420, 506), (340, 498), (280, 494), (232, 486), (196, 448), (184, 400), (198, 364), (240, 350),
          (282, 330)],
    # the lower lip's top edge (its ink), front to back, and the chin under it
    jaw_top=[(222, 466), (250, 469), (280, 474), (305, 476), (330, 470), (355, 466), (380, 463), (405, 467),
             (425, 476), (440, 488), (452, 502)],
    jaw=[(214, 460), (460, 470), (470, 512), (450, 538), (400, 548), (330, 548), (270, 542), (228, 528), (212, 496)],
    # each eye's opening, traced: its top where the brow's fur ends (the dark under it is the eye's, covered by the
    # lid), its bottom along the middle of the lower lid's ink; front corner to back corner
    eyes={"n": dict(top=[(386, 356), (390, 347), (395, 342), (400, 338), (410, 333), (420, 328), (430, 322), (440, 318),
                         (450, 315), (460, 315), (468, 318), (474, 326)],
                    bot=[(386, 356), (392, 363), (400, 367), (410, 370), (420, 371), (432, 371), (444, 370), (454, 366),
                         (464, 358), (471, 346), (474, 326)]),
          "f": dict(top=[(293, 357), (296, 349), (300, 345), (306, 343), (312, 345), (320, 348), (328, 350), (334, 353),
                         (338, 358)],
                    bot=[(293, 357), (298, 365), (304, 369), (314, 370), (324, 367), (332, 363), (338, 358)])},
)


def ramp(v, a, b):
    u = np.clip((v - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def lum(img):
    return img[..., :3].astype(np.float32).mean(-1)


def piece(master, alpha):
    out = master.copy()
    out[..., 3] = (np.clip(alpha, 0, 1) * master[..., 3]).astype(np.uint8)
    return out


def fit_circle(pts):
    x, y = pts[:, 0], pts[:, 1]
    A = np.stack([x, y, np.ones_like(x)], 1)
    b = x * x + y * y
    c = np.linalg.lstsq(A, b, rcond=None)[0]
    cx, cy = c[0] / 2, c[1] / 2
    return cx, cy, math.sqrt(c[2] + cx * cx + cy * cy)


def lens_rim(master, c0, r0):
    """A lens's gold rim: the circle through its gold pixels near the guess (Kasa fit, twice), and the radius of its
    inner edge (per direction the innermost rim pixel, the median)."""
    H, W = master.shape[:2]
    hsv = cv2.cvtColor(np.ascontiguousarray(master[..., :3]), cv2.COLOR_RGB2HSV).astype(np.int32)
    gold = (master[..., 3] > 200) & (hsv[..., 0] >= 18) & (hsv[..., 0] <= 34) & (hsv[..., 1] > 120) & (hsv[..., 2] > 170)
    yy, xx = np.mgrid[0:H, 0:W]
    cx, cy, r = c0[0], c0[1], r0
    for band in (6, 3.5):
        d = np.hypot(xx - cx, yy - cy)
        sel = gold & (np.abs(d - r) < band)
        cx, cy, r = fit_circle(np.stack([xx[sel], yy[sel]], 1).astype(np.float64))
    d = np.hypot(xx - cx, yy - cy)
    rim = gold & (np.abs(d - r) < 4)
    ang = np.arctan2(yy - cy, xx - cx)
    inner = []
    for a0 in np.linspace(-math.pi, math.pi, 72, endpoint=False):
        m = rim & (np.abs(((ang - a0 + math.pi) % (2 * math.pi)) - math.pi) < math.pi / 72)
        if m.sum() > 2:
            inner.append(d[m].min())
    return dict(c=[round(cx, 2), round(cy, 2)], r=round(r, 2), r_in=round(float(np.median(inner)), 2))


def closed_lens(master, L, slope):
    """His eye closed behind the lens: the lens interior repainted - the lid's skin as the lens shows it above the eye,
    turning to the glass's gold below, with the lens's own grain; a lash line in the eye's own dark across it, curving
    down in the middle as a shut eye does, and following the eye's tilt (`slope`); the glints laid back on top."""
    (cx, cy), r = L["c"], L["r_in"] - .6
    H, W = master.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.hypot(xx - cx, yy - cy)
    disc = d <= r
    rgb = master[..., :3].astype(np.float32)
    lu = lum(master)
    u = (yy - cy) / r                                  # -1 top .. 1 bottom
    mid = disc & (lu > 70) & (rgb.min(-1) < 190)
    top = mid & (u < -.3)
    bot = mid & (u > .45)
    # (the lens's mid tones, not its pale reflections: the darker 60% of each zone)
    pick = lambda m: np.median(rgb[m][lu[m] <= np.percentile(lu[m], 60)], 0)
    c_top = pick(top)
    c_bot = pick(bot)
    dark = np.percentile(lu[disc], 6)
    ink = np.median(rgb[disc & (lu <= dark)], 0)
    t = ramp(u, -.05, .7)[..., None]
    paint = c_top * (1 - t) + c_bot * t
    # the lid's roundness: a little darker toward the lash line
    lash_y = cy + .2 * r + slope * (xx - cx) + .18 * r * (1 - np.clip(((xx - cx) / (.85 * r)) ** 2, 0, 1))
    k = np.clip(1 - np.abs(yy - (lash_y - .22 * r)) / (.3 * r), 0, 1)[..., None]
    paint = paint * (1 - .16 * k)
    # the lens's own grain (its high frequencies) on the paint
    grain = (lu - cv2.GaussianBlur(lu, (0, 0), 2.2))[..., None]
    paint = np.clip(paint + .55 * grain, 0, 255)
    # the lash line: ~2.4 px of the eye's dark, anti-aliased, over 80% of the lens's width, and three short lashes
    w = 1.25
    dl = np.abs(yy - lash_y)
    span = np.clip((.8 * r - np.abs(xx - cx)) / 2.5, 0, 1)
    a_line = np.clip(w + .5 - dl, 0, 1) * span
    for k2, xo in enumerate((-.42, 0.0, .42)):
        x0 = cx + xo * r
        y0 = cy + .2 * r + slope * (x0 - cx) + .18 * r * (1 - (xo / .85) ** 2)
        # a short stroke hanging down and a little outward from the line
        dx, dy = .25 * xo, 1.0
        n = math.hypot(dx, dy); dx, dy = dx / n, dy / n
        L2 = .22 * r
        s = np.clip((xx - x0) * dx + (yy - y0) * dy, 0, L2)
        dd = np.hypot(xx - (x0 + s * dx), yy - (y0 + s * dy))
        a_line = np.maximum(a_line, np.clip(.9 - dd, 0, 1) * (1 - s / L2 * .6))
    paint = paint * (1 - a_line[..., None]) + ink * a_line[..., None]
    paint = paint * .86              # (a shade darker than the open lens: at the game's size a blink is the lenses dimming)
    # the glass's glints stay on top
    glint = disc & (rgb.min(-1) > 205)
    g = cv2.GaussianBlur(glint.astype(np.float32), (0, 0), .6)
    g = np.maximum(g, glint.astype(np.float32))[..., None]
    paint = paint * (1 - g) + rgb * g
    out = np.zeros_like(master)
    out[..., :3] = np.clip(paint, 0, 255).astype(np.uint8)
    # the lid ends at its lash line (under it the lens as drawn: a shut eye is a lid down to its lashes), so at any
    # closure its lower edge is the lashes (charrig.js presses each column up toward the lens's top)
    under_lash = np.clip(lash_y + w + 1.6 - yy, 0, 1)
    out[..., 3] = (np.clip(r + .5 - d, 0, 1) * under_lash * 255).astype(np.uint8)
    top_edge = [[round(float(x), 1), round(float(cy - math.sqrt(max(0.0, r * r - (x - cx) ** 2))), 2)]
                for x in np.linspace(cx - r, cx + r, 17)]
    return out, dict(top=top_edge, H=round(2 * r, 2), c=[cx, cy], r=r, lash=[round(float(cy + .2 * r), 1)])


def closed_eye_fur(master, top, bot, gap=3):
    """Brutus's lid over the eye opening between the traced curves `top` and `bot`: per column, the brow's fur just
    above the opening shifted down over it (his own strokes, kept upright - a copy, not a reflection - the curves are
    smooth so the strokes stay whole), darkened toward the lash line; the lash line in his own ink along the bottom,
    thickest in the middle."""
    H, W = master.shape[:2]
    tf, bf = interp_line(top), interp_line(bot)
    x0, x1 = int(math.floor(top[0][0])), int(math.ceil(top[-1][0]))
    rgb = master[..., :3].astype(np.float32)
    lu = lum(master)
    out = np.zeros((H, W, 4), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    T = np.vectorize(tf)(np.arange(W, dtype=np.float32))[None, :]
    Bm = np.vectorize(bf)(np.arange(W, dtype=np.float32))[None, :]
    inside = (xx >= x0) & (xx <= x1) & (yy >= T - 1.5) & (yy <= Bm + 1.0)
    h = np.maximum(Bm - T, 1)
    sy = np.clip(yy - h - gap, 0, H - 1)                     # the fur that far above
    src = cv2.remap(np.ascontiguousarray(rgb), xx, sy.astype(np.float32), cv2.INTER_LINEAR)
    k = np.clip((yy - T) / h, 0, 1)
    col = src * (1 - .24 * k * k)[..., None]
    near = cv2.dilate(inside.astype(np.uint8), cp.disk(10)) > 0
    ink = np.median(rgb[near & (lu < 40) & (master[..., 3] > 200)], 0)
    xm, half = (x0 + x1) / 2, max(1.0, (x1 - x0) / 2)
    u = (xx - xm) / half
    w = (1.1 + 1.7 * np.clip(1 - u * u, 0, 1))
    a_line = np.clip(w / 2 + .6 - np.abs(yy - (Bm - w / 2 + .3)), 0, 1) * inside
    col = col * (1 - a_line[..., None]) + ink * a_line[..., None]
    alpha = np.clip(np.minimum(yy - (T - 1.5), Bm + 1.0 - yy) + .5, 0, 1) * ((xx >= x0) & (xx <= x1))
    out[..., :3] = col
    out[..., 3] = alpha * 255
    out = np.clip(out, 0, 255).astype(np.uint8)
    out[~inside] = 0
    Hmax = float(np.max((Bm - T)[0, x0:x1 + 1])) + 2.5
    top_edge = [[float(x), round(tf(x) - 1.5, 2)] for x in range(x0, x1 + 1, 3)]
    return out, dict(top=top_edge, H=round(Hmax, 2), box=[x0, int(min(p[1] for p in top)), x1, int(max(p[1] for p in bot))])


def mouth_under(master, region, top_fn, depth, ink, red):
    """The dark of an open mouth painted over `region` from its top edge `top_fn(x)` down `depth` px: the drawing's own
    darkest ink at the top (the shadow under the teeth), turning to a deep red, softly."""
    H, W = master.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    top = np.vectorize(top_fn)(np.arange(W, dtype=np.float32))[None, :]
    depth = np.maximum(np.broadcast_to(np.asarray(depth, np.float32), (1, W)), 1e-3)     # px, or per column
    u = (yy - top) / depth
    m = region & (u > -.05) & (u < 1.15)
    t = ramp(u, .15, 1.0)[..., None]
    col = ink * (1 - t) + red * t
    out = master.copy()
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .8)[..., None]
    out[..., :3] = (out[..., :3] * (1 - a) + col * a).astype(np.uint8)
    return out, m


def crop_save(d, name, img, meta, ox=0, oy=0):
    pic, box = cp.crop(img)
    Image.fromarray(pic).save(os.path.join(d, name + ".png"))
    meta["parts"][name] = dict(box=[box[0] + ox, box[1] + oy, box[2], box[3]])
    return pic, box


def interp_line(pts):
    xs = np.array([p[0] for p in pts], np.float32)
    ys = np.array([p[1] for p in pts], np.float32)
    return lambda x: float(np.interp(x, xs, ys))


# ---------------------------------------------------------------------------------------------- Santa
def santa():
    C = SANTA
    master = cp.clean(cp.load(C["master"]))
    H, W = master.shape[:2]
    d = os.path.join(OUT, "santa", "parts_face")
    os.makedirs(d, exist_ok=True)
    meta = dict(art=[W, H], parts={}, geo={})
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # ---- the lower lip: its pink under the teeth, its top ink with it, then the beard under it
    x0, y0, x1, y1 = C["lip_box"]
    R, G, B = [master[..., i].astype(np.int32) for i in range(3)]
    pink = (R > 165) & (R - G > 55) & (R - B > 45) & (master[..., 3] > 200)
    box = np.zeros((H, W), bool); box[y0:y1, x0:x1] = True
    lipm = cv2.morphologyEx((pink & box).astype(np.uint8), cv2.MORPH_OPEN, cp.disk(1)) > 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(lipm.astype(np.uint8), connectivity=8)
    lipm = lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    tops = {}
    for x in range(x0, x1):
        col = np.nonzero(lipm[:, x])[0]
        if len(col):
            tops[x] = int(col.min())
    txs = np.array(sorted(tops), np.float32)
    tys = np.array([tops[int(x)] for x in txs], np.float32)
    tys = np.convolve(np.pad(tys, 3, mode="edge"), np.ones(7) / 7, "valid")      # a smooth edge
    lip_top = lambda x: float(np.interp(x, txs, tys)) - 2.0                       # 2 px up: the lip keeps its top ink
    top_arr = np.vectorize(lip_top)(np.arange(W, dtype=np.float32))[None, :]
    lx0, lx1 = C["lip_x"]
    side = ramp(xx, lx0, lx0 + 5) * (1 - ramp(xx, lx1 - 6, lx1))
    lip_a = ramp(yy, top_arr - .6, top_arr + .9) * (1 - ramp(yy, C["lip_bottom"] - 18, C["lip_bottom"])) * side
    # (right of the lip's curl the cut runs on through the mustache's corner and the beard: fur over fur, feathered)
    lip = piece(master, lip_a)
    # ---- the face: the drawing, its edge feathered; under the lip's top, the dark of his open mouth
    fm = cp.poly_mask(master.shape, C["face"])
    face_a = np.clip(cp.soft(cv2.erode(fm.astype(np.uint8), cp.disk(3)) > 0, 3.0), 0, 1)
    lu = lum(master)
    near = (cv2.dilate(lipm.astype(np.uint8), cp.disk(6)) > 0) & box
    ink = np.median(master[..., :3][near & (lu < 40)].astype(np.float32), 0)
    red = np.median(master[..., :3][lipm].astype(np.float32), 0) * .42 + ink * .25
    # (the mouth opens between the cigar and its near corner - where the lip's pink curls up into the mustache - deepest
    # in the middle, closing to nothing at both ends; all of it under the lip, which covers it whole at rest)
    corner = float(txs.max())
    xs = np.arange(W, dtype=np.float32)
    prof = ramp(xs, lx0 + 6, lx0 + 20) * (1 - ramp(xs, corner - 18, corner - 1))
    region = (lip_a > .985) & (prof[None, :] > .02)
    face, under = mouth_under(master, region, lip_top, 15.0 * prof[None, :], ink, red)
    face = piece(face, face_a)
    meta["geo"]["lip_top"] = [[float(x), round(lip_top(x), 1)] for x in range(lx0, lx1 + 1, 4)]
    meta["geo"]["mouth"] = dict(ink=[int(v) for v in ink], red=[int(v) for v in red], depth=15,
                                open=[lx0 + 6, lx0 + 20, round(corner - 18, 1), round(corner - 1, 1)])
    # ---- the lids: each lens with his eye closed behind it
    lids = {}
    for k, (c0, r0) in C["lens"].items():
        L = lens_rim(master, c0, r0)
        # the eye's tilt behind the lens (rising toward his temple on the near side, flatter on the far)
        lid, g = closed_lens(master, L, -.22 if k == "n" else -.12)
        lids[k] = lid
        meta["geo"]["lens_" + k] = dict(L, **g)
        print(f"  santa lens {k}: centre {L['c']} r {L['r']} inner {L['r_in']}")
    # (his beard is a layer of its own, cut_beard.py: none of it stays behind on these)
    b = json.load(open(os.path.join(OUT, "santa", "parts_act", "parts.json")))["parts"]["hf_away"]["box"]
    plate = np.zeros((H, W), np.float32)
    plate[b[1]:b[1] + b[3], b[0]:b[0] + b[2]] = np.asarray(Image.open(os.path.join(OUT, "santa", "parts_act", "hf_away.png")).convert("RGBA"))[..., 3][:H - b[1], :W - b[0]] / 255.
    for pic in (face, lip):
        pic[..., 3] = (pic[..., 3] * plate).astype(pic.dtype)
    crop_save(d, "face_s", face, meta)
    crop_save(d, "lip_s", lip, meta)
    for k, lid in lids.items():
        crop_save(d, "lid_s" + k, lid, meta)
    json.dump(meta, open(os.path.join(d, "parts.json"), "w"), indent=1)
    qa_sheet("santa", master, face, lip, lids, under, (420, 80, 660, 300), 4)
    print(f"  santa: face {meta['parts']['face_s']['box']}, lip {meta['parts']['lip_s']['box']}, "
          f"mouth under-paint {int(under.sum())} px")


# ---------------------------------------------------------------------------------------------- Brutus
def brutus():
    C = BRUTUS
    master = cp.clean(cp.load(C["master"]))
    H, W = master.shape[:2]
    d = os.path.join(OUT, "brutus", "parts_face")
    os.makedirs(d, exist_ok=True)
    meta = dict(art=[W, H], parts={}, geo={})
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # ---- the jaw: the lower lip under its top ink, and the chin
    jt = interp_line(C["jaw_top"])
    top_arr = np.vectorize(jt)(np.arange(W, dtype=np.float32))[None, :] - 2.0
    jm = cp.poly_mask(master.shape, C["jaw"])
    jaw_a = ramp(yy, top_arr - .6, top_arr + .9) * np.clip(cp.soft(cv2.erode(jm.astype(np.uint8), cp.disk(2)) > 0, 2.5), 0, 1)
    # (where the jaw's outline is the air - the chin's front and underside - its own drawn edge is kept whole)
    edge_air = (master[..., 3] < 250) & jm
    jaw_a = np.where(edge_air & (yy > top_arr + 3), np.maximum(jaw_a, 1.0 * jm), jaw_a)
    jaw = piece(master, jaw_a)
    # ---- the face, and under the lower lip's top the dark red of his mouth
    fm = cp.poly_mask(master.shape, C["face"])
    face_a = np.clip(cp.soft(cv2.erode(fm.astype(np.uint8), cp.disk(3)) > 0, 3.0), 0, 1)
    face_a = np.where((master[..., 3] < 250) & fm, np.maximum(face_a, 1.0 * fm), face_a)    # its silhouette whole
    lu = lum(master)
    R, G, B = [master[..., i].astype(np.int32) for i in range(3)]
    inside = cp.poly_mask(master.shape, [(396, 436), (436, 444), (440, 478), (410, 478), (394, 462)])
    red = np.median(master[..., :3][inside & (R > 90) & (R - G > 40)].astype(np.float32), 0)
    ink = np.median(master[..., :3][inside & (lu < 45)].astype(np.float32), 0) if (inside & (lu < 45)).any() else np.array([30, 12, 14], np.float32)
    region = (jaw_a > .02) & (yy < top_arr + 30)
    face, under = mouth_under(master, region, lambda x: jt(x) - 2.0, 24.0, ink, red * .8)
    face = piece(face, face_a)
    meta["geo"]["jaw_top"] = [list(p) for p in C["jaw_top"]]
    meta["geo"]["mouth"] = dict(ink=[int(v) for v in ink], red=[int(v) for v in red], depth=24)
    # ---- the lids
    lids = {}
    for k, ey in C["eyes"].items():
        lid, g = closed_eye_fur(master, ey["top"], ey["bot"])
        lids[k] = lid
        meta["geo"]["eye_" + k] = g
        print(f"  brutus eye {k}: box {g['box']} height {g['H']}")
    crop_save(d, "face_b", face, meta)
    crop_save(d, "jaw_b", jaw, meta)
    for k, lid in lids.items():
        crop_save(d, "lid_b" + k, lid, meta)
    json.dump(meta, open(os.path.join(d, "parts.json"), "w"), indent=1)
    qa_sheet("brutus", master, face, jaw, lids, under, (170, 260, 540, 560), 3)
    print(f"  brutus: face {meta['parts']['face_b']['box']}, jaw {meta['parts']['jaw_b']['box']}, "
          f"mouth under-paint {int(under.sum())} px")


def qa_sheet(name, master, face, lip, lids, under, box, sc):
    """master | the face overlay alone | the lip/jaw alone | the face + lip with the lip dropped 10 px (the under-paint
    shows) | the lids closed over the drawing"""
    x0, y0, x1, y1 = box
    bg = np.zeros((y1 - y0, x1 - x0, 4), np.uint8); bg[..., :3] = (60, 64, 80); bg[..., 3] = 255
    tiles = []
    for layers in ([master], [face], [lip]):
        t = bg.copy()
        for L in layers:
            cp.over(t, L[y0:y1, x0:x1])
        tiles.append(t)
    t = bg.copy()
    cp.over(t, master[y0:y1, x0:x1]); cp.over(t, face[y0:y1, x0:x1])
    dropped = np.zeros_like(lip); dropped[10:] = lip[:-10]
    cp.over(t, dropped[y0:y1, x0:x1])
    tiles.append(t)
    t = bg.copy()
    cp.over(t, master[y0:y1, x0:x1])
    for L in lids.values():
        cp.over(t, L[y0:y1, x0:x1])
    tiles.append(t)
    sheet = np.concatenate(tiles, 1)
    im = Image.fromarray(sheet).convert("RGB")
    im = im.resize((im.width * sc // 2, im.height * sc // 2), Image.LANCZOS)
    qa = os.path.join(OUT, name, "qa")
    os.makedirs(qa, exist_ok=True)
    im.save(os.path.join(qa, "face_cut.png"))


if __name__ == "__main__":
    which = sys.argv[1:] or ["santa", "brutus"]
    if "santa" in which:
        santa()
    if "brutus" in which:
        brutus()
