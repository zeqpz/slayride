"""Slay Ride characters cut into puppet pieces for a live Blender rig (char_rig.py -> charrig.js).

Each character has its master drawing (art/slayride/raw/<master>.png: the art px every rig coordinate is in) and a
BASE redrawn by the image model from it with the moving pieces taken off and what they hid drawn in (Santa without
head and arms, Brutus without head and tail, the snowman without head and strumming arm). The base is laid back over
the master by SIFT + RANSAC (a similarity: the model redraws at its own scale and shift).

Santa and Brutus (v2, 2026-12-10: owner, "the splicing for santa is bad and has some obvious issues"):
  * the BODY is the master itself wherever it shows at rest; only under a piece that really moves off its spot is it
    the base (the head, the hanging forearm and its chain, Brutus's head and tail) or a fill made here (the fur cuff
    and lapel behind Santa's beckoning forearm - the base draws a hanging sleeve there; Brutus's chest fur behind his
    leash and bell). So the rest pose is the master exactly, and a moved piece shows drawn body, never a hole.
  * a piece is cut along its OWN ink outline where it can move (the head round the beard, the hands and forearms by
    their skin and gold, Brutus's head by his fur) or where another piece covers the cut (the forearm's top under the
    fur cuff, the chain's top link under the fist) - so no hard cut edge ever shows.
  * what must bend rather than move (sleeves, shoulders, coat flaps, belly, beard, hat tip, Brutus's leg, tail and
    leash) is mesh deformation: weight FIELDS (fields.npz, quarter-res) that char_rig.py paints onto the body and the
    pieces alike, so a piece laid over the body (the left sleeve over the forearm) bends exactly as the body under it.

  .venv/Scripts/python.exe tools/slayride/chars/cut_parts.py [santa brutus snowman]
-> art/slayride/chars/<char>/parts/<piece>.png (cropped) + parts.json (box [x, y, w, h] in art px, draw order) +
   fields.npz, _check.png (the master | the rebuilt figure | the body alone | the pieces on grey), fit error on stdout."""
import json, os, sys

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
OUT = os.path.join(ROOT, "art", "slayride", "chars")
FEATHER = 1.2
FIELD_SCALE = 4                 # fields are stored at 1/4 of the art px

# ---------------------------------------------------------------------------------------------- v2 specs (art px)
# piece kinds:
#   seg   : the piece is the colour classes `cls` grown from `core` (a polygon surely inside it), dilated `dil` px to
#           take the ink outline, holes filled, kept inside `outer`
#   poly  : the master inside the polygon (minus pieces listed in `minus`)
#   ext   : optional: a strip under a covering piece filled with the piece's own colours (inpainted), so a turned piece
#           never shows its cut end: [polygon] the strip may occupy
# body `under`: (piece names, source) - what the body shows where those pieces were: "base", "fill:<name>" or "inpaint"
SANTA = dict(
    master="santa_master_nosmoke", base="santa_base",
    pieces={
        "head": dict(kind="seg", cls=["bright"], dil=5,
                     outer=[(420, 0), (665, 0), (775, 55), (835, 150), (835, 262), (770, 262), (738, 290),
                            (728, 360), (700, 420), (610, 478), (560, 488), (470, 488), (372, 476), (318, 428),
                            (306, 330), (326, 268), (388, 248), (398, 212), (424, 188), (424, 90)],
                     core=[(432, 6), (650, 6), (760, 70), (812, 150), (808, 196), (770, 214), (712, 222),
                           (680, 300), (630, 340), (560, 392), (470, 402), (402, 372), (366, 322), (404, 262),
                           (408, 214), (432, 190), (432, 92)],
                     drop=dict(cls=["gold"], below=290, grow=3),
                     add=[(704, 108), (768, 114), (830, 156), (834, 226), (814, 238), (744, 238), (708, 232),
                          (696, 170)]),           # the whole pom-pom (its lowest tufts hang free of the hat)
        "fore_r": dict(kind="seg", cls=["skin", "gold", "cream"], dil=7, all=True,
                       outer=[(726, 262), (758, 230), (830, 226), (895, 218), (942, 222), (966, 250), (952, 302),
                              (930, 352), (928, 450), (938, 520), (940, 600), (908, 645), (840, 650), (788, 630),
                              (772, 560), (766, 500), (756, 440), (726, 400), (720, 330)],
                       core=[(784, 292), (900, 262), (912, 330), (884, 420), (902, 560), (852, 616), (812, 600),
                             (800, 500), (792, 420), (772, 330)]),
        "fore_l": dict(kind="seg", cls=["skin", "gold", "tattoo"], dil=7, all=True,
                       outer=[(0, 600), (60, 596), (150, 600), (204, 608), (212, 650), (198, 700), (190, 760),
                              (184, 800), (176, 850), (166, 880), (162, 920), (160, 960), (152, 1004), (130, 1018),
                              (96, 1012), (60, 1014), (24, 1008), (0, 998)],
                       core=[(30, 690), (170, 690), (160, 850), (140, 950), (40, 950), (20, 850)],
                       dark_above=(662, 80),      # the cuff's tufts over the forearm's top stay with the sleeve
                       keep=[(118, 626), (162, 626), (164, 672), (118, 672)],     # (not the tattoo's dagger pommel)
                       ext=[(0, 560), (205, 560), (210, 660), (0, 660)]),
        "sleeve_l": dict(kind="poly", minus=["fore_l"],
                         poly=[(0, 512), (40, 468), (108, 430), (150, 340), (196, 296), (262, 286), (290, 300),
                               (280, 360), (262, 420), (244, 480), (228, 540), (220, 600), (214, 660), (150, 668),
                               (80, 668), (20, 664), (0, 656)]),
        "chain_l": dict(kind="poly", minus=["fore_l"],
                        poly=[(0, 980), (40, 982), (112, 990), (100, 1050), (90, 1110), (78, 1190), (62, 1260),
                              (56, 1310), (0, 1312)],
                        ext=[(30, 962), (100, 962), (100, 1000), (30, 1000)]),
    },
    order=["body", "chain_l", "fore_l", "sleeve_l", "head", "fore_r"],
    under=[(["head"], "base"), (["fore_l", "chain_l"], "base"), (["fore_r"], "fill:cuff")],
    fills={
        # behind the beckoning forearm: the lapel fur carries on to just past the hand's left edge, the fur cuff is a
        # whole ring round the elbow, and above it there is nothing (the base's hanging sleeve would be a third arm)
        "cuff": dict(src_box=(600, 240, 1024, 740),
                     fur=[[(688, 250), (744, 252), (790, 262), (788, 300), (782, 346), (786, 392), (796, 420),
                           (700, 428)],
                          [(766, 398), (830, 392), (904, 384), (958, 396), (1016, 430), (1028, 560), (1016, 702),
                           (940, 742), (760, 722), (700, 640), (716, 470), (752, 424)]]),
    },
    fields={
        "coat_l": [("poly", [(100, 690), (196, 640), (292, 650), (318, 760), (300, 900), (276, 1060), (266, 1200),
                             (300, 1336), (56, 1344), (56, 1200), (92, 1000)], 30), ("y", 700, 1180)],
        "coat_r": [("poly", [(640, 520), (764, 560), (884, 740), (944, 900), (984, 1140), (996, 1296), (704, 1306),
                             (684, 1150), (656, 900), (632, 700)], 30), ("y", 640, 1160)],
        "belly": [("ellipse", (452, 662, 196, 160), 40)],
        "shoulder_l": [("ellipse", (228, 366, 122, 112), 40)],
        "shoulder_r": [("ellipse", (692, 372, 122, 112), 40)],
        "arm_l": [("poly", [(0, 512), (40, 468), (108, 430), (150, 340), (196, 296), (262, 286), (290, 300),
                            (280, 360), (262, 420), (244, 480), (228, 540), (220, 600), (214, 660), (150, 668),
                            (80, 668), (20, 664), (0, 656)], 16), ("dist", (236, 326), 70, 230)],
        "arm_r": [("poly", [(640, 380), (720, 388), (800, 384), (910, 378), (1012, 420), (1028, 560), (1014, 704),
                            (940, 740), (840, 740), (720, 714), (676, 640), (648, 520)], 20), ("dist", (684, 338), 120, 290)],
        "beard": [("poly", [(300, 300), (420, 292), (520, 300), (640, 296), (740, 300), (720, 420), (610, 492),
                            (320, 492)], 18), ("y", 262, 400)],
        "hat": [("poly", [(596, 0), (700, 14), (784, 76), (796, 150), (744, 176), (690, 154), (636, 102),
                          (596, 60)], 14), ("dist", (606, 36), 40, 150)],
        "pompom": [("poly", [(722, 152), (770, 140), (822, 160), (836, 210), (818, 256), (760, 264), (724, 246),
                             (712, 200)], 4)],
        "hand_l": [("y", 858, 896)],
        "hand_r": [("y", 428, 396)],
        "chain_l2": [("y", 1088, 1102)],
        "chain_l3": [("y", 1188, 1202)],
    },
)

BRUTUS = dict(
    master="brutus_master", base="brutus_base",
    pieces={
        "head": dict(kind="seg", cls=["orange", "pink", "antler", "rednose"], dil=4,
                     outer=[(100, 180), (140, 30), (330, 0), (450, 70), (560, 140), (700, 10), (910, 40), (912, 214),
                            (784, 266), (690, 300), (640, 340), (586, 380), (548, 440), (496, 510), (428, 552),
                            (330, 560), (240, 534), (188, 456), (184, 380), (198, 292)],
                     core=[(150, 300), (300, 250), (450, 260), (540, 300), (560, 360), (500, 440), (420, 500),
                           (300, 520), (220, 480), (170, 400)]),
        "tail": dict(kind="poly", poly=[(1128, 368), (1196, 340), (1256, 348), (1284, 420), (1272, 508), (1206, 530),
                                        (1150, 482), (1136, 426)]),
        "leash": dict(kind="seg", cls=["gold", "goldshade"], dil=3,
                      outer=[(418, 596), (500, 586), (548, 640), (582, 700), (580, 800), (572, 900), (600, 950),
                             (640, 968), (650, 1000), (520, 1004), (500, 940), (500, 840), (510, 760), (500, 750),
                             (410, 752)],
                      core=[(440, 620), (520, 620), (530, 730), (550, 760), (550, 900), (560, 960), (540, 970),
                            (530, 900), (530, 780), (440, 730)]),
    },
    order=["body", "tail", "leash", "head"],
    under=[(["head", "tail"], "base"), (["leash"], "inpaint")],
    fills={},
    fields={
        "b_root": [("y", 905, 945)],
        # his ruff, collar and neck round the head go with it, fading over 80 px: a snap of the head (up to 17 deg and
        # 12 px) stretches the fur at the seam instead of opening it onto the redrawn base under the head
        "b_ruff": [("near", "head", 4, 84)],
        "b_chest": [("ellipse", (440, 650, 210, 160), 40)],
        "b_leg": [("poly", [(176, 640), (330, 606), (424, 660), (412, 800), (384, 900), (356, 1004), (166, 1004),
                            (198, 880), (218, 760)], 14), ("y", 650, 770)],
        "b_hoof": [("poly", [(150, 878), (378, 878), (378, 1010), (150, 1010)], 10), ("y", 880, 925)],
        "b_tail1": [("dist", (1150, 470), 20, 70)],
        "b_tail2": [("dist", (1150, 470), 80, 120)],
        "b_leash": [("y", 650, 780)],
        "b_leash_end": [("y", 905, 955)],
        "b_bell": [("poly", [(420, 598), (538, 596), (544, 748), (414, 748)], 3), ("y", 600, 612)],
    },
)

# the snowman keeps the v1 cut (polygons over the base)
SNOWMAN = dict(master="snowman_master", base="snowman_base", pieces={
    "arm_l": [(28, 560), (78, 518), (160, 516), (232, 540), (242, 600), (205, 650), (142, 644), (112, 624),
              (84, 662), (102, 728), (168, 788), (228, 760), (288, 698), (326, 716), (305, 782), (242, 834),
              (150, 836), (78, 786), (38, 702), (26, 640)],
    "head": [(88, 60), (200, 36), (382, 78), (424, 140), (505, 188), (505, 380), (472, 452), (402, 502),
             (320, 522), (248, 502), (168, 470), (158, 382), (108, 332), (86, 280), (98, 200)],
}, order=["base", "arm_l", "head"])

CHARS = {"santa": SANTA, "brutus": BRUTUS, "snowman": SNOWMAN}


# ---------------------------------------------------------------------------------------------- helpers

def load(name):
    return np.asarray(Image.open(os.path.join(RAW, name + ".png")).convert("RGBA"))


def grey(rgba):
    a = rgba[..., 3].astype(np.float32) / 255
    g = cv2.cvtColor(rgba[..., :3], cv2.COLOR_RGB2GRAY).astype(np.float32)
    return (g * a + 96 * (1 - a)).astype(np.uint8)


def fit(base, master):
    """The base laid over the master: SIFT matches, Lowe's ratio test, a RANSAC similarity (rotation, scale, shift)."""
    sift = cv2.SIFT_create(6000)
    k1, d1 = sift.detectAndCompute(grey(base), None)
    k2, d2 = sift.detectAndCompute(grey(master), None)
    good = [m for m, n in cv2.BFMatcher().knnMatch(d1, d2, k=2) if m.distance < .72 * n.distance]
    src = np.float32([k1[m.queryIdx].pt for m in good])
    dst = np.float32([k2[m.trainIdx].pt for m in good])
    A, inl = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=2.5, maxIters=20000)
    n = int(inl.sum())
    err = np.sqrt(((cv2.transform(src[None], A)[0] - dst) ** 2).sum(1))[inl.ravel() == 1].mean()
    H, W = master.shape[:2]
    out = cv2.warpAffine(base, A, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    s = float(np.hypot(A[0, 0], A[1, 0]))
    return out, dict(matches=len(good), inliers=n, err_px=round(float(err), 2), scale=round(s, 4),
                     rot_deg=round(float(np.degrees(np.arctan2(A[1, 0], A[0, 0]))), 3), shift=[round(float(A[0, 2]), 1), round(float(A[1, 2]), 1)])


def clean(rgba):
    a = rgba[..., 3].astype(np.float32)
    out = rgba.copy()
    out[..., 3] = np.clip((a - 100) * 255 / 140, 0, 255).astype(np.uint8)
    return out


def cut(master, poly):
    H, W = master.shape[:2]
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [np.int32(poly)], 255)
    soft = cv2.GaussianBlur(m.astype(np.float32), (0, 0), FEATHER) / 255
    out = master.copy()
    out[..., 3] = (master[..., 3].astype(np.float32) * soft).astype(np.uint8)
    return out


def crop(rgba, pad=4):
    ys, xs = np.nonzero(rgba[..., 3] > 6)
    x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
    x1, y1 = min(rgba.shape[1], xs.max() + 1 + pad), min(rgba.shape[0], ys.max() + 1 + pad)
    return rgba[y0:y1, x0:x1], [int(x0), int(y0), int(x1 - x0), int(y1 - y0)]


def over(dst, src):
    a = src[..., 3:4].astype(np.float32) / 255
    dst[..., :3] = (src[..., :3] * a + dst[..., :3] * (1 - a)).astype(np.uint8)
    dst[..., 3] = np.maximum(dst[..., 3], src[..., 3])


def poly_mask(shape, poly):
    m = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(m, [np.int32(poly)], 1)
    return m.astype(bool)


def fill_holes(m):
    pad = np.pad((~m).astype(np.uint8), 1, constant_values=1)
    cv2.floodFill(pad, None, (0, 0), 2)
    return m | (pad[1:-1, 1:-1] == 1)


def disk(r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def classes(rgba, names):
    """Colour classes of the inked drawings (RGB, opaque pixels only)."""
    R, G, B = [rgba[..., i].astype(np.int32) for i in range(3)]
    A = rgba[..., 3] > 128
    mn = np.minimum(np.minimum(R, G), B)
    C = {
        "bright": mn > 150,                                                       # beard, fur trim, face highlights
        "skin": (R > 150) & (G > 85) & (B > 55) & (R - B > 25) & (R - G < 115) & (G - B < 90),
        "gold": (R > 150) & (G > 100) & (B < 130) & (R - B > 70),
        "goldshade": (R > 95) & (G > 55) & (B < 70) & (R - B > 50) & (R - G < 80),
        "cream": mn > 175,                                                        # the watch face
        "tattoo": ((G > R + 10) & (G > B)) | ((R > 140) & (G < 90) & (B < 90)) | ((mn > 120) & (np.abs(R - B) < 30)),
        "orange": (R > 120) & (R - B > 70) & (G > 45) & (G < 175) & (R - G > 25),
        "pink": (R > 160) & (G > 80) & (B > 80) & (R - G > 30) & (R - B > 20),
        "antler": (G > 90) & (G >= R - 25) & (G > B + 30),
        "rednose": (R > 140) & (G < 90) & (B < 100),
    }
    out = np.zeros(A.shape, bool)
    for n in names:
        out |= C[n]
    return out & A


def seg_mask(master, P):
    outer = poly_mask(master.shape, P["outer"])
    core = poly_mask(master.shape, P["core"]) & outer
    seed = classes(master, P["cls"]) & outer
    n, lab = cv2.connectedComponents(seed.astype(np.uint8), connectivity=8)
    ids = np.unique(lab[core & seed])
    region0 = (seed if P.get("all") else np.isin(lab, ids[ids > 0])) | core
    # grow out to take the piece's ink outline - through dark pixels only, so it never takes a strip of whatever lies
    # beside the outline (a red coat edge carried along on a moving forearm reads as a splice)
    lum = master[..., :3].astype(np.float32).mean(-1)
    ink = (lum < P.get("ink", 75)) | region0
    region = region0.copy()
    for _ in range(P.get("dil", 4)):
        region = (cv2.dilate(region.astype(np.uint8), disk(1)) > 0) & ink
    region = cv2.dilate(region.astype(np.uint8), disk(1)) > 0
    region = cv2.morphologyEx(region.astype(np.uint8), cv2.MORPH_CLOSE, disk(3)) > 0
    region = fill_holes(region) & outer & (master[..., 3] > 0)
    n, lab, st, _ = cv2.connectedComponentsWithStats(region.astype(np.uint8), connectivity=8)
    if n > 2:                             # the piece, not crumbs of a neighbour that happen to share its colours
        big = st[1:, cv2.CC_STAT_AREA].max()
        keep = np.zeros(n, bool)
        keep[1:] = st[1:, cv2.CC_STAT_AREA] >= .05 * big
        region = keep[lab]
    if P.get("add"):
        region |= poly_mask(master.shape, P["add"]) & (master[..., 3] > 0)
    if P.get("dark_above"):
        y_lim, l_lim = P["dark_above"]
        lum = master[..., :3].astype(np.float32).mean(-1)
        top = np.zeros_like(region)
        top[:y_lim] = True
        keep = poly_mask(master.shape, P["keep"]) if P.get("keep") else np.zeros_like(region)
        region &= ~(top & (lum < l_lim) & ~classes(master, P["cls"]) & ~keep)
        n, lab, st, _ = cv2.connectedComponentsWithStats(region.astype(np.uint8), connectivity=8)
        region = lab == (1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])))   # the forearm, not crumbs of tuft
    if P.get("drop"):                     # bits of another thing caught between the piece's strands (chain links)
        D = P["drop"]
        bad = classes(master, D["cls"])
        bad[:D["below"]] = False
        region &= ~(cv2.dilate(bad.astype(np.uint8), disk(D["grow"])) > 0)
    return region


def soft(mask, s=FEATHER):
    return cv2.GaussianBlur(mask.astype(np.float32), (0, 0), s) if s > 0 else mask.astype(np.float32)


def lerp_rgba(a, b, t):
    """a -> b by t (H, W) in premultiplied space."""
    t = t[..., None]
    aa, ba = a[..., 3:4].astype(np.float32) / 255, b[..., 3:4].astype(np.float32) / 255
    al = aa * (1 - t) + ba * t
    c = (a[..., :3] * aa * (1 - t) + b[..., :3] * ba * t) / np.maximum(al, 1e-4)
    return np.dstack([np.clip(c, 0, 255), np.clip(al * 255, 0, 255)]).astype(np.uint8)


def inpaint(rgba, mask, r=6):
    """Fill `mask` from round it (Telea), colour and alpha alike."""
    m = mask.astype(np.uint8)
    rgb = cv2.inpaint(np.ascontiguousarray(rgba[..., :3]), m, r, cv2.INPAINT_TELEA)
    a = cv2.inpaint(np.ascontiguousarray(rgba[..., 3]), m, r, cv2.INPAINT_TELEA)
    out = rgba.copy()
    out[mask, :3] = rgb[mask]
    out[mask, 3] = a[mask]
    return out


def tufted(shape, polys, seed, amp=5.0, wave=9.0):
    """A fur region whose edge breaks into tufts: the polygons' mask, its edge displaced by smooth noise."""
    m = np.zeros(shape[:2], np.float32)
    for p in polys:
        m = np.maximum(m, poly_mask(shape, p).astype(np.float32))
    d_in = cv2.distanceTransform((m > 0).astype(np.uint8), cv2.DIST_L2, 5)
    d_out = cv2.distanceTransform((m == 0).astype(np.uint8), cv2.DIST_L2, 5)
    sd = d_in - d_out
    rng = np.random.default_rng(seed)
    H, W = shape[:2]
    small = rng.standard_normal((H // int(wave) + 2, W // int(wave) + 2)).astype(np.float32)
    noise = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC)
    m = (sd + amp * noise > 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= 600                   # no stray islands of fur off the edge
    return fill_holes(keep[lab]), sd + amp * noise


def fur_fill(master, region, fur, box, seed, P=30, O=10, tries=160):
    """Fur grown into `region` where `fur` says (image quilting: each patch the best of `tries` random patches of the
    master's own fur inside `box`, matched on what is already laid down, blended across the overlap), edged with ink
    where it meets the clear part."""
    rng = np.random.default_rng(seed)
    H, W = master.shape[:2]
    x0b, y0b, x1b, y1b = box
    rgb = master[..., :3].astype(np.float32)
    lum = rgb.mean(-1)
    R, G = rgb[..., 0], rgb[..., 1]
    okpix = (master[..., 3] > 250) & (lum < 150) & (R - G < 30) & ~classes(master, ["skin", "gold", "bright"])
    ok = cv2.erode(okpix.astype(np.uint8), np.ones((P, P), np.uint8), anchor=(0, 0)) > 0   # patch at (x, y) all fur
    mu = cv2.blur(lum, (P, P), anchor=(0, 0))
    sd = np.sqrt(np.maximum(cv2.blur(lum * lum, (P, P), anchor=(0, 0)) - mu * mu, 0))
    ok &= (mu > 28) & (mu < 80) & (sd > 20)                                                 # strands, not flat black
    cand = np.argwhere(ok[y0b:y1b - P, x0b:x1b - P]) + [y0b, x0b]
    print(f"  fur fill: {len(cand)} source patches")
    ys, xs = np.nonzero(region & fur)
    ry0, ry1, rx0, rx1 = ys.min() - 4, ys.max() + 4, xs.min() - 4, xs.max() + 4
    acc = np.zeros((H, W, 3), np.float32)
    wsum = np.zeros((H, W), np.float32)
    ramp = np.ones(P, np.float32)
    ramp[:O] = np.linspace(.05, 1, O)
    ramp[-O:] = np.linspace(1, .05, O)
    wpatch = np.outer(ramp, ramp)
    step = P - O
    for y in range(ry0, ry1, step):
        for x in range(rx0, rx1, step):
            if not (region & fur)[max(0, y):y + P, max(0, x):x + P].any():
                continue
            ys_, xs_ = slice(y, y + P), slice(x, x + P)
            have = wsum[ys_, xs_] > 0
            best, bd = None, 1e18
            for k in rng.integers(0, len(cand), tries):
                cy, cx = cand[k]
                src = rgb[cy:cy + P, cx:cx + P]
                if have.any():
                    cur = acc[ys_, xs_] / np.maximum(wsum[ys_, xs_], 1e-6)[..., None]
                    d = ((src - cur) ** 2).sum(-1)[have].mean()
                else:
                    d = rng.random()
                if d < bd:
                    best, bd = (cy, cx), d
            cy, cx = best
            acc[ys_, xs_] += rgb[cy:cy + P, cx:cx + P] * wpatch[..., None]
            wsum[ys_, xs_] += wpatch
    col = acc / np.maximum(wsum, 1e-6)[..., None]
    # ink where the fur meets the clear: the last ~3 px of the fur darken to the drawing's black
    din = cv2.distanceTransform(fur.astype(np.uint8), cv2.DIST_L2, 5)
    ink = np.clip(1 - (din - 1) / 3, 0, 1)[..., None]
    col = col * (1 - .85 * ink) + 14 * .85 * ink
    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = np.clip(col, 0, 255)
    out[..., 3] = (np.clip(din / 1.2, 0, 1) * 255 * fur).astype(np.uint8)
    return out


def field(shape, spec, masks=None):
    """A weight field (H, W) in [0, 1]: the product of its terms. ("near", piece, d0, d1): 1 on the piece and out to
    d0 px from it, falling to 0 at d1 - the skin round a rigid piece, so the body beside it follows it a little way
    instead of a gap opening at the seam."""
    H, W = shape[:2]
    f = np.ones((H, W), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    for t in spec:
        k = t[0]
        if k == "poly":
            m = poly_mask(shape, t[1]).astype(np.float32)
            f *= cv2.GaussianBlur(m, (0, 0), t[2]) if t[2] > 0 else m
        elif k == "ellipse":
            cx, cy, rx, ry = t[1]
            m = (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1).astype(np.float32)
            f *= cv2.GaussianBlur(m, (0, 0), t[2])
        elif k == "near":
            dist = cv2.distanceTransform((~masks[t[1]]).astype(np.uint8), cv2.DIST_L2, 5)
            u = np.clip((dist - t[2]) / (t[3] - t[2]), 0, 1)
            f *= 1 - u * u * (3 - 2 * u)
        elif k in ("y", "dist"):
            v = yy if k == "y" else np.hypot(xx - t[1][0], yy - t[1][1])
            a, b = (t[1], t[2]) if k == "y" else (t[2], t[3])
            u = np.clip((v - a) / (b - a), 0, 1)
            f *= u * u * (3 - 2 * u)
    return np.clip(f, 0, 1)


# ---------------------------------------------------------------------------------------------- v2 cut

def cut_v2(name, C):
    master = clean(load(C["master"]))
    base, stat = fit(clean(load(C["base"])), master)
    print(name, "base fit", stat)
    H, W = master.shape[:2]
    d = os.path.join(OUT, name, "parts")
    os.makedirs(d, exist_ok=True)
    masks, layers, vis = {}, {}, {}
    for p, P in C["pieces"].items():                      # the pieces' masks first (a poly piece may subtract others)
        if P["kind"] == "seg":
            masks[p] = seg_mask(master, P)
    for p, P in C["pieces"].items():
        if P["kind"] == "poly":
            m = poly_mask(master.shape, P["poly"]) & (master[..., 3] > 0)
            for q in P.get("minus", []):
                m &= ~masks[q]
            masks[p] = m
    for p, P in C["pieces"].items():
        m = masks[p]
        vis[p] = m.copy()
        pic = master.copy()
        if P.get("ext"):
            # the piece carried on up under the piece that covers its cut end (the forearm into the sleeve, the chain's
            # top link into the fist): each column of its top edge continued up to the strip's top, in its own colour
            # at the edge going into shadow - so a turned piece never shows a cut end, a corner or a block
            E = poly_mask(master.shape, P["ext"])
            ys_e = np.nonzero(E.any(1))[0]
            e_top, e_bot = ys_e.min(), ys_e.max()
            lum = master[..., :3].astype(np.float32).mean(-1)
            strip = np.zeros_like(m)
            for x in np.nonzero((m & E).any(0) | m[min(e_bot + 1, m.shape[0] - 1)])[0]:
                ys = np.nonzero(m[:, x])[0]
                if not len(ys) or ys.min() > e_bot + 2:
                    continue
                yt = ys.min()
                band = [y for y in range(yt, min(yt + 40, m.shape[0])) if m[y, x] and lum[y, x] > 60]
                col = master[band, x, :3].astype(np.float32).mean(0) if band else np.array([40, 30, 30], np.float32)
                for y in range(e_top, yt):
                    u = min(1.0, (yt - y) / 34)
                    pic[y, x, :3] = (col * (1 - .8 * u) + np.array([24, 16, 20]) * .8 * u).astype(np.uint8)
                    pic[y, x, 3] = 255
                    strip[y, x] = True
            # smoothed across (no streaks column to column); its sides keep the piece's ink
            blur = cv2.GaussianBlur(pic[..., :3].astype(np.float32), (0, 0), sigmaX=4, sigmaY=.1)
            pic[strip, :3] = blur[strip].astype(np.uint8)
            side = strip & ~(cv2.erode(strip.astype(np.uint8), np.ones((1, 7), np.uint8)) > 0)
            pic[side, :3] = (pic[side, :3] * .25).astype(np.uint8)
            m = m | strip
        a = soft(m) * (master[..., 3].astype(np.float32) / 255)
        if P.get("ext"):
            a = np.maximum(a, soft(m & poly_mask(master.shape, P["ext"])))
        pic = pic.copy()
        pic[..., 3] = (np.clip(a, 0, 1) * 255).astype(np.uint8)
        layers[p] = pic
        masks[p] = m
    # the body: the master, and under the pieces that move off their spot what shows there
    body = master.copy()
    for names, src in C["under"]:
        reg = np.zeros((H, W), bool)
        for q in names:
            reg |= vis[q]                 # what the piece shows at rest (not the strip hidden under another piece)
        reg = cv2.dilate(reg.astype(np.uint8), disk(3)) > 0
        t = soft(reg, 1.2)
        if src == "base":
            under = base
        elif src.startswith("base+edge"):
            # the base inside, but its outer band (what a turn of the piece first uncovers) carried in from the master
            # round it: the redrawn base's own edges lie a little off the master's (Brutus's orange cheek line ran
            # across his white ruff when his head snapped up)
            nb = int(src.split(":")[1])
            ys, xs = np.nonzero(reg)
            y0, x0 = max(0, ys.min() - 24), max(0, xs.min() - 24)
            y1, x1 = min(H, ys.max() + 25), min(W, xs.max() + 25)
            ip = master.copy()
            ip[y0:y1, x0:x1] = inpaint(master[y0:y1, x0:x1], reg[y0:y1, x0:x1], 9)
            core = cv2.erode(reg.astype(np.uint8), disk(nb)) > 0
            under = lerp_rgba(ip, base, soft(core, 3.0))
        elif src == "inpaint":
            under = inpaint(master, cv2.dilate(reg.astype(np.uint8), disk(2)) > 0, 9)
        else:
            F = C["fills"][src.split(":")[1]]
            fur, _ = tufted(master.shape, F["fur"], 11)
            under = fur_fill(master, cv2.dilate(reg.astype(np.uint8), disk(8)) > 0, fur, F["src_box"], 5)
        body = lerp_rgba(body, under, t)
        under_all = reg if "under_all" not in dir() else (under_all | reg)
    # a scrap the fill left standing on its own (the redrawn base's coat edge lies ~20 px off the master's, so under
    # the hanging forearm it drew a loose sliver of red beside the coat) is not part of him: gone
    n, lab, st, _ = cv2.connectedComponentsWithStats((body[..., 3] > 8).astype(np.uint8), connectivity=8)
    if n > 2:
        area = st[:, cv2.CC_STAT_AREA]
        inside = np.bincount(lab[under_all], minlength=n)
        drop = (area < .01 * area[1:].max()) & (inside > .5 * area)
        drop[0] = False
        body[drop[lab]] = 0
        print(f"  body: {int(drop.sum())} loose scraps of fill dropped ({int(area[drop].sum())} px)")
    layers["body"] = body
    meta = dict(art=[W, H], order=C["order"], fit=stat, parts={}, version=2)
    rebuilt = np.zeros_like(master)
    for p in C["order"]:
        pic, box = crop(layers[p])
        Image.fromarray(pic).save(os.path.join(d, p + ".png"))
        meta["parts"][p] = dict(box=box)
        over(rebuilt, layers[p])
    # the weight fields, quarter res
    fl = {}
    for f, spec in C["fields"].items():
        fl[f] = (cv2.resize(field(master.shape, spec, masks), (W // FIELD_SCALE, H // FIELD_SCALE), interpolation=cv2.INTER_AREA) * 255).round().astype(np.uint8)
    np.savez_compressed(os.path.join(d, "fields.npz"), **fl)
    meta["fields"] = dict(names=list(fl), scale=FIELD_SCALE)
    json.dump(meta, open(os.path.join(d, "parts.json"), "w"), indent=1)
    # check sheet: master | rebuilt | body alone | pieces on their own
    bg = np.zeros((H, W * 4, 4), np.uint8); bg[..., :3] = (60, 64, 80); bg[..., 3] = 255
    pieces_only = np.zeros_like(master)
    for p in C["order"][1:]:
        over(pieces_only, layers[p])
    for i, im in enumerate((master, rebuilt, body, pieces_only)):
        tile = bg[:, i * W:(i + 1) * W].copy(); over(tile, im); bg[:, i * W:(i + 1) * W] = tile
    Image.fromarray(bg).convert("RGB").resize((W * 2, H // 2)).save(os.path.join(OUT, name, "_check.png"))
    diff = np.abs(rebuilt[..., :3].astype(int) - master[..., :3].astype(int)).mean(-1)[master[..., 3] > 200]
    print(f"  {len(C['order'])} layers; rebuilt vs master mean abs diff {diff.mean():.2f} (0 = exact), "
          f"max {diff.max()}, >24: {(diff > 24).mean() * 100:.2f}% of px")


def cut_v1(name, C):
    master = clean(load(C["master"]))
    base, stat = fit(clean(load(C["base"])), master)
    print(name, "base fit", stat)
    d = os.path.join(OUT, name, "parts")
    os.makedirs(d, exist_ok=True)
    layers = {"base": base}
    for p, poly in C["pieces"].items():
        layers[p] = cut(master, poly)
    meta = dict(art=[master.shape[1], master.shape[0]], order=C["order"], fit=stat, parts={})
    H, W = master.shape[:2]
    rebuilt = np.zeros_like(master)
    for p in C["order"]:
        pic, box = crop(layers[p])
        Image.fromarray(pic).save(os.path.join(d, p + ".png"))
        meta["parts"][p] = dict(box=box)
        over(rebuilt, layers[p])
    json.dump(meta, open(os.path.join(d, "parts.json"), "w"), indent=1)
    bg = np.zeros((H, W * 3, 4), np.uint8); bg[..., :3] = (60, 64, 80); bg[..., 3] = 255
    for i, im in enumerate((master, rebuilt, base)):
        tile = bg[:, i * W:(i + 1) * W].copy(); over(tile, im); bg[:, i * W:(i + 1) * W] = tile
    Image.fromarray(bg).convert("RGB").resize((W * 3 // 2, H // 2)).save(os.path.join(OUT, name, "_check.png"))
    diff = np.abs(rebuilt[..., :3].astype(int) - master[..., :3].astype(int)).mean(-1)[master[..., 3] > 200]
    print(f"  {len(C['order'])} layers; rebuilt vs master mean abs diff {diff.mean():.2f} (0 = exact)")


def main(names):
    for name in names:
        C = CHARS[name]
        (cut_v2 if "fields" in C else cut_v1)(name, C)


if __name__ == "__main__":
    main(sys.argv[1:] or ["santa", "brutus"])
