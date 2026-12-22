"""The bonus button (owner, 2026-12-22: "change the bonus button up ... more aesthetic and matching the other quality it doesnt need to
say bonus"): a snowed wooden plaque, cut round from the sign the logo hangs on, and Santa's sack bursting out of it. Two pictures, so the
sack can move on its plaque (hud.css, hud.js). Built from drawings the game already has; nothing is generated here.
  <python> tools/slayride/bonus_btn.py [--raw DIR]     -> frontend/assets/bonus_plaque.webp, bonus_sack.webp (400 px)
Raw sheets (git-ignored): frame_wood_sq_4k.png (the sign), bonus_btn.png (presents, fur, chain), sack_looks_max.png (the sack's body)"""
import os, sys

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
RAW = sys.argv[sys.argv.index("--raw") + 1] if "--raw" in sys.argv else os.path.join(ROOT, "art", "slayride", "raw")
OUT = os.path.join(ROOT, "frontend", "assets")
N, SHIP = 560, 400                  # drawn at 126 px at most, twice that on a sharp screen
load = lambda n: Image.open(os.path.join(RAW, n + ".png")).convert("RGBA")
ell = lambda d: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d))


def unmagenta(im):
    a = np.asarray(im).astype(np.float32); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    k = np.clip((np.minimum(r, b) - g - 40) / 120, 0, 1) * (np.abs(r - b) < 90); al = 1 - k                     # pure magenta -> clear, its fringe thinned
    a[..., 0] = np.where(k > 0, np.minimum(r, g + 40), r); a[..., 2] = np.where(k > 0, np.minimum(b, g + 40), b); a[..., 3] = al * 255
    return Image.fromarray(a.astype(np.uint8))


def biggest(m):
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8)); return lab == 1 + int(np.argmax(st[1:, 4]))


def plaque():
    """The logo's sign with its middle taken out: its two ends meet in a round, inked again along its new edge"""
    a = np.asarray(unmagenta(load("frame_wood_sq_4k").crop(SIGN))).astype(np.float32); H, W = a.shape[:2]
    L, R, f = CUT_L, CUT_R, 12; w = L + W - R; out = np.zeros((H, w, 4), np.float32)
    t = np.linspace(0, 1, 2 * f)[None, :, None]; out[:, :L - f] = a[:, :L - f]; out[:, L + f:] = a[:, R + f:]
    out[:, L - f:L + f] = a[:, L - f:L + f] * (1 - t) + a[:, R - f:R + f] * t
    P = np.array(EDGE, np.float64); n = len(P); u = np.linspace(0, n, 2400, endpoint=False); i = u.astype(int); v = (u - i)[:, None]
    q = [P[(i + k) % n] for k in (-1, 0, 1, 2)]                                                                   # (Catmull-Rom through the points)
    c = .5 * (2 * q[1] + (q[2] - q[0]) * v + (2 * q[0] - 5 * q[1] + 4 * q[2] - q[3]) * v ** 2 + (3 * q[1] - q[0] - 3 * q[2] + q[3]) * v ** 3)
    pts = [(c * 16).round().astype(np.int32)]; m = np.zeros((H, w), np.uint8); line = np.zeros((H, w), np.uint8)
    cv2.fillPoly(m, pts, 255, cv2.LINE_AA, 4); cv2.polylines(line, pts, True, 255, 20, cv2.LINE_AA, 4)
    k = (line / 255.)[..., None]; out[..., :3] = out[..., :3] * (1 - k) + np.array(INK) * k; out[..., 3] = m
    im = Image.fromarray(out.astype(np.uint8)); return im.crop(im.getbbox())


def sack():
    body = load("sack_looks_max").crop((500, 512, 1010, 1024)); b = np.asarray(body).copy(); yy, xx = np.mgrid[0:512, 0:510]
    c = b[..., :3].astype(np.int32); mx, mn = c.max(-1), c.min(-1); own = ((mx > 110) & (mx - mn < 95) | (c[..., 1] > 95)) & (yy < 188)   # its own fur, coins and rope go,
    own = cv2.dilate(cv2.morphologyEx(own.astype(np.uint8), cv2.MORPH_OPEN, ell(3)), ell(5)) > 0                                       # the ink under them stays: the shoulders' line
    keep = biggest((b[..., 3] > 60) & ~(own & (np.abs(xx - 262) > 60) | (yy < 134 + .0017 * (xx - 262) ** 2)))
    n, lab, st, _ = cv2.connectedComponentsWithStats((~keep).astype(np.uint8)); keep |= (lab > 0) & (st[lab, 4] < 900)                 # (its stitches are as pale as the fur)
    keep = cv2.GaussianBlur(keep.astype(np.uint8) * 255, (0, 0), .9)
    b[..., 3] = np.minimum(b[..., 3], keep)
    top = load("bonus_btn").crop((90, 40, 934, 640)); t = np.asarray(top).copy(); h, w = t.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]
    ring = np.hypot(xx - (512 - 90), yy - (512 - 40)) < RING                                                      # inside the old button's gold ring
    poly = np.zeros((h, w), np.uint8); cv2.fillPoly(poly, [np.array(TOP_EDGE, np.int32)], 1)
    lit = (t[..., :3].max(-1) > 112) & ring & (poly > 0); lit = cv2.morphologyEx(lit.astype(np.uint8), cv2.MORPH_OPEN, ell(3))
    m = cv2.morphologyEx(cv2.dilate(lit, ell(11)), cv2.MORPH_CLOSE, ell(15)) * (poly & ring.astype(np.uint8)); m = biggest(m); hole = (~m).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(hole); m |= (lab > 0) & (lab != lab[0, 0]) & (st[lab, 4] < 9000)
    t[..., 3] = cv2.GaussianBlur((m * 255).astype(np.uint8), (0, 0), 1.1)
    edge = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_GRADIENT, ell(9)); edge = cv2.GaussianBlur((edge * 255).astype(np.uint8), (0, 0), 1.2)[..., None] / 255.      # inked again where the old ring cut the presents
    t[..., :3] = (t[..., :3] * (1 - edge) + np.array(INK) * edge).astype(np.uint8); t[..., 3] = np.maximum(t[..., 3], (edge[..., 0] * 255).astype(np.uint8))
    k = .55; top = Image.fromarray(t).resize((round(w * k), round(h * k)), Image.LANCZOS)
    S = Image.new("RGBA", (560, 700)); S.alpha_composite(Image.fromarray(b), (25, 188)); S.alpha_composite(top, (25 + 262 - round(415 * k), TOP_Y))
    return S.crop(S.getbbox())


SIGN = (930, 190, 2730, 1190); CUT_L, CUT_R = 505, 1365; INK = (30, 15, 18)
EDGE = ([(505, 84), (540, 88), (572, 108), (600, 146), (630, 151), (680, 152), (730, 162), (766, 190), (783, 236), (812, 272), (850, 298), (888, 324), (901, 360), (902, 420), (896, 470), (882, 530), (875, 570), (874, 640), (868, 690), (846, 738),
         (830, 790), (806, 846), (780, 882), (740, 908), (690, 936), (630, 947), (560, 953)]
        + [(470, 954), (414, 951), (350, 946), (260, 938), (190, 913), (148, 880), (118, 840), (94, 780), (70, 720), (60, 680), (60, 630), (48, 570), (38, 500), (34, 450), (50, 408), (86, 362), (92, 318),
           (106, 288), (150, 236), (190, 200), (240, 160), (290, 134), (340, 125), (400, 124), (440, 114), (474, 94)])
RING, TOP_Y = 430, 104
TOP_EDGE = [(0, 0), (844, 0), (844, 150), (800, 200), (806, 262), (800, 345), (762, 352), (716, 402), (640, 434), (548, 452), (520, 512), (460, 512), (440, 486), (300, 486), (196, 448), (124, 420), (96, 372), (20, 350), (0, 240)]


def main():
    p, s = plaque(), sack(); print("plaque", p.size, "sack", s.size)
    P = Image.new("RGBA", (N, N)); q = p.resize((round(p.width * PK), round(p.height * PK)), Image.LANCZOS); P.alpha_composite(q, ((N - q.width) // 2, PY))
    K = Image.new("RGBA", (N, N)); q = s.resize((round(s.width * SK), round(s.height * SK)), Image.LANCZOS); K.alpha_composite(q, ((N - q.width) // 2, N - q.height - SB))
    a = np.asarray(P).astype(np.float32); sh = cv2.GaussianBlur(np.roll(a[..., 3], (16, 5), (0, 1)), (0, 0), 1) * .36; al = a[..., 3:] / 255        # its hard shadow under it
    a[..., :3] = a[..., :3] * al + np.array((16, 14, 40)) * (1 - al); a[..., 3] = np.maximum(a[..., 3], sh); P = Image.fromarray(a.astype(np.uint8))
    P, K = (i.resize((SHIP, SHIP), Image.LANCZOS) for i in (P, K))
    P.save(os.path.join(OUT, "bonus_plaque.webp"), quality=90, method=6); K.save(os.path.join(OUT, "bonus_sack.webp"), quality=90, method=6)
    if "--look" in sys.argv:
        P, K = (i.resize((N, N)) for i in (P, K)); S = Image.new("RGBA", (N * 3, N), (150, 150, 190, 255)); S.alpha_composite(P, (0, 0)); S.alpha_composite(K, (N, 0)); S.alpha_composite(P, (2 * N, 0)); S.alpha_composite(K, (2 * N, 0)); S.convert("RGB").save(sys.argv[sys.argv.index("--look") + 1])


PK, PY, SK, SB = .635, 0, .86, 2
if __name__ == "__main__":
    main()
