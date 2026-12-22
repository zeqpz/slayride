"""Santa's hands put right (owner, 2026-12-22: "Santas hand often is facing the wrong way and is to large").

THE PAGE MIRRORS HIM: what a sheet or an atlas shows on the right, the player sees on the left. Judge a hand on screen
(tools/slayride/chars/hands_sheet.py), never on the atlas. On screen the raised arm is his RIGHT arm:
  palm to us, fingers up: thumb on the viewer's right      back to us, fingers up: thumb on the viewer's left
  the watch's face is on the back of the wrist; from the palm side there is only the strap and its clasp

What this does to the drawings, in the sheets' own px, before cut_acts.py places them (so every outfit gets the same):
  MIRROR   light, cigar, coin, mug, list, rope were drawn as the other hand: turned over about the middle of their cuff.
           A cigar's lit end and the cord to the board still have to point at the reels: those are laid in again unmirrored
  point    a new drawing out of two old ones: the front fist, its first finger replaced by the open hand's
  strap    open, fist, rope, point, and the raised hand of the whole-body "rain": no dial on the inside of a wrist
  belly    its thumb, which was hidden: along the top edge, so it can only be a right hand
  whip     the raised fist of that painting was a left one too: turned over about the forearm, under the watch band
and SIZE: every hand is brought to the size of the one that holds the leash in the master painting (28 art px to a finger,
an open hand about 200 long) by a scale that runs smoothly down the forearm - the cuff keeps its size, the arm
narrows to the wrist, the hand is all one scale (taper / untaper; santa_rig.py puts the bones through the same map)."""
import math

import numpy as np
try:
    import cv2
except ImportError:                      # (inside Blender: only the map is wanted there)
    cv2 = None

PAD = 220                               # room round a sheet, so a turned-over drawing never meets its neighbour
INK = np.array((20, 10, 10), np.float32)
FLIP = {"a_light": 742, "a_rope": 1310, "a_cigar": 208, "a_mug": 1184, "a_list": 134, "a_coin": 1256, "a_hold": 742, "a_flick": 742, "a_many": 742}     # about this x (the cuff's middle)
# The size of a hand, comparably: the row of its four fingers (or as many as show), outline to outline, by the number of fingers -
# read off the drawings by eye on a 10 px grid (+-2 px): (from, to, fingers), in the drawing's own px. FINGER is that width on the
# hand that holds the leash; every drawing is scaled to it. A new drawing: measure it, add it here, run check_hands.py.
ROW = {"a_fist": ((1172, 583), (1333, 640), 4), "a_point": ((1172, 583), (1333, 640), 4), "a_rope": ((1178, 140), (1342, 90), 4), "a_open": ((735, 610), (868, 690), 4),
       "a_list": ((207, 520), (352, 530), 4), "a_mug": ((1275, 107), (1280, 232), 3), "a_light": ((880, 115), (895, 240), 3), "a_belly": ((100, 215), (205, 315), 4),
       "a_watch": ((700, 37), (592, 165), 4), "a_coin": ((1268, 498), (1284, 538), 1), "a_cigar": ((203, 575), (243, 592), 1), "l_pull": ((950, 565), (905, 735), 4),
       "a_hold": ((768, 400), (905, 335), 4), "a_flick": ((775, 365), (925, 330), 4), "a_many": ((763, 380), (915, 345), 4),
       "arm_l": ((18, 975), (118, 925), 4)}
row = lambda n: math.dist(*ROW[n][:2]) / ROW[n][2]
FINGER = row("arm_l")
SIZE = {n: round(FINGER * 1.03 / row(n), 3) for n in ROW if n != "arm_l"}          # art px to a px of the drawing, at the hand
WHIP_CHAIN = (-10, 26)                  # the chain in the whip painting comes down with the fist (sheet px)
WHIP_LINK = 74                          # a bone of the chain he cracks, art px


# ------------------------------------------------------------------ the scale down the forearm
def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def _U(u, u0, u1, k, more=0.0):                                 # how far along the arm u lands: the integral of the scale
    t = np.clip((u - u0) / (u1 - u0), 0, 1)
    ramp = (u1 - u0) * (t - (1 - k) * (t ** 3 - t ** 4 / 2))     # (the integral of 1 - (1-k) * smooth(t))
    return np.where(u < u0, u, u0 + ramp + more * t ** 3 * (10 - 15 * t + 6 * t * t) + np.maximum(0, u - u1) * k)


def taper(tp, x, y):
    """Art px as drawn -> art px with the hand at its size. tp: [cx, cy, ux, uy, u0, u1, k, more] - the cuff's middle,
    the way down the arm, where the scale starts and where it has reached k; more: px added to the forearm's length."""
    if not tp:
        return x, y
    cx, cy, ux, uy, u0, u1, k, more = tp
    dx, dy = np.asarray(x, float) - cx, np.asarray(y, float) - cy
    u, v = dx * ux + dy * uy, -dx * uy + dy * ux
    s = 1 - (1 - k) * smooth((u - u0) / (u1 - u0))
    U, V = _U(u, u0, u1, k, more), v * s
    return cx + U * ux - V * uy, cy + U * uy + V * ux


def untaper(tp, x, y):
    if not tp:
        return x, y
    cx, cy, ux, uy, u0, u1, k, more = tp
    dx, dy = np.asarray(x, float) - cx, np.asarray(y, float) - cy
    U, V = dx * ux + dy * uy, -dx * uy + dy * ux
    g = np.linspace(u0, u1, 400)
    G = _U(g, u0, u1, k, more)
    u = np.where(U < u0, U, np.where(U > G[-1], u1 + (U - G[-1]) / k, np.interp(U, G, g)))
    v = V / (1 - (1 - k) * smooth((u - u0) / (u1 - u0)))
    return cx + u * ux - v * uy, cy + u * uy + v * ux


def lay(src, M, tp, box, pad=0, over=3):
    """`src` (RGBA, a sheet with `pad` px of room round it) through the affine M (sheet px -> art px) and the taper, cut to
    box. Drawn `over` times too large and brought down, once: the ink stays as sharp as the sheet has it."""
    x0, y0, w, h = box
    gx, gy = np.meshgrid(x0 + (np.arange(w * over) + .5) / over, y0 + (np.arange(h * over) + .5) / over)
    ax, ay = untaper(tp, gx, gy)
    A = np.linalg.inv(np.array([[*M[0]], [*M[1]], [0, 0, 1.0]]))
    sx, sy = A[0, 0] * ax + A[0, 1] * ay + A[0, 2], A[1, 0] * ax + A[1, 1] * ay + A[1, 2]
    pm = src.astype(np.float32).copy()
    pm[..., :3] *= pm[..., 3:4] / 255
    big = cv2.remap(pm, (sx + pad - .5).astype(np.float32), (sy + pad - .5).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    out = cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA)
    al = np.clip(out[..., 3:4], 0, 255)
    return np.dstack([np.clip(np.where(al > .5, out[..., :3] * 255 / np.maximum(al, 1), 0), 0, 255), al]).astype(np.uint8)


def bounds(mask, M, tp, pad=0):
    ys, xs = np.nonzero(mask)
    j = np.random.RandomState(1).choice(len(xs), min(len(xs), 60000), replace=False) if len(xs) > 60000 else slice(None)
    e = np.concatenate([np.stack([xs[j], ys[j]], 1), np.stack([[xs.min(), xs.max(), xs[ys.argmin()], xs[ys.argmax()]], [ys[xs.argmin()], ys[xs.argmax()], ys.min(), ys.max()]], 1)])
    x, y = e[:, 0] - pad + .5, e[:, 1] - pad + .5
    X, Y = taper(tp, M[0][0] * x + M[0][1] * y + M[0][2], M[1][0] * x + M[1][1] * y + M[1][2])
    a, b = math.floor(X.min() - 4), math.floor(Y.min() - 4)
    return [a, b, math.ceil(X.max() + 4) - a, math.ceil(Y.max() + 4) - b]


# ------------------------------------------------------------------ painting
def pad(a):
    return cv2.copyMakeBorder(a, PAD, PAD, PAD, PAD, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))


def poly_mask(shape, pts, soft=.8):
    """A polygon (sheet px) on a padded sheet, as 0..1."""
    m = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(m, [np.round((np.array(pts, float) + PAD) * 8).astype(np.int32)], 255, cv2.LINE_AA, 3)
    m = m.astype(np.float32) / 255
    return cv2.GaussianBlur(m, (0, 0), soft) if soft else m


def over(dst, src, m=None):
    """src (RGBA) over dst (RGBA), through a mask; straight alpha."""
    sa = src[..., 3:4].astype(np.float32) / 255 * (1 if m is None else m[..., None])
    da = dst[..., 3:4].astype(np.float32) / 255
    oa = sa + da * (1 - sa)
    rgb = (src[..., :3] * sa + dst[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-4)
    return np.dstack([rgb, oa * 255]).clip(0, 255).astype(np.uint8)


def cut(a, m):                                                   # the part of `a` under a mask
    o = a.copy(); o[..., 3] = (o[..., 3] * m).astype(np.uint8)
    return o


def moved(a, M):
    """`a` (padded) through an affine in sheet px."""
    M = np.array(M, float)
    M[:, 2] += PAD - M[:, :2] @ (PAD, PAD)
    pm = a.astype(np.float32); pm[..., :3] *= pm[..., 3:4] / 255
    o = cv2.warpAffine(pm, M, (a.shape[1], a.shape[0]), flags=cv2.INTER_CUBIC)
    al = np.clip(o[..., 3:4], 0, 255)
    return np.dstack([np.where(al > .5, o[..., :3] * 255 / np.maximum(al, 1), 0), al]).clip(0, 255).astype(np.uint8)


def turn(deg, k, src, dst, flip=False):
    """Affine: scale k, turn (deg CCW on screen), optionally mirrored first (x), taking src to dst (sheet px)."""
    t = math.radians(deg)
    R = np.array([[math.cos(t), math.sin(t)], [-math.sin(t), math.cos(t)]]) * k
    if flip:
        R = R @ np.array([[-1, 0], [0, 1]])
    d = np.array(dst, float) - R @ np.array(src, float)
    return np.hstack([R, d[:, None]])


def flip_x(a, ax):                                               # over about the vertical through sheet x = ax
    return moved(a, [[-1, 0, 2 * ax], [0, 1, 0]])


def ink_edge(a, m, w=7.0):
    """Where a cut has left a silhouette without its outline (inside mask m): the outline again, w px of it."""
    inside = (a[..., 3] > 128).astype(np.uint8)
    d = cv2.distanceTransform(inside, cv2.DIST_L2, 5)
    k = (np.clip(w + .5 - d, 0, 1) * m * (inside > 0))[..., None]
    o = a.astype(np.float32); o[..., :3] = o[..., :3] * (1 - k) + INK * k
    return o.astype(np.uint8)


def stroke(a, pts, w, closed=False, colour=INK):
    z = np.zeros(a.shape[:2], np.uint8)
    cv2.polylines(z, [np.round((np.array(pts, float) + PAD) * 8).astype(np.int32)], closed, 255, w, cv2.LINE_AA, 3)
    k = (z / 255.0)[..., None]
    o = a.astype(np.float32)
    o[..., :3] = o[..., :3] * (1 - k) + np.array(colour, np.float32) * k
    o[..., 3:] = np.maximum(o[..., 3:], k * 255)
    return o.astype(np.uint8)


def curve(P, n=60):
    """A smooth line through points (Catmull-Rom)."""
    P = np.array(P, float)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(Q) - 2):
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        a, b, c, d = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(out + [P[-1:]])


def strap(a, line, hw, dial, skin, arm=(0, 1), clasp=.5):
    """The inside of the wrist: the dial taken away, the bracelet carried on across it with its folding clasp.
    line: the band's middle, one edge of the wrist to the other (sheet px); hw: half its height; dial: (x, y, r) of what goes;
    skin: (x, y) offsets of clean skin to fill the dial's top and bottom from; arm: the way down the forearm (a band's links
    stay square to it all the way round); clasp: where along the line it sits."""
    S = 4
    x, y, r = dial
    H, W = a.shape[:2]
    # the skin the dial stood on
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    m = np.clip(r + 1 - np.hypot(xx - PAD - x, yy - PAD - y), 0, 1)
    up = (yy - PAD) < y
    for (dx, dy), part in zip(skin, (up, ~up)):
        a = over(a, moved(a, [[1, 0, dx], [0, 1, dy]]), cv2.GaussianBlur(m * part, (0, 0), 1.2) * part)
    # the band over it, link by link, in a picture 4x as large
    c = curve(line)
    seg = np.hypot(*np.diff(c, axis=0).T); L = np.concatenate([[0], np.cumsum(seg)])
    X0, Y0 = c.min(0) - hw * 2; X1, Y1 = c.max(0) + hw * 2
    w, h = int((X1 - X0) * S), int((Y1 - Y0) * S)
    B = np.zeros((h, w, 4), np.float32)

    def P(s, v):                                                  # along the band, across it
        s = np.clip(s, 0, L[-1])
        return ((np.interp(s, L, c[:, 0]) + arm[0] * v * hw - X0) * S, (np.interp(s, L, c[:, 1]) + arm[1] * v * hw - Y0) * S)

    def quad(s0, s1, v0, v1, col, grow=0.0):
        n = 8
        pts = [P(s, v0) for s in np.linspace(s0, s1, n)] + [P(s, v1) for s in np.linspace(s1, s0, n)]
        z = np.zeros((h, w), np.uint8)
        cv2.fillPoly(z, [np.round(np.array(pts) * 8).astype(np.int32)], 255, cv2.LINE_AA, 3)
        if grow:
            z = cv2.dilate(z, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(grow * 2 * S) | 1,) * 2))
        k = (z / 255.0)[..., None]
        B[..., :3] = B[..., :3] * (1 - k) + np.array(col, np.float32) * k; B[..., 3:] = np.maximum(B[..., 3:], k * 255)
    s0, s1 = [float(L[np.argmin(np.hypot(c[:, 0] - q, c[:, 1] - np.interp(q, *zip(*sorted(map(tuple, c.tolist()))))))]) for q in (x - r - 1, x + r + 1)]
    s0, s1 = min(s0, s1), max(s0, s1)
    quad(s0, s1, -1, 1, INK, 2.6)
    dark, mid, lite = (168, 104, 16), (222, 160, 34), (255, 218, 104)
    n = max(4, round((s1 - s0) / 10)); d = (s1 - s0) / n
    for row, (v0, v1) in enumerate(((-.94, -.36), (-.28, .28), (.36, .94))):
        for i in range(-1, n + 1):
            p, q = s0 + (i + (.5 if row == 1 else 0)) * d + .9, s0 + (i + 1 + (.5 if row == 1 else 0)) * d - .9
            p, q = max(p, s0), min(q, s1)
            if q - p < 2: continue
            quad(p, q, v0, v1, dark); quad(p + .6, q - .8, v0 + .03, v1 - .12, mid); quad(p + 1.2, q - (q - p) * .45, v0 + .08, v0 + .26, lite)
    k = s0 + (s1 - s0) * clasp                                   # the clasp: one plain plate, its edges turned
    quad(k - 13, k + 13, -1.06, 1.06, INK, 2.2); quad(k - 12, k + 12, -1.0, 1.0, dark); quad(k - 11, k + 10, -.94, .76, mid)
    quad(k - 9, k + 6, -.74, -.42, lite); quad(k - 9, k - 1, -.26, -.12, lite)
    quad(k - 11, k + 11, .34, .46, (96, 54, 8)); quad(k + 7.5, k + 8.6, -.9, .34, (128, 76, 10))
    pm = B.copy(); pm[..., :3] *= pm[..., 3:4] / 255
    big = np.zeros((H, W, 4), np.float32)
    T = np.array([[1 / S, 0, X0 + PAD], [0, 1 / S, Y0 + PAD]], float)
    cv2.warpAffine(cv2.GaussianBlur(pm, (0, 0), S * .42), T, (W, H), big, cv2.INTER_LINEAR)
    al = np.clip(big[..., 3:4], 0, 255)
    return over(a, np.dstack([np.where(al > .5, big[..., :3] * 255 / np.maximum(al, 1), 0), al]).clip(0, 255).astype(np.uint8))


# ------------------------------------------------------------------ one drawing at a time
FIST_STRAP = dict(line=[(1183, 763), (1206, 774), (1232, 780), (1262, 781), (1290, 770), (1311, 752)], hw=18.5, dial=(1262, 780, 36), skin=((-2, 30), (4, -34)), arm=(.03, 1))
OPEN_STRAP = dict(line=[(674, 764), (690, 777), (708, 787), (738, 801), (766, 806), (786, 803), (801, 796)], hw=17, dial=(740, 800, 34), skin=((2, 30), (6, -40)), arm=(-.12, .99))
ROPE_STRAP = dict(line=[(1219, 268), (1236, 277), (1256, 279), (1290, 270), (1312, 256), (1328, 243)], hw=17, dial=(1292, 264, 35), skin=((-30, 34), (-6, -46)), arm=(.24, .97))
RAIN_STRAP = dict(line=[(826, 145), (846, 153), (863, 166), (876, 180), (885, 191)], hw=11.5, dial=(869, 168, 23), skin=((-14, 24), (20, -26)), arm=(-.72, .69))


CORD_AT = (1424, 170)                     # where the cord comes out from under his little finger (it was drawn from 1345, 108)


def d_fist(a, sheet):
    return strap(a, **FIST_STRAP)


def d_open(a, sheet):
    return strap(a, **OPEN_STRAP)


def d_point(a, sheet):
    """The front fist with its first finger out: the finger is the open hand's (its palm side, as here), standing where the
    fist's was, behind the thumb and the next finger."""
    f = pad(sheet["one"]("a_fist"))
    f = strap(f, **FIST_STRAP)
    idx = [(1160, 520), (1229, 520), (1226, 556), (1220, 570), (1213, 580), (1207, 592), (1205, 612), (1206, 634), (1212, 650), (1200, 652), (1186, 645), (1181, 637), (1192, 624),
           (1201, 610), (1203, 594), (1197, 583), (1186, 580), (1176, 588), (1166, 592)]
    body = cut(f, 1 - poly_mask(f.shape, idx, .7))
    o = pad(sheet["one"]("a_open"))
    # its first finger down into the palm: straightened up
    fin = cut(o, poly_mask(o.shape, [(738, 640), (741, 600), (752, 560), (764, 512), (790, 500), (812, 515), (808, 560), (794, 610), (786, 626), (782, 690), (730, 690)], .7))
    fin = moved(fin, turn(20, 1.14, (764, 612), (1197, 592)))
    return over(fin, body)


FLAME = [(622, -60), (690, -60), (690, 66), (678, 78), (632, 78), (622, 66)]     # the lighter's, down to the chimney (sheet px, turned over)
LOOSE = {"a_rope": "a_cord", "a_light": "a_flame"}                                # what moves by itself is a piece of its own


def d_rope(a, sheet):
    """Turned over, his fist; the cord not: its loose end at his side of the hand, its long end to the reels."""
    ax = FLIP["a_rope"]
    tas = [(1179, 137), (1197, 150), (1207, 172), (1200, 180), (1168, 192), (1150, 230), (1140, 262), (1150, 380), (1020, 380), (1020, 250), (1080, 170), (1140, 128)]
    end = [(1342, 70), (1346, 92), (1358, 104), (1370, 118), (1377, 142), (1400, 170), (1530, 230), (1530, 60)]
    little = [(1204, 96), (1190, 108), (1176, 132), (1180, 140), (1196, 151), (1206, 172), (1216, 192), (1240, 190), (1250, 150), (1240, 110)]
    mt, me = poly_mask(a.shape, tas, .6), poly_mask(a.shape, end, .6)
    fist = strap(cut(a, np.clip(1 - mt - me, 0, 1)), **ROPE_STRAP)
    fist = ink_edge(fist, poly_mask(a.shape, [(1165, 150), (1215, 165), (1215, 196), (1165, 200)], 3), 6)
    top = flip_x(cut(fist, poly_mask(a.shape, little, .6)), ax)
    fist = flip_x(fist, ax)
    cord = cut(a, me)
    cord = over(moved(cut(cord, poly_mask(a.shape, [(1330, 60), (1428, 60), (1414, 190), (1330, 190)], .6)), [[1, 0, -45], [0, 1, -15]]), cord)       # (a twist more of it: it goes on under his little finger)
    long = moved(cord, turn(0, 1, (1345, 108), CORD_AT))
    loose = moved(cut(a, mt), turn(0, 1, (1192, 158), (2 * ax - 1332, 108)))
    if sheet.get("part") == "loose":                                  # (it swings: a piece of its own, or it drags the sleeve's fur with it)
        return loose
    fist = over(over(fist, long), top)
    return over(loose, fist) if sheet.get("part") == "whole" else fist


def d_light(a, sheet):
    """Turned over; the flame a piece of its own: shrunk to nothing inside the drawing it left a torn tongue over the wick."""
    a = flip_x(a, FLIP["a_light"])
    if sheet.get("part") == "whole":
        return a
    m = poly_mask(a.shape, FLAME, .5)
    return cut(a, m) if sheet.get("part") == "loose" else stroke(cut(a, 1 - m), [(638, 80), (672, 80)], 4)


def d_cigar(a, sheet):
    """Turned over; the cigar the other way round: held between the same two fingers, behind the first one, its lit end out
    past his knuckles at the reels, its short end by the fingertips."""
    ax = FLIP["a_cigar"]
    cig = [(268, 596), (264, 574), (290, 566), (386, 560), (410, 558), (424, 574), (424, 596), (412, 612), (386, 612), (334, 610), (318, 596), (296, 588), (284, 590)]
    m = poly_mask(a.shape, cig, .5)
    hand = cut(a, 1 - m)
    # the second finger went behind it: its missing length, in its own skin
    gap = [(301, 600), (304, 578), (312, 556), (350, 552), (352, 576), (345, 596), (333, 616), (320, 610)]
    skin = np.zeros_like(a); skin[..., :3] = (232, 150, 122); skin[..., 3] = 255
    skin = cut(over(skin, moved(a, [[1, 0, 98], [0, 1, 2]])), poly_mask(a.shape, gap, .8))
    skin = stroke(skin, curve([(352, 562), (351, 578), (343, 600), (331, 616)]), 6); skin = stroke(skin, curve([(313, 562), (307, 577), (301, 592)]), 6)
    hand = over(skin, hand)
    # (the cigar's own shadow and outline are still on the finger where it lay: skin over them, up to the finger's edge)
    joint = [(308, 562), (326, 566), (347, 566), (345, 582), (339, 596), (330, 608), (318, 606), (306, 598), (305, 580)]
    hand = over(hand, cut(moved(a, [[1, 0, 98], [0, 1, 4]]), poly_mask(a.shape, joint, 1.4)))
    hand = stroke(hand, [(250, 606), (254, 610)], 9)
    hand = flip_x(hand, ax)
    # the cigar whole: its drawn lit end, the same leaf again behind it, the end he smokes from
    lit = cut(a, poly_mask(a.shape, [(340, 567), (384, 562), (424, 552), (428, 618), (340, 618)], .5))
    leaf = cut(a, poly_mask(a.shape, [(343, 567), (384, 562), (384, 618), (343, 618)], 2.2))
    bar = np.zeros_like(a)
    for i in range(4, 0, -1):
        bar = over(bar, moved(leaf, [[1, 0, -33 * i], [0, 1, 1.0 * i]]))
    bar = over(bar, lit)
    end = 236
    bar = cut(bar, 1 - poly_mask(a.shape, [(0, 500), (end, 500), (end + 7, 572), (end, 588), (end + 7, 604), (end, 660), (0, 660)], .5))
    bar = ink_edge(bar, poly_mask(a.shape, [(end - 20, 540), (end + 16, 540), (end + 16, 640), (end - 20, 640)], 1), 6)
    bar = moved(bar, turn(6, .94, (300, 588), (186, 592)))
    # over the second finger, under the first
    first = [(2 * ax - x, y) for x, y in ((186, 700), (180, 620), (206, 560), (250, 524), (300, 508), (322, 528), (312, 552), (282, 572), (262, 590), (252, 616), (238, 640))]
    out = over(hand, bar)
    return over(out, cut(hand, poly_mask(a.shape, first, .7)))


def d_belly(a, sheet):
    """The resting hand gets its thumb: the lighter hand's, along the top edge, behind the knuckles."""
    l = pad(sheet["other"]("arms", "a_light"))
    th = cut(l, poly_mask(l.shape, [(700, 214), (706, 120), (724, 74), (780, 66), (806, 78), (803, 92), (790, 100), (774, 112), (764, 128), (762, 150), (770, 200), (760, 230)], .8))
    th = moved(th, turn(38, 1.0, (735, 180), (246, 228), flip=True))
    return over(ink_edge(th, np.ones(th.shape[:2], np.float32), 5.5), a)


def d_pull(a, sheet):
    """The leash arm's drawing is right; its chain gets two more pairs of links, so it still reaches the collar from a smaller fist."""
    P0, P1, N = 778, 875, 2                                        # the links repeat every 97 rows
    o = a.copy(); t, b = PAD + P0, PAD + P1; per = b - t
    x0, x1 = PAD + 820, PAD + 915
    for i in range(N):
        o[b + per * i:b + per * (i + 1), x0:x1] = a[t:b, x0:x1]
    tail = a[b:b + 150, x0:x1]
    o[b + per * N:b + per * N + 150, x0:x1] = tail
    return o


DRAW = {"l_pull": d_pull, "a_light": d_light, "a_fist": d_fist, "a_open": d_open, "a_point": d_point, "a_rope": d_rope, "a_cigar": d_cigar, "a_belly": d_belly}


def drawing(name, own, one, other, part=None):
    """One forearm drawing put right: a padded sheet with only it on. own: the drawing as cut from its sheet; one(name) /
    other(sheet, name): another drawing, from this sheet or another; part: "loose" (LOOSE) / "whole"."""
    a = pad(own)
    if name in DRAW:
        return DRAW[name](a, {"one": one, "other": other, "part": part})
    return flip_x(a, FLIP[name]) if name in FLIP else a


def flip_pt(name, x):
    return 2 * FLIP[name] - x if name in FLIP else x


# ------------------------------------------------------------------ the coin on his thumb
COIN = 86                               # its width in the hand and as it leaves it, art px (drawn at 82: his hand was made smaller, it was not)
COIN_SITS = (890.0, 313.0)              # where the coin's lower edge rests on the thumb, art px of the hand as drawn


def bare_thumb(a):
    """The fist that holds the coin, without it (a: its piece on the whole art canvas): the coin is a piece of its own now, so it can
    hop on his thumb and leave it. What it covered - the ball of the thumb, the first finger's tip - painted in."""
    p = pad(a)
    t = np.linspace(0, math.pi, 60)
    coin = [(890 + 44 * math.cos(u), 285 - 25 * math.sin(u)) for u in t] + [(890 - 44 * math.cos(u), 292 + 24 * math.sin(u)) for u in t]
    p = cut(p, 1 - poly_mask(p.shape, coin, .5))
    skin = np.zeros_like(p); skin[..., :3] = (236, 146, 122); skin[..., 3] = 255
    lit = skin.copy(); lit[..., :3] = (250, 190, 164)
    ball = curve([(876, 319), (881, 309), (893, 302), (908, 299), (922, 300), (932, 305), (938, 314)])
    tip = curve([(846, 299), (855, 297), (865, 300), (873, 307), (879, 318)])
    under = np.zeros_like(p)
    for c, low in ((tip, [(876, 326), (858, 318), (846, 306)]), (ball, [(936, 322), (915, 326), (884, 326)])):
        under = over(under, cut(skin, poly_mask(p.shape, np.vstack([c, low]), .4)))
    under = over(under, cut(lit, poly_mask(p.shape, [(888, 309), (902, 304), (918, 304), (926, 308), (910, 309), (894, 313)], 1.4) * .85))
    under = stroke(stroke(under, tip, 3), ball, 3)
    return over(under, p)[PAD:-PAD, PAD:-PAD]


def coin(src):
    """The coin as it lies on his thumb: (picture, box) - art px, before the hand it lies in was brought to size."""
    k = COIN / 189.0
    h, w = src.shape[:2]
    X, Y = COIN_SITS
    M = turn(0, k, (99.5, 120), (X, Y))
    box = [math.floor(M[0][2]) - 2, math.floor(M[1][2]) - 2, math.ceil(w * k) + 4, math.ceil(h * k) + 4]
    return lay(src, M, None, box), box


# ------------------------------------------------------------------ the two whole-body paintings
def biggest(a):
    n, lab, st, _ = cv2.connectedComponentsWithStats((a[..., 3] > 60).astype(np.uint8), connectivity=8)
    k = cv2.dilate((lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))).astype(np.uint8), np.ones((5, 5), np.uint8))
    return cut(a, k.astype(np.float32))


def painting(name, a):
    if name == "rain":
        return strap(pad(a), **RAIN_STRAP)[PAD:-PAD, PAD:-PAD]
    if name != "whip":
        return a
    p = pad(a)
    # the fist above the watch band, without the chain that comes out of it
    fist = [(856, 200), (836, 170), (838, 120), (860, 94), (902, 84), (929, 92), (933, 112), (938, 124), (948, 128), (962, 124), (996, 140), (1014, 172), (1014, 212), (996, 246),
            (962, 268), (944, 262), (930, 257), (908, 250), (890, 238), (872, 222)]
    chain = [(929, 114), (926, 98), (931, 82), (943, 69), (956, 61), (961, 47), (974, 31), (993, 23), (1009, 27), (1017, 46), (1011, 67), (999, 83), (991, 90), (989, 104),
             (977, 121), (958, 129), (950, 128), (944, 131), (930, 122)]
    m = poly_mask(p.shape, fist, .7)
    c, w = np.array((925.0, 178.0)), np.array((880.0, 246.0))       # the fist's middle, the wrist's: the forearm's line
    u = (c - w) / np.hypot(*(c - w))
    R = 2 * np.outer(u, u) - np.eye(2)                                # over about that line, and a little smaller: it is a punch at us, not a ham
    R = R * .86
    M = np.hstack([R, (w + (c - w) * .74 - R @ c)[:, None]])
    turned = moved(cut(p, m * (1 - poly_mask(p.shape, chain, .6))), M)
    # (where the chain lay against his fingers their outline had been the chain's: drawn again)
    near = M @ (938, 118, 1)
    turned = ink_edge(biggest(turned), poly_mask(p.shape, [(near[0] + 24 * math.cos(t), near[1] + 24 * math.sin(t)) for t in np.linspace(0, 6.28, 24)], 2), 5)
    # (his thumb's end had been the chain's edge too: rounded off, its outline drawn again)
    tip = curve([(937, 161), (942, 168), (949, 175), (957, 179), (965, 178), (973, 181), (978, 189), (981, 201)])
    turned = cut(turned, 1 - poly_mask(p.shape, np.vstack([tip, [(1030, 201), (1030, 150), (941, 157)]]), .5))
    turned = stroke(turned, tip, 4)
    rest = cut(p, 1 - m)
    ch = cut(p, poly_mask(p.shape, chain, .6))
    ch = moved(ch, [[1, 0, WHIP_CHAIN[0]], [0, 1, WHIP_CHAIN[1]]])
    rest = cut(rest, 1 - poly_mask(p.shape, chain, .6))
    # the band lies over the wrist: what of it the fist covers comes back on top
    band = cut(p, poly_mask(p.shape, [(838, 196), (858, 190), (866, 214), (884, 234), (908, 248), (936, 256), (932, 300), (870, 300), (836, 240)], .7) * (1 - m))
    return over(over(over(rest, ch), turned), band)[PAD:-PAD, PAD:-PAD]


# ------------------------------------------------------------------ the coin hands: hold, flick, many
# The master's own raised forearm (big lobes of muscle that read as a second row of fingers) and the old snap's sixth finger are gone:
# the fists are kept from the wrist up and stand on the lighter hand's watch, forearm and sleeve, so they are one arm with the rest.
# Nothing inside them bends: the thumb goes from tucked to up by a change of drawing (owner: "his fingers get messed up a lot and twist")
FIST_AT, FIST_TO, FIST_TURN = (856.0, 446.0), (716.0, 277.0), -3.0     # the wrist of the old fist (art px) -> of the lighter's arm (its sheet's px); deg clockwise
WRIST_IN = (388.0, 448.0, .86)                                           # the old wrist is thicker than that watch: drawn in from here to here, to this
FIST = [(700, 150), (1060, 150), (1060, 404), (921, 409), (918, 420), (912, 434), (897, 443), (880, 446), (868, 456), (861, 477), (845, 479), (820, 470), (800, 455), (792, 446), (740, 446), (700, 420)]
MANY = ([(1010, 400), (1010, 440), (940, 440), (921, 405)], [(740, 400), (795, 410), (793, 446), (789, 456), (782, 470), (740, 470)])      # (two coins falling past the watch)
WATCH_UP = [(480, 274), (654, 274), (664, 278), (680, 283), (686, 279), (692, 271), (702, 265), (720, 262), (734, 265), (746, 259), (755, 250), (759, 241), (764, 236), (920, 236), (920, 680), (480, 680)]
SIXTH = [(740, 240), (862, 240), (858, 298), (838, 308), (827, 315), (824, 321), (818, 325), (807, 327), (800, 331), (796, 338), (793, 343), (786, 342), (778, 346), (740, 350)]


def fist_k():
    return row("a_light") / ((row("a_hold") + row("a_flick") + row("a_many")) / 3)


def fist_to(x, y):
    """A point of the old fists (art px) -> where it is on the new drawings (sheet px)."""
    y0, y1, s = WRIST_IN
    x = FIST_AT[0] + (np.asarray(x, float) - FIST_AT[0]) * (1 - (1 - s) * smooth((np.asarray(y, float) - y0) / (y1 - y0)))
    c, n = math.cos(math.radians(FIST_TURN)) * fist_k(), math.sin(math.radians(FIST_TURN)) * fist_k()
    dx, dy = x - FIST_AT[0], np.asarray(y, float) - FIST_AT[1]
    return FIST_TO[0] + c * dx - n * dy, FIST_TO[1] + n * dx + c * dy


def fist_lay(a, shape):
    """The old art canvas carried onto the new sheet by fist_to()."""
    k = fist_k(); c, n = math.cos(math.radians(FIST_TURN)) / k, math.sin(math.radians(FIST_TURN)) / k
    Y, X = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float64); dx, dy = X - PAD - FIST_TO[0], Y - PAD - FIST_TO[1]
    x, y = FIST_AT[0] + c * dx + n * dy, FIST_AT[1] - n * dx + c * dy
    y0, y1, s = WRIST_IN
    x = FIST_AT[0] + (x - FIST_AT[0]) / (1 - (1 - s) * smooth((y - y0) / (y1 - y0)))
    p = a.astype(np.float32).copy(); p[..., :3] *= p[..., 3:] / 255
    o = np.clip(cv2.remap(p, (x + PAD).astype(np.float32), (y + PAD).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT), 0, 255)
    o[..., :3] = np.where(o[..., 3:] > .5, np.minimum(255, o[..., :3] * 255 / np.maximum(o[..., 3:], .5)), 0)
    return o.astype(np.uint8)


def five(a):
    """The snapped hand without the sixth finger that stood behind it; the two tips it came out from behind get their outline back."""
    a = cut(a, 1 - poly_mask(a.shape, SIXTH, .5))
    a = stroke(a, curve([(778, 357), (783, 352), (790, 349), (797, 352), (801, 357)]), 4)
    return stroke(a, curve([(800, 353), (802, 343), (808, 336), (816, 333), (824, 336), (828, 342)]), 4)


def coin_hand(name, a, light):
    """name: a_hold / a_flick / a_many; a: the old forearm on the art canvas; light: the lighter hand's drawing, padded."""
    a = pad(a)
    m = poly_mask(a.shape, FIST, .6)
    if name == "a_many":
        m = np.maximum(m, np.maximum(poly_mask(a.shape, MANY[0], .6), poly_mask(a.shape, MANY[1], .6)))
    a = cut(five(a) if name == "a_flick" else a, m)
    a = ink_edge(a, poly_mask(a.shape, [(700, 418), (1000, 396), (1000, 500), (700, 500)], 3), 3.5)       # (its sides at the wrist were the old watch's)
    hand = fist_lay(a, light.shape)
    return over(hand, cut(light, poly_mask(light.shape, WATCH_UP, .6)))
