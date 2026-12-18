"""Slay Ride: the base scene's light and depth, cut out of the plate itself (owner, 2026-12-10: "the background is
somewhat static ... add lighting flickering", and the chimney smoke "should actually appear coming out of the
chimney"). Everything here is READ from frontend/assets/scene/layers/back.webp (its left half: the bottom right is
being repainted) and never paints over it:

  chimney_front.webp   the chimney below its front rim (both cap faces and the stack), cut on its ink outline with a
                       soft edge - laid OVER the smoke in layers.js, so the smoke rises out of the flue's opening and
                       never shows in front of the brickwork
  lights.webp          one atlas of light maps, each the plate's own lit pixels (the window panes, the lantern glass,
                       every bulb of the string lights, the roof's neon tube, the firelit snow, the glass of the
                       bottles), plus a soft bloom of each: skyfx.js screens them over the plate and flickers them, so
                       a light only ever brightens what is drawn as lit - never a blob floating off the art
                       (2026-12-17) and each light's UNLIT look - the bulb's glass dark, the panes and lantern
                       glass dimmed, the neon tube dead - drawn over the plate in plain paint when it goes out
                       (kinds unlit / dim / off: a screen can only brighten)
  snowmask.webp        where the FAR snow may show: the sky, the far hills and the far snowfield, not the cabin, the
                       near pines, the foreground drifts or bottles (skyfx.js masks its far band with it)

and the matching entries in layers.json (chimney.front, lights, snow).

    .venv/Scripts/python.exe tools/slayride/scene_cut.py [--debug OUTDIR]
"""
import json, math, os, sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import cv2


# (scipy's compiled parts do not load in this venv: the few image ops needed, on OpenCV)
def _k(n):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * n + 1, 2 * n + 1))


def gauss(m, s):
    return cv2.GaussianBlur(np.asarray(m, np.float32), (0, 0), s)


def close(m, n):
    return cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, _k(n)) > 0


def opening(m, n):
    return cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, _k(n)) > 0


def dilate(m, n):
    return cv2.dilate(np.asarray(m, np.float32 if m.dtype != bool else np.uint8), _k(n))


def fill_holes(m):
    """Fill what the border cannot reach."""
    h, w = m.shape
    f = np.pad(m.astype(np.uint8), 1)
    mask = np.zeros((h + 4, w + 4), np.uint8)
    cv2.floodFill(f, mask, (0, 0), 2)
    return (f[1:-1, 1:-1] != 2)


def components(m):
    """[(mask, x, y, w, h, area, (cx, cy))] of the 8-connected blobs of m."""
    n, lab, st, cen = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    return [(lab == i, *[int(v) for v in st[i][:5]], (float(cen[i][0]), float(cen[i][1]))) for i in range(1, n)]

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
L = os.path.join(ROOT, "frontend", "assets", "scene", "layers")
PLATE = os.path.join(L, "back.webp")
PW, PH = 3840, 2160

# ---------------------------------------------------------------- the chimney
# Read off the plate (gridded at 6x, 2026-12-10). The cap is seen corner-on and from a little above: its top face is a
# thin dark diamond, back corner (790, 616), front corner (787, 636), side corners (699, 632) and (878, 643). The
# occluder starts just above the snow on the FRONT rim, so the opening (the diamond's dark back half) stays clear.
RIM = [(690, 634.5), (712, 632.5), (750, 632.5), (786, 633.5), (820, 637.5), (850, 640.5), (886, 645.5)]
CHIMNEY_BOX = (684, 612, 896, 800)       # the stack's box; below 760 the cut fades out (the smoke never goes that low)
FLUE = (788, 626)                        # the middle of the top face: where the smoke clips' anchor is pinned
PX_PER_M = 253.0                         # the cap is 0.5 m a side in the sim: 179 px across its corners


def is_sky(a):
    """The red spiral sky (both of its reds), not brick, ink or snow."""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return (r > 118) & (g < 48) & (b < 82)


def chimney_front(im, dbg=None):
    x0, y0, x1, y1 = CHIMNEY_BOX
    a = np.asarray(im.crop((x0, y0, x1, y1))).astype(np.int16)
    h, w = a.shape[:2]
    # below the rim line (sub-pixel: a 1.2 px ramp across it)
    xs = np.arange(w) + x0 + .5
    rim = np.interp(xs, [p[0] for p in RIM], [p[1] for p in RIM])
    ys = np.arange(h)[:, None] + y0 + .5
    below = np.clip((ys - rim[None, :]) / 1.2 + .5, 0, 1)
    # not sky: the chimney's own silhouette (ink outline included), specks of red inside the brick closed up
    solid = ~is_sky(a)
    solid = close(solid, 2)
    solid = fill_holes(solid)
    sol = gauss(solid.astype(np.float32), .7)
    fade = np.clip((y1 - 40 - ys) / 40, 0, 1)             # the bottom fades into the stack (same pixels under it)
    alpha = np.clip(below * sol * fade, 0, 1)
    rgba = np.dstack([a.astype(np.uint8), (alpha * 255).astype(np.uint8)])
    out = Image.fromarray(rgba, "RGBA")
    bb = out.getbbox()
    out = out.crop(bb)
    rect = [x0 + bb[0], y0 + bb[1], bb[2] - bb[0], bb[3] - bb[1]]
    if dbg:
        bg = Image.new("RGBA", out.size, (0, 255, 0, 255)); bg.alpha_composite(out)
        bg.resize((out.width * 4, out.height * 4), Image.NEAREST).save(os.path.join(dbg, "occluder_on_green.png"))
    return out, rect


# ---------------------------------------------------------------- lights
# Each light: a box (plate px) the light map is searched in, what lights it (the pixel test), how it lives at run
# time (kind) and how much it may brighten. Boxes read off the plate (gridded, 2026-12-10).
WINDOWS = [("win_gable", (452, 752, 586, 892)), ("win_big", (288, 1062, 508, 1232)), ("win_left", (100, 1088, 186, 1226)),
           ("wall_door", (556, 1196, 690, 1300))]
LANTERNS = [("lantern_l", (580, 1086, 662, 1214)), ("lantern_r", (846, 1126, 918, 1250))]
EAVE = (140, 960, 1240, 1250)            # the string lights hang along here (and the neon tube runs over them)
NEON = [(150, 940, 1180, 1220)]   # the eave's tube (the upper roof's came off the plate on 2026-12-17: roof_neon_off.py)
SNOWLIT = (240, 1270, 1240, 1500)        # the firelit snow in front of the cabin
BOTTLES = [("bottle_l", (200, 1640, 470, 2080), "green"), ("bottle_brown", (700, 1740, 990, 1910), "brown")]


def hsv(a):
    f = a.astype(np.float32) / 255
    mx, mn = f.max(-1), f.min(-1)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    return mx, s


def warm_mask(a):
    """Fire-lit glass and walls: orange to yellow, bright."""
    f = a.astype(np.float32)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    m = np.clip(((r + g) / 2 - b - 50) / 70, 0, 1) * np.clip((np.maximum(r, g) - 150) / 60, 0, 1)
    return m


# The string lights' bulbs, left to right along the wire (read off the plate at 2x, 2026-12-10; a colour/shape search
# also found lit wall, lantern glass and the door's studs, so the bulbs are listed by hand and only their shapes found)
BULBS = [(175, 1072), (230, 1078), (285, 1055), (335, 1025), (378, 990), (400, 1030), (447, 1030), (497, 1055),
         (628, 1075), (674, 1065), (726, 1050), (776, 1088), (834, 1103), (888, 1117), (938, 1130), (975, 1203),
         (1015, 1195), (1037, 1188), (1085, 1177)]


def bulbs(im, dbg=None):
    """Each listed bulb's glass: the bright blob round its centre (its ink outline is the edge), holes filled."""
    out = []
    for i, (x, y) in enumerate(BULBS):
        R = 19
        box = (x - R, y - R, x + R + 1, y + R + 1)
        a = np.asarray(im.crop(box))
        v, sat = hsv(a)
        yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
        disc = (xx * xx + yy * yy) <= 17 * 17
        cand = (v > .5) & disc
        cs = components(cand)
        if not cs:
            continue
        comp = min(cs, key=lambda c: (c[6][0] - R) ** 2 + (c[6][1] - R) ** 2 - 4 * c[5])[0]
        comp = fill_holes(comp)
        ys_, xs_ = np.nonzero(comp)
        f = a.astype(np.float32)
        col = f[comp & (sat > .3)].mean(0) if (comp & (sat > .3)).any() else f[comp].mean(0)
        out.append(dict(cx=float(x), cy=float(y), mask=comp, box=box,
                        bb=(int(xs_.min()) + box[0], int(ys_.min()) + box[1], int(xs_.max()) + box[0] + 1, int(ys_.max()) + box[1] + 1),
                        col=[int(c) for c in col]))
    return out


def light_map(im, box, test, grow=2, soft=.8):
    """(rgba, rect): the plate's own pixels in box where `test` says they are lit (a 0..1 map), grown a little and
    softened, so a screen of it brightens exactly the lit shapes."""
    x0, y0, x1, y1 = box
    a = np.asarray(im.crop(box))
    m = test(a).astype(np.float32)
    if grow:
        m = np.maximum(m, dilate(m, grow) * .6)
    m = gauss(m, soft)
    m = np.clip(m, 0, 1)
    rgb = np.clip(a.astype(np.float32) * 1.08 + 10, 0, 255)
    return np.dstack([rgb, m * 255]).astype(np.uint8), [x0, y0, x1 - x0, y1 - y0]


def unlit(rgba, mul, keep_hue=0.0, grow=0):
    """A light gone out: the same lit shape (its alpha) painted dark - the plate's own pixels scaled toward black by
    `mul` (r, g, b), keeping `keep_hue` of their own colour against their grey (a dark bulb still shows its glass)."""
    a = rgba.astype(np.float32)
    rgb, al = a[..., :3], a[..., 3]
    grey = rgb.mean(-1, keepdims=True)
    base = grey + (rgb - grey) * keep_hue if keep_hue else rgb
    out = np.clip(base * np.array(mul, np.float32), 0, 255)
    if grow:
        al = np.maximum(al, dilate(al / 255, grow) * 255 * .8)
    return np.dstack([out, al]).astype(np.uint8)


def bloom(rgba, sigma, scale, tint=None, gain=1.0):
    """A soft glow round a light map: its lit colour spread by a gaussian (in plate px), kept at `scale` (it is blurry:
    a quarter of the plate's resolution is plenty). Padded by 3 sigma."""
    a = rgba.astype(np.float32) / 255
    pad = int(sigma * 3)
    m = np.pad(a[..., 3], pad)
    col = np.pad(a[..., :3] * a[..., 3:4], ((pad, pad), (pad, pad), (0, 0)))
    if tint is not None:
        col = m[..., None] * (np.array(tint, np.float32) / 255)
    g = gauss(m, sigma)
    c = np.dstack([gauss(np.ascontiguousarray(col[..., k]), sigma) for k in range(3)])
    c = c / np.maximum(g[..., None], 1e-4)
    g = np.clip(g / max(g.max(), 1e-4) * gain, 0, 1)
    out = np.dstack([np.clip(c, 0, 1) * 255, g * 255]).astype(np.uint8)
    im = Image.fromarray(out, "RGBA")
    if scale != 1:
        im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
    return im, pad


def neon_test(a):
    """The roof's neon tube: its pink-red glow round a white-hot core, in long runs. Kept: only long, thin pieces
    (the door, the windows' deep orange and the red bulbs are red too, but none is a long thin run with a core)."""
    f = a.astype(np.float32)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    glow = (r > 200) & (g < 140) & (b < 160) & (b > g - 25)           # pink-red, not orange
    core = (r > 235) & (g > 185) & (b > 185)
    tube = glow | (core & (dilate(glow, 3) > 0))
    # (2026-12-17) a run is judged whole: pieces of one tube a few px apart (where a snow lump or the plate's
    # compression breaks its glow) are joined first, so a tube isn't lost for being cut in two
    joined = cv2.morphologyEx(tube.astype(np.uint8), cv2.MORPH_CLOSE, _k(4)) > 0
    keep = np.zeros(tube.shape, bool)
    for comp, bx, by, ww, hh, area, _ in components(joined):
        comp = comp & tube
        area = int(comp.sum())
        if area >= 900 and max(ww, hh) >= 160 and area < .45 * ww * hh and (core & comp).sum() > 40:
            keep |= comp
    return keep.astype(np.float32)


def snowlit_test(a):
    """Snow the fire lights: warmer than the moonlit lilac snow round it, and bright."""
    f = a.astype(np.float32)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    return np.clip((r - b - 18) / 40, 0, 1) * np.clip((r - 170) / 50, 0, 1)


def glass(a, kind):
    """(glass, highlights) of a bottle: its body found by colour (dark green glass / brown glass), holes filled, the
    biggest piece; the highlights are the bright specks on it (the snow round it is bright too, but not on the glass)."""
    f = a.astype(np.float32)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    v = f.max(-1) / 255
    if kind == "green":
        body = (g > r + 6) & (v < .62) & (v > .08)
    else:
        body = (r > g + 10) & (g > b) & (v < .7) & (v > .12)
    body = close(body, 3)
    cs = components(body)
    if not cs:
        return None, None
    comp = fill_holes(max(cs, key=lambda c: c[5])[0])
    comp = close(comp, 4)
    inner = cv2.erode(comp.astype(np.uint8), _k(2)) > 0
    hi = np.clip((v - .62) / .25, 0, 1) * inner
    return comp, hi


class Atlas:
    def __init__(self, width=1024):
        self.W, self.items, self.x, self.y, self.row = width, [], 1, 1, 0

    def add(self, im):
        if self.x + im.width + 1 > self.W:
            self.x, self.y, self.row = 1, self.y + self.row + 2, 0
        at = [self.x, self.y, im.width, im.height]
        self.items.append((im, at))
        self.x += im.width + 2
        self.row = max(self.row, im.height)
        return at

    def save(self, path):
        H = self.y + self.row + 1
        sheet = Image.new("RGBA", (self.W, H), (0, 0, 0, 0))
        for im, (x, y, _, _) in self.items:
            sheet.alpha_composite(im, (x, y))
        sheet.save(path, "WEBP", quality=80, method=6, alpha_quality=80)
        return sheet


def lights(im, dbg=None):
    at = Atlas(1024)
    out = []

    def put(name, kind, rgba, rect, scale=1.0, **kw):
        """A sprite into the atlas. `rect` is where it is drawn in plate px; a bloom comes already shrunk by `scale`,
        anything else at the plate's own size and is shrunk here. Trimmed to its alpha either way."""
        img = Image.fromarray(rgba, "RGBA") if isinstance(rgba, np.ndarray) else rgba
        img = img.copy()
        al = np.asarray(img)[..., 3]
        img.putalpha(Image.fromarray(np.where(al < 6, 0, al).astype(np.uint8)))   # no near-invisible fringes
        bb = img.getbbox()
        if not bb:
            return None
        img = img.crop(bb)
        k = scale if kind == "bloom" else 1.0                         # image px per plate px, as it comes
        rect = [round(rect[0] + bb[0] / k, 1), round(rect[1] + bb[1] / k, 1), round(img.width / k, 1), round(img.height / k, 1)]
        if scale != 1 and kind != "bloom":
            img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)
        d = dict(name=name, kind=kind, rect=rect, at=at.add(img))
        d.update(kw)
        out.append(d)
        return d

    def with_bloom(name, kind, rgba, rect, sigma, scale, keep=1.0, gain=1.0, tint=None, **kw):
        put(name, kind, rgba, rect, keep, **kw)
        b, pad = bloom(rgba, sigma, scale, tint, gain)
        put(name + "_bloom", "bloom", b, [rect[0] - pad, rect[1] - pad, rgba.shape[1] + 2 * pad, rgba.shape[0] + 2 * pad], scale,
            of=name, **kw)

    # the fire: window panes and the lit wall, then the lanterns' glass
    for name, box in WINDOWS:
        rgba, rect = light_map(im, box, warm_mask)
        with_bloom(name, "fire", rgba, rect, 16, .25, keep=.5, group="fire")
        put(name + "_dim", "dim", unlit(rgba, (.34, .2, .12)), rect, .5, of=name)
    for i, (name, box) in enumerate(LANTERNS):
        rgba, rect = light_map(im, box, lambda a: warm_mask(a) * np.clip((a.astype(np.float32).max(-1) - 190) / 50, 0, 1), grow=1)
        with_bloom(name, "lamp", rgba, rect, 12, .25, keep=.5, gain=1.2, group="lamp" + str(i))
        put(name + "_dim", "dim", unlit(rgba, (.3, .2, .12)), rect, .5, of=name)
    # the firelit snow in front of the cabin breathes with the fire
    rgba, rect = light_map(im, SNOWLIT, snowlit_test, grow=0, soft=2.0)
    put("snowlit", "fire", rgba, rect, .25, group="fire", gain=.7)
    # the neon tube along both roof edges
    for i, box in enumerate(NEON):
        rgba, rect = light_map(im, box, neon_test, grow=1, soft=.8)
        with_bloom("neon" + str(i), "neon", rgba, rect, 9, .25, keep=.5, tint=(255, 70, 90), gain=1.0)
        put("neon%d_off" % i, "off", unlit(rgba, (.4, .14, .17), grow=1), rect, .5, of="neon" + str(i))
    # the string lights: each bulb's own glass and a halo in its own colour
    bl = bulbs(im, dbg)
    for i, b in enumerate(bl):
        a = np.asarray(im.crop(b["box"])).astype(np.float32)
        m = gauss(b["mask"].astype(np.float32), .6)
        rgb = np.clip(a * 1.15 + 18, 0, 255)
        rgba = np.dstack([rgb, m * 255]).astype(np.uint8)
        rect = [b["box"][0], b["box"][1], rgba.shape[1], rgba.shape[0]]
        put("bulb%02d" % i, "bulb", rgba, rect, 1.0, seq=i, col=b["col"])
        dark = np.dstack([np.asarray(im.crop(b["box"])), (m * 255).astype(np.uint8)])
        put("bulb%02d_unlit" % i, "unlit", unlit(dark, (.36, .36, .4), keep_hue=.55), rect, 1.0, of="bulb%02d" % i)
        bb, pad = bloom(rgba, 8, .5, b["col"], 1.0)
        put("bulb%02d_bloom" % i, "bloom", bb, [rect[0] - pad, rect[1] - pad, rgba.shape[1] + 2 * pad, rgba.shape[0] + 2 * pad], .5,
            of="bulb%02d" % i)
    # the bottles: their highlights, a sheen of the whole glass, and where a glint's star flashes
    for name, box, kind in BOTTLES:
        a = np.asarray(im.crop(box))
        body, hi = glass(a, kind)
        if body is None:
            continue
        rect = [box[0], box[1], a.shape[1], a.shape[0]]
        hm = gauss(hi.astype(np.float32), .6)
        rgba = np.dstack([np.clip(a.astype(np.float32) * 1.1 + 25, 0, 255), np.clip(hm, 0, 1) * 255]).astype(np.uint8)
        cs = components(hi > .5)
        if cs:
            top = sorted(cs, key=lambda c: -c[5])[:2]
            stars = [[round(rect[0] + c[6][0], 1), round(rect[1] + c[6][1], 1)] for c in top]
        else:
            stars = [[rect[0] + rect[2] / 2, rect[1] + rect[3] / 2]]
        put(name, "glass", rgba, rect, 1.0, stars=stars)
        sheen = np.dstack([np.clip(a.astype(np.float32) * .6 + 110, 0, 255), gauss(body.astype(np.float32), 1.0) * 255]).astype(np.uint8)
        put(name + "_sheen", "sheen", sheen, rect, .5, of=name)
    sheet = at.save(os.path.join(L, "lights.webp"))
    if dbg:
        sh = Image.new("RGBA", sheet.size, (40, 40, 60, 255)); sh.alpha_composite(sheet); sh.save(os.path.join(dbg, "lights_atlas.png"))
        ov = im.crop((0, 560, 1300, 2160)).convert("RGBA")
        d = ImageDraw.Draw(ov)
        for b in bl:
            x0, y0, x1, y1 = b["bb"]
            d.rectangle((x0, y0 - 560, x1, y1 - 560), outline=(0, 255, 0, 255), width=2)
        for s in out:
            if s["kind"] in ("fire", "lamp", "neon", "glass"):
                x, y, w, h = s["rect"]
                d.rectangle((x, y - 560, x + w, y + h - 560), outline=(0, 255, 255, 255), width=1)
        ov.save(os.path.join(dbg, "lights_boxes.png"))
    return out, sheet.size, bl


# ---------------------------------------------------------------- the far snow's mask
# Near things the far snow passes BEHIND, as polygons (plate px, read off the plate): the big pines at the left with
# the cabin and the pine behind it, and the big pines at the right. Used only where the colour test cannot tell (the
# clouds' white and the pines' snow are the same white; the far hills and the cabin's roof snow too).
NEAR_LEFT = [(0, 0), (300, 0), (420, 380), (470, 600), (700, 560), (900, 560), (1000, 760), (1220, 780), (1260, 1100),
             (1300, 1400), (0, 1400)]
NEAR_RIGHT = [(3840, 0), (3700, 0), (3560, 120), (3420, 380), (3300, 520), (3240, 700), (3180, 1000), (3260, 1300),
              (3840, 1300)]
CABIN = [(0, 640), (80, 600), (560, 560), (900, 560), (1000, 760), (1220, 780), (1260, 1100), (1300, 1400), (0, 1400)]
FAR_FIELD = 1330          # the far snowfield's near edge: the far flakes have landed before it


def poly(pts):
    m = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return np.asarray(m) > 0


def snowmask(im, dbg=None):
    """Where the far snow may be seen (1) and where something near stands in front of it (0), at 1/8 of the plate:
    the red sky everywhere it shows (between the pines' needles too); the clouds, the far hills and the far snowfield
    outside the near polygons; nothing below the far field's edge (the far flakes land before it)."""
    a = np.asarray(im).astype(np.int16)
    sky = is_sky(a)
    near = poly(NEAR_LEFT) | poly(NEAR_RIGHT)
    ys = np.arange(PH)[:, None]
    far = (sky & ~poly(CABIN)) | (~near & (ys < FAR_FIELD))     # (the cabin's neon and door are red too)
    far = close(far, 3) & (ys < FAR_FIELD + 10)
    m = gauss(far.astype(np.float32), 5)
    m *= np.clip((FAR_FIELD - ys) / 60, 0, 1)                       # thin out onto the far field's edge
    small = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8), "L").resize((PW // 8, PH // 8), Image.LANCZOS)
    return small


def main():
    dbg = sys.argv[sys.argv.index("--debug") + 1] if "--debug" in sys.argv else None
    if dbg:
        os.makedirs(dbg, exist_ok=True)
    im = Image.open(PLATE).convert("RGB")
    assert im.size == (PW, PH), im.size
    cfg_path = os.path.join(L, "layers.json")
    cfg = json.load(open(cfg_path))

    occ, rect = chimney_front(im, dbg)
    occ.save(os.path.join(L, "chimney_front.webp"), "WEBP", quality=82, method=6, alpha_quality=90)
    ch = cfg.setdefault("chimney", {})
    ch["front"] = dict(src="chimney_front.webp", rect=rect)
    ch["flue"] = list(FLUE)                     # the top face's middle: the clips' anchor, the embers' source
    print("chimney_front", rect, os.path.getsize(os.path.join(L, "chimney_front.webp")), "bytes")

    sprites, size, bl = lights(im, dbg)
    cfg["lights"] = dict(src="lights.webp", size=list(size), sprites=sprites)
    print("lights", len(sprites), "sprites,", len(bl), "bulbs, atlas", size, os.path.getsize(os.path.join(L, "lights.webp")), "bytes")

    sm = snowmask(im, dbg)
    # (stored as ALPHA: a CSS mask-image reads an image's alpha, and Safari's -webkit-mask knows no luminance mode)
    am = Image.new("RGBA", sm.size, (255, 255, 255, 0)); am.putalpha(sm)
    am.save(os.path.join(L, "snowmask.webp"), "WEBP", quality=70, method=6, alpha_quality=60)
    snow = cfg.setdefault("snow", {})
    snow["mask"] = "snowmask.webp"
    snow["far_field"] = FAR_FIELD
    print("snowmask", sm.size, os.path.getsize(os.path.join(L, "snowmask.webp")), "bytes")
    if dbg:
        big = sm.resize((PW // 3, PH // 3))
        base = im.resize((PW // 3, PH // 3)).convert("RGBA")
        tint = Image.new("RGBA", base.size, (0, 255, 120, 0))
        tint.putalpha(big.point(lambda v: v * 110 // 255))
        base.alpha_composite(tint)
        base.save(os.path.join(dbg, "snowmask_over.png"))

    json.dump(cfg, open(cfg_path, "w"), indent=1)


if __name__ == "__main__":
    main()
