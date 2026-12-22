"""The secondary screens' art: Santa's ledger, the bonus stall, the tags (rework, 2026-12-22).

Everything is cut from pictures that were already paid for - the two concept masters (art/slayride/raw/c_book.png and
c_menu.png, 2720 x 1530) - plus six small generations (art/slayride/jobs/p1_*.json, gpt-image-2.6, $0.33 in all): the empty
stall upright and wide, the shut cover, the big tag, the tab icons and the lettering sheet (ink_font.py).

  book    the left half of c_book with its drawings wiped off the paper; the right half is that half mirrored (the
          master's right edge is under tabs), with the right page's own paper laid into it. Then made in the shapes it is
          shown at by taking out or repeating rows and columns of its own middle - never pulled:
          book_wide (two pages), book_low (two pages, a phone on its side), book_page_l / book_page_p (one page: the
          smallest pop-out, an upright phone)
  leaf    the top sheet of paper by itself, for the page turn
  cover   the shut book, widened / lengthened the same way
  tab     a leather page tab (two cuts), blank, and the same one lit for the page you are on
  ring    the iron ring with the cross: close
  stall   stall_wide / stall_low / stall_tall: the empty stall with a string of bulbs, its middle lengthened
  sign    the hanging BONUS sign, on its chains
  frames  five painted poster frames as nine-slice pictures (corners whole, a run of each rail repeated)
  hook, arrow, tag, icons

  .venv/Scripts/python.exe tools/slayride/install_panels.py [--only book,stall,...]
"""
import os, sys
import numpy as np
import cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
OUT = os.path.join(ROOT, "frontend", "assets", "panels")
os.makedirs(OUT, exist_ok=True)
ONLY = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
want = lambda n: ONLY is None or n in ONLY


def load(name, mode="RGB"):
    return np.asarray(Image.open(os.path.join(RAW, name + ".png")).convert(mode)).astype(np.float32)


def save(a, name, w=None, q=84):
    """scale evenly (premultiplied, so no dark or light fringe) and write"""
    im = np.clip(a, 0, 255).astype(np.float32)
    if im.shape[2] == 4 and w and w < im.shape[1]:
        k = w / im.shape[1]; al = im[..., 3:] / 255
        pm = np.dstack([im[..., :3] * al, im[..., 3:]])
        pm = cv2.resize(pm, (w, round(im.shape[0] * k)), interpolation=cv2.INTER_AREA)
        im = np.dstack([pm[..., :3] / np.maximum(pm[..., 3:] / 255, 1e-3), pm[..., 3:]])
    elif w and w < im.shape[1]:
        im = cv2.resize(im, (w, round(im.shape[0] * w / im.shape[1])), interpolation=cv2.INTER_AREA)
    im = Image.fromarray(np.clip(im + .5, 0, 255).astype(np.uint8), "RGBA" if im.shape[2] == 4 else "RGB")
    p = os.path.join(OUT, name + ".webp")
    im.save(p + ".tmp", "WEBP", quality=q, method=6, alpha_quality=90); os.replace(p + ".tmp", p)
    print(f"{name:14s} {im.width}x{im.height}  {os.path.getsize(p) // 1024} KB")


def poly(shape, pts, smooth=.7):
    """an antialiased mask (0..1) of a polygon, drawn at 4x"""
    H, W = shape; m = np.zeros((H * 4, W * 4), np.uint8)
    cv2.fillPoly(m, [np.round((np.array(pts, float) + .5) * 4).astype(np.int32)], 255)
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    return cv2.GaussianBlur(m, (0, 0), smooth) if smooth else m


def cut(img, box, pts, smooth=.7):
    """the box of img, clipped to a polygon given in img's own coordinates"""
    x0, y0, x1, y1 = box
    m = poly((y1 - y0, x1 - x0), [(x - x0, y - y0) for x, y in pts], smooth)
    return np.dstack([img[y0:y1, x0:x1, :3], m * 255])


def trim(a, pad=2):
    ys, xs = np.where(a[..., 3] > 6)
    return a[max(0, ys.min() - pad):ys.max() + pad + 1, max(0, xs.min() - pad):xs.max() + pad + 1]


def over(bg, fg, x, y):
    """fg (RGBA) laid on bg (RGBA) at x, y"""
    x, y = int(round(x)), int(round(y)); h, w = fg.shape[:2]; H, W = bg.shape[:2]
    X0, Y0, X1, Y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if X1 <= X0 or Y1 <= Y0: return bg
    f = fg[Y0 - y:Y1 - y, X0 - x:X1 - x]; b = bg[Y0:Y1, X0:X1]
    fa, ba = f[..., 3:] / 255, b[..., 3:] / 255
    oa = fa + ba * (1 - fa)
    b[..., :3] = (f[..., :3] * fa + b[..., :3] * ba * (1 - fa)) / np.maximum(oa, 1e-4); b[..., 3:] = oa * 255
    return bg


# ---------- making a picture longer or shorter by its own middle ----------
def join(a, b, f):
    """a then b along axis 1, the last f columns of a cross-faded into the first f of b"""
    t = np.linspace(0, 1, f + 2)[1:-1][None, :, None]; t = t * t * (3 - 2 * t)
    return np.concatenate([a[:, :-f], a[:, -f:] * (1 - t) + b[:, :f] * t, b[:, f:]], 1)


def relength(img, target, lo, hi, f=24, axis=1, runs=(120, 700), step=4, rows=None):
    """img made `target` long on `axis`, by dropping one run of its middle (between lo and hi) or repeating one, at the
    place where the two sides of the join look most alike"""
    a = img if axis == 1 else np.swapaxes(img, 0, 1)
    if rows is not None: view = a[rows[0]:rows[1]]
    else: view = a
    pm = cv2.GaussianBlur((view[..., :3] * (view[..., 3:] / 255) if view.shape[2] == 4 else view).astype(np.float32), (0, 0), 1.2)
    pm = pm[::3]
    W = a.shape[1]; d = target - W
    def cost(i, j):   # columns i.. against columns j..
        return float(np.abs(pm[:, i:i + f] - pm[:, j:j + f]).mean())
    if d < 0:   # drop [i, i - d)
        L = -d; best = min((cost(i, i + L), i) for i in range(lo, hi - L - f, step))
        i = best[1]; out = join(a[:, :i + f], a[:, i + L:], f)
        note = f"dropped {L} at {i}, join {best[0]:.1f}"
    elif d == 0: return img
    else:       # repeat a run of length L m times, so that m * L = d
        best = None
        for m in range(1, 12):
            if d % m: L = -(-d // m)
            else: L = d // m
            if not runs[0] <= L <= runs[1]: continue
            for i in range(lo, hi - L - f, step):
                c = cost(i, i + L) + .15 * m
                if best is None or c < best[0]: best = (c, i, L, m)
        c, i, L, m = best
        out = a[:, :i + L + f]
        for _ in range(m): out = join(out, a[:, i:i + L + f], f)
        out = join(out, a[:, i + L:], f)
        out = out if out.shape[1] == target else relen_trim(out, target, i + L // 2)
        note = f"run {L} x{m} at {i}, join {c:.1f}"
    print("   ", "columns" if axis == 1 else "rows", f"{W} -> {out.shape[1]}: {note}")
    return out if axis == 1 else np.swapaxes(out, 0, 1)


def relen_trim(a, target, at):
    k = a.shape[1] - target
    return join(a[:, :at + 12], a[:, at + k:], 12) if k > 0 else a


# ---------- the ledger ----------
AX = 1360   # the spine
LEFT = [(1360, 209), (1320, 206), (1300, 203), (1290, 197), (1280, 193), (1265, 190.5), (1240, 192), (1180, 192), (1120, 192), (1080, 191.5), (1060, 193),
        (1000, 192.5), (920, 195.5), (870, 196), (800, 192.5), (745, 191.7), (733, 197), (720, 201), (706, 198), (690, 193), (640, 192), (592, 191.5), (586, 185),
        (560, 184), (500, 184.5), (450, 186), (432, 188), (420, 195), (414, 208), (412.5, 225), (412, 300), (411.5, 345), (413, 358), (417, 365), (421.5, 368),
        (421.5, 400), (421, 455), (425, 468), (431, 480), (431, 489), (423, 499), (422.5, 540), (423, 600), (422.5, 660), (421.5, 700), (422.5, 760), (423, 800),
        (424.5, 890), (422, 940), (421, 965), (421, 1060), (423, 1100), (420.5, 1150), (420, 1190), (416, 1194), (411, 1200), (410.5, 1250), (410.5, 1335),
        (413, 1352), (420, 1362), (435, 1368), (460, 1369), (580, 1369), (594, 1366.5), (660, 1365), (760, 1365), (850, 1364.5), (950, 1367), (1040, 1362.5),
        (1080, 1363.5), (1150, 1363), (1250, 1361), (1262, 1361), (1272, 1364), (1285, 1371), (1300, 1376), (1320, 1379), (1360, 1380.5)]
# what is drawn on the page, to be wiped off (offsets 400, 180), with the round stains that would sit under the words
WIPE_L = [(828, 240, 890, 302), (262, 170, 318, 228), (298, 95, 345, 150), (205, 755, 245, 800), (410, 130, 650, 245), (170, 290, 355, 500), (365, 345, 510, 480), (540, 290, 740, 500), (740, 345, 890, 480), (155, 550, 370, 745), (365, 595, 510, 730),
          (545, 540, 735, 750), (740, 595, 890, 730), (160, 785, 370, 1005), (365, 845, 510, 980), (540, 795, 740, 1005), (740, 845, 890, 980)]
# the right page is the left one mirrored: another spot goes there, so the two pages are not twins
WIPE_R = [(345, 1000, 425, 1058)]


def wipe(img, rects, off):
    """the paper under the drawings: its slow colour carried in from round them, its own grain put back on top"""
    H, W = img.shape[:2]; m = np.zeros((H, W), np.uint8)
    for x0, y0, x1, y1 in rects:
        m[off[1] + y0:off[1] + y1, off[0] + x0:off[0] + x1] = 255
    ys, xs = np.where(m); y0, y1, x0, x1 = ys.min() - 90, ys.max() + 90, xs.min() - 60, xs.max() + 60
    y0, x0 = max(0, y0), max(0, x0)
    a, mm = img[y0:y1, x0:x1], m[y0:y1, x0:x1]
    k = 8; h, w = a.shape[0] // k, a.shape[1] // k
    # ink lines near the drawings would streak: they are masked too
    lum = a.mean(2); ink = (cv2.GaussianBlur(lum, (0, 0), 1) < cv2.GaussianBlur(lum, (0, 0), 24) - 26).astype(np.uint8) * 255
    bad = cv2.dilate(cv2.max(mm, ink), np.ones((9, 9), np.uint8))
    sm = cv2.resize(cv2.GaussianBlur(a, (0, 0), 3), (w, h), interpolation=cv2.INTER_AREA)
    bm = (cv2.resize(bad, (w, h), interpolation=cv2.INTER_AREA) > 0).astype(np.uint8) * 255
    fill = cv2.inpaint(np.clip(sm, 0, 255).astype(np.uint8), bm, 14, cv2.INPAINT_TELEA).astype(np.float32)
    fill = np.where(bm[..., None] > 0, cv2.GaussianBlur(fill, (0, 0), 5), fill)
    fill = cv2.resize(cv2.GaussianBlur(fill, (0, 0), 2), (a.shape[1], a.shape[0]), interpolation=cv2.INTER_CUBIC)
    rng = np.random.default_rng(7)
    g = rng.normal(0, 1, a.shape[:2]).astype(np.float32); g = cv2.GaussianBlur(g, (0, 0), .9); g *= 1.9 / g.std()
    slow = cv2.resize(rng.normal(0, 1, (a.shape[0] // 40, a.shape[1] // 40)).astype(np.float32), (a.shape[1], a.shape[0]), interpolation=cv2.INTER_CUBIC) * 1.6
    fill = fill + (g + slow)[..., None]
    t = cv2.GaussianBlur(cv2.dilate(mm, np.ones((5, 5), np.uint8)).astype(np.float32) / 255, (0, 0), 7)[..., None]
    out = img.copy(); out[y0:y1, x0:x1] = a * (1 - t) + fill * t
    return out


def book():
    b = load("c_book")
    # the holly's leaf reaches a few pixels over the spine: that bit of gutter comes from a little lower down
    b[478:640, 1346:1362] = b[640:802, 1346:1362]
    b = wipe(b, WIPE_L, (400, 180))
    x0, y0, y1 = 404, 178, 1388
    m = poly((y1 - y0, AX - x0), [(x - x0, y - y0) for x, y in LEFT] + [(AX - x0 + 6, 1380 - y0), (AX - x0 + 6, 209 - y0)])
    m[:, -3:] = m[:, -4:-3]
    L = np.dstack([b[y0:y1, x0:AX], m * 255])
    b2 = wipe(b, WIPE_R, (400, 180))
    R = np.dstack([b2[y0:y1, x0:AX], m * 255])[:, ::-1].copy()
    # (the light comes from the upper left: the far cover edge a step darker)
    ramp = np.clip((np.arange(R.shape[1]) - (R.shape[1] - 110)) / 60, 0, 1)[None, :, None]
    R[..., :3] *= 1 - .1 * ramp
    full = np.concatenate([L, R], 1)
    return full


def leaf(full):
    """the top sheet of the right page alone, from the spine to its torn edge: the bright paper the ink outline closes in"""
    H, W = full.shape[:2]; half = full[:, W // 2:]; n = half.shape[1]
    g = cv2.GaussianBlur(half[..., :3].mean(2), (0, 0), 1.1)
    ok = (g > 128).astype(np.uint8); ok[:, :60] = 0
    ok[:46] = 0
    ok = cv2.erode(ok, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    num, lab = cv2.connectedComponents(ok); c = (lab == lab[600, 420]).astype(np.uint8)
    c = cv2.dilate(c, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
    c = cv2.morphologyEx(c, cv2.MORPH_CLOSE, np.ones((41, 41), np.uint8))
    cs, _ = cv2.findContours(c, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); m = np.zeros_like(c); cv2.drawContours(m, [max(cs, key=cv2.contourArea)], -1, 1, -1)
    # the strip by the spine is in shade: the page's top edge as drawn, its foot carried to the fold
    foot = np.where(m[:, 170])[0].max(); m[:, :170] = 0
    cv2.fillPoly(m, [np.int32([(0, 88), (20, 77), (80, 62), (125, 55), (170, 49), (170, foot), (0, foot + 16)])], 1)
    m = cv2.GaussianBlur((m * 255).astype(np.float32), (0, 0), .9)
    return np.dstack([half[..., :3], m])


def do_book():
    full = book(); H, W = full.shape[:2]
    save(full, "book_wide", 1700, 82)
    lf = leaf(full); save(lf, "leaf", 760, 80)
    dbg = {"W": W, "H": H}
    # two pages, low: a phone on its side
    low = relength(full, 900, 300, 1010, 40, axis=0)
    save(low, "book_low", 1500, 80); save(relength(lf, 900, 300, 1010, 40, axis=0), "leaf_low", 680, 78)
    # one page: the right half, its spine at the left. Upright: columns out, rows in; low: columns in, rows out
    half = full[:, W // 2 - 26:].copy()
    p = relength(half, 760, 150, 760, 40, axis=1)
    p = relength(p, 1560, 260, 1040, 40, axis=0, runs=(160, 700))
    save(p, "book_page_p", 780, 80)
    l = relength(half, 1330, 150, 800, 40, axis=1, runs=(300, 640))
    l = relength(l, 790, 230, 1060, 40, axis=0)
    save(l, "book_page_l", 1100, 80)
    # the sheet for those two
    lp = relength(relength(lf, 734, 124, 734, 40, axis=1), 1560, 260, 1040, 40, axis=0, runs=(160, 700)); save(lp, "leaf_p", 600, 78)
    ll = relength(relength(lf, 1304, 124, 774, 40, axis=1, runs=(300, 640)), 790, 230, 1060, 40, axis=0); save(ll, "leaf_l", 800, 78)
    print("   ", dbg)


# ---------- the shut book ----------
def do_cover():
    c = load("p_cover", "RGBA"); c = trim(c, 0); H, W = c.shape[:2]
    # the emblem by itself, and plain leather under it
    g = c[..., 0] - c[..., 2]; sat = (c[..., 1] > 110) & (g > 60)
    box = (int(W * .15), int(H * .30), int(W * .9), int(H * .64)); bx0, by0, bx1, by1 = box
    em = np.zeros((H, W), np.uint8); em[by0:by1, bx0:bx1] = (sat[by0:by1, bx0:bx1] * 255).astype(np.uint8)
    em = cv2.morphologyEx(em, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); em = cv2.dilate(em, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(em); keep = np.zeros_like(em)
    for i in range(1, n):
        if st[i, 4] > 2500: keep[lab == i] = 255
    # (stitches at the sides are small; the emblem's three pieces are not)
    soft = cv2.GaussianBlur(keep.astype(np.float32) / 255, (0, 0), 1.2)
    emblem = np.dstack([c[..., :3], np.clip((soft - .3) / .4, 0, 1) * 255])[by0:by1, bx0:bx1]
    emblem = trim(emblem); save(emblem, "emblem", 420, 84)
    wide = cv2.dilate(keep, np.ones((25, 25), np.uint8))
    rgb = np.clip(c[..., :3], 0, 255).astype(np.uint8)
    base = cv2.resize(cv2.inpaint(cv2.resize(rgb, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (cv2.resize(wide, (W // 4, H // 4)) > 0).astype(np.uint8), 9, cv2.INPAINT_TELEA), (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    base = cv2.GaussianBlur(base, (0, 0), 5) + cv2.GaussianBlur(np.random.default_rng(3).normal(0, 6, (H, W)).astype(np.float32), (0, 0), .9)[..., None]
    t = cv2.GaussianBlur((wide > 0).astype(np.float32), (0, 0), 6)[..., None]
    plain = c.copy(); plain[..., :3] = c[..., :3] * (1 - t) + base * t
    # book_wide's half is 956 x 1210: this at the same height
    a = relength(plain, round(H * 956 / 1210), 240, W - 260, 24, axis=1, runs=(60, 500)); save(a, "cover", 760, 80)
    k = a.shape[1] / 956; save(relength(a, round(900 * k), 330, H - 380, 24, axis=0), "cover_low", 680, 78)
    p = relength(plain, round(W * 1560 / 760), 330, H - 380, 24, axis=0, runs=(60, 700)); save(p, "cover_p", 640, 78)
    l = relength(plain, 1700, 240, W - 260, 24, axis=1, runs=(60, 500)); l = relength(l, 1010, 230, H - 260, 24, axis=0); save(l, "cover_l", 800, 78)


# ---------- the small cuts ----------
def do_bits():
    b, m = load("c_book"), load("c_menu")
    z = lambda pts, k, x0, y0: [(x0 + x / k, y0 + y / k) for x, y in pts]
    # the ring: outside its ink, the paper disc and the cross with it
    e = [(2148.5 + 60.6 * np.cos(t), 275 + 60.8 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 90)]
    ring = cut(b, (2070, 180, 2230, 350), e)
    hang = cut(b, (2070, 180, 2230, 350), z([(398, 372), (384, 330), (386, 250), (376, 195), (392, 148), (432, 116), (480, 112), (522, 140), (545, 200), (542, 330), (525, 372), (470, 380)], 6, 2070, 180))
    ring[..., 3] = np.maximum(ring[..., 3], hang[..., 3]); save(trim(ring), "ring", None, 88)
    # tabs: outline, then plain leather where the picture was
    T1 = z([(107, 97), (250, 93), (400, 96), (480, 98), (540, 92), (600, 90), (680, 91), (732, 94), (739, 115), (737, 200), (738, 270), (724, 300), (706, 345), (722, 390), (742, 440), (741, 520), (742, 600), (745, 650), (732, 668), (600, 667), (400, 667), (200, 670), (108, 668), (107, 500), (110, 300)], 5, 2200, 360)
    T2 = z([(147, 812), (250, 806), (400, 801), (500, 808), (560, 801), (610, 793), (690, 794), (740, 797), (746, 830), (741, 960), (734, 1030), (716, 1058), (692, 1086), (712, 1112), (720, 1140), (742, 1165), (745, 1200), (739, 1290), (747, 1350), (733, 1367), (600, 1367), (560, 1368), (400, 1371), (250, 1376), (152, 1378), (143, 1300), (143, 1100), (144, 900)], 5, 2200, 360)
    for i, (P, ic) in enumerate(((T1, (2237, 389, 2332, 483)), (T2, (2236, 527, 2337, 624)))):
        im = b.copy(); x0, y0, x1, y1 = ic
        reg = im[y0:y1, x0:x1].copy(); mk = np.zeros(reg.shape[:2], np.uint8); mk[3:-3, 3:-3] = 255
        # plain leather: the slow colour of the ring round the picture
        w = 1 - cv2.GaussianBlur(mk.astype(np.float32) / 255, (0, 0), 3); yy, xx = np.mgrid[0:reg.shape[0], 0:reg.shape[1]]
        A = np.stack([np.ones(w.size), xx.ravel(), yy.ravel()], 1); sel = (w.ravel() > .5) & (reg.mean(2).ravel() > 84)
        co, *_ = np.linalg.lstsq(A[sel], reg.reshape(-1, 3)[sel], rcond=None)
        plane = (A @ co).reshape(reg.shape) + cv2.GaussianBlur(np.random.default_rng(i).normal(0, 9, reg.shape[:2]).astype(np.float32), (0, 0), 1.2)[..., None]
        tt = cv2.GaussianBlur(mk.astype(np.float32) / 255, (0, 0), 2)[..., None]
        im[y0:y1, x0:x1] = reg * (1 - tt) + plane * tt
        xs = [p[0] for p in P]; ys = [p[1] for p in P]
        t = trim(cut(im, (int(min(xs)) - 4, int(min(ys)) - 4, int(max(xs)) + 6, int(max(ys)) + 6), P))
        save(t, f"tab{i + 1}", None, 86)
        # the tab you are on: pale vellum (the same drawing, its leather lifted to the paper's colour, its ink kept)
        lum = t[..., :3].mean(2, keepdims=True); k = np.clip((lum - 38) / 62, 0, 1)
        on = t.copy(); on[..., :3] = t[..., :3] * (1 - k) + (np.array([238, 219, 178]) * (1 + (lum - 112) / 420)) * k
        save(on, f"tab{i + 1}_on", None, 86)
        up = lambda a: np.rot90(a, 1).copy()          # on an upright phone they stand along the top
        save(up(t), f"tab{i + 1}_up", None, 86); save(up(on), f"tab{i + 1}_up_on", None, 86)
    # the brass arrow (its light comes from above: the left one is this one turned over)
    ar = cut(m, (1755, 1390, 1905, 1520), z([(147, 310), (152, 295), (168, 286), (350, 293), (517, 293), (519, 160), (526, 138), (545, 131), (562, 136), (936, 442), (944, 458), (936, 472), (562, 763), (545, 771), (526, 765), (518, 748), (516, 606), (350, 614), (175, 630), (155, 624), (148, 610), (146, 450)], 6, 1740, 1380))
    save(trim(ar), "arrow", None, 88)
    # a poster's hook and rope
    hk = cut(m, (1025, 398, 1135, 457), z([(630, 188), (742, 88), (743, 45), (752, 28), (764, 6), (778, 3), (818, 4), (823, 20), (823, 82), (842, 92), (930, 188), (893, 188), (824, 122), (814, 143), (788, 152), (760, 146), (748, 128), (744, 120), (668, 188)], 3, 820, 400), .6)
    save(trim(hk), "hook", None, 88)
    # the sign and its chains (grey iron only: what shows through the links is let go)
    S = z([(70, 430), (84, 395), (118, 371), (170, 364), (235, 369), (262, 366), (305, 366), (340, 369), (400, 352), (435, 347), (480, 360), (530, 368), (590, 366), (632, 375), (700, 378), (780, 376), (832, 374), (850, 360), (890, 350), (950, 351), (1000, 337), (1050, 327), (1100, 326), (1150, 337), (1200, 347), (1240, 344), (1300, 345), (1350, 344), (1380, 339), (1430, 341), (1470, 332), (1505, 332), (1528, 348), (1537, 385), (1533, 430), (1534, 470), (1522, 503), (1508, 512), (1513, 545), (1522, 565), (1522, 610), (1524, 660), (1519, 690), (1526, 725), (1522, 765), (1524, 830), (1525, 880), (1508, 907), (1470, 916), (1420, 925), (1300, 934), (1150, 935), (1000, 945), (850, 946), (700, 940), (600, 948), (500, 946), (400, 955), (300, 960), (200, 965), (150, 966), (116, 936), (101, 900), (105, 850), (96, 820), (98, 780), (91, 740), (95, 690), (101, 665), (93, 640), (98, 600), (92, 583), (87, 560), (89, 520), (78, 480)], 3, 1090, 80)
    box = (1100, 84, 1612, 410); sg = cut(m, box, S)
    x0, y0 = box[0], box[1]
    reg = m[box[1]:box[3], box[0]:box[2]]; mx, mn = reg.max(2), reg.min(2)
    grey = ((mx - mn) < 26) | (mx < 46)
    hull = np.zeros(reg.shape[:2], np.uint8)
    for cx in (1184.7, 1531):
        cv2.fillPoly(hull, [np.int32([(cx - 17 - x0, 128 - y0 - 18), (cx - 7 - x0, 95 - y0), (cx + 7 - x0, 95 - y0), (cx + 17 - x0, 110 - y0), (cx + 17 - x0, 200 - y0), (cx + 9 - x0, 226 - y0), (cx - 9 - x0, 226 - y0), (cx - 17 - x0, 200 - y0)])], 1)
    ch = ((grey & (hull > 0)) * 255).astype(np.uint8)
    # (the beam's ink crosses behind the chain: a thin dark line is not iron)
    ch = cv2.morphologyEx(ch, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); ch = cv2.GaussianBlur(ch.astype(np.float32), (0, 0), .7)
    sg[..., 3] = np.maximum(sg[..., 3], ch); save(trim(sg), "sign", None, 88)
    do_icons()


def do_icons():
    """six ink drawings, each on its own square, black on nothing, in one row (a mask: the page colours it)"""
    a = load("p_icons", "RGBA"); H, W = a.shape[:2]
    al = a[..., 3] / 255 * (1 - a[..., :3].mean(2) / 255)
    S, cell = 160, []
    for r in range(2):
        for c in range(3):
            q = al[r * H // 2:(r + 1) * H // 2, c * W // 3:(c + 1) * W // 3]
            ys, xs = np.where(q > .3); q = q[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            q = np.clip(cv2.dilate(q, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))), 0, 1)   # read at 30 px: the line a touch heavier
            k = (S - 12) / max(q.shape); q = cv2.resize(q, (round(q.shape[1] * k), round(q.shape[0] * k)), interpolation=cv2.INTER_AREA)
            t = np.zeros((S, S), np.float32); y, x = (S - q.shape[0]) // 2, (S - q.shape[1]) // 2; t[y:y + q.shape[0], x:x + q.shape[1]] = q
            cell.append(t)
    row = np.concatenate(cell, 1); save(np.dstack([np.zeros((*row.shape, 3), np.float32), row * 255]), "icons", None, 90)


# ---------- the poster frames ----------
#        name     outer box                    opening (its inner ink)     corner  a bottom rail of its own (else the top one turned over)
FRAMES = {
    "red":    ((841, 459, 1319, 749), (874, 492, 1286, 718), 44, True),
    "copper": ((1400, 460, 1880, 749), (1434, 493, 1847, 717), 66, True),
    "green":  ((816, 832, 1124, 1227), (850, 866, 1091, 1193), 44, False),
    "ice":    ((1206, 832, 1513, 1227), (1239, 866, 1482, 1193), 44, False),
    "iron":   ((1595, 830, 1907, 1229), (1629, 866, 1873, 1193), 66, False),
}


def tile_run(strip, f):
    """a run that joins onto itself along axis 1"""
    P = strip.shape[1] - f; t = np.linspace(0, 1, f + 2)[1:-1][None, :, None]; o = strip[:, :P].copy()
    o[:, :f] = strip[:, P:P + f] * (1 - t) + strip[:, :f] * t; return o


def do_frames():
    """nine-slice pictures for border-image: each rail's tile starts where its corner ends and joins onto itself, and the
    corners' last few pixels are faded into it, so any length shows no seam"""
    m = load("c_menu"); P, f = 80, 14
    ease = lambda n: (lambda t: t * t * (3 - 2 * t))(np.linspace(0, 1, n + 2)[1:-1])[None, :, None]
    for name, (O, I, C, own) in FRAMES.items():
        x0, y0, x1, y1 = O; n = 2 * C + P; F = np.zeros((n, n, 3), np.float32); fb = 4 if C > 50 else 14
        turn = lambda a: np.swapaxes(a, 0, 1)
        q = m[y0:y1, x0:x1]; h, w = q.shape[:2]
        F[:C, :C], F[:C, -C:], F[-C:, :C], F[-C:, -C:] = q[:C, :C], q[:C, -C:], q[-C:, :C], q[-C:, -C:]
        def loop(s):   # s: P + f long; its end faded into what lies before its start is not known, so into its own start
            t = ease(f); o = s[:, :P].copy(); o[:, :f] = s[:, P:P + f] * (1 - t) + s[:, :f] * t; return o
        top = loop(q[:C, C:C + P + f]); rails = {
            "top": top, "bot": loop(q[-C:, C:C + P + f]) if own else top[::-1] * .9,
            "left": loop(turn(q[C:C + P + f, :C])), "right": loop(turn(q[C:C + P + f, -C:]))}
        F[:C, C:C + P], F[-C:, C:C + P], F[C:C + P, :C], F[C:C + P, -C:] = rails["top"], rails["bot"], turn(rails["left"]), turn(rails["right"])
        t = ease(fb)
        for view, r in ((F[:C], rails["top"]), (F[-C:], rails["bot"]), (turn(F[:, :C]), rails["left"]), (turn(F[:, -C:]), rails["right"])):
            view[:, C - fb:C] = view[:, C - fb:C] * (1 - t) + r[:, -fb:] * t
            view[:, C + P:C + P + fb] = r[:, :fb] * (1 - t) + view[:, C + P:C + P + fb] * t
        F = np.dstack([F, np.full((n, n), 255, np.float32)])
        d = (I[0] - x0, I[1] - y0, n - (x1 - I[2]), n - (y1 - I[3])); F[d[1]:d[3], d[0]:d[2], 3] = 0
        # one even ink line round the outside and the opening, so every cut edge is clean
        line = np.zeros((n * 4, n * 4), np.uint8)
        cv2.rectangle(line, (6, 6), (n * 4 - 7, n * 4 - 7), 255, 13); cv2.rectangle(line, (d[0] * 4, d[1] * 4), (d[2] * 4 - 1, d[3] * 4 - 1), 255, 11)
        l = cv2.resize(line, (n, n), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255
        F[..., :3] = F[..., :3] * (1 - l) + np.array([18, 11, 12]) * l; F[..., 3:] = np.maximum(F[..., 3:], l * 255)
        r = np.zeros((n * 4, n * 4), np.uint8); c = 14
        cv2.rectangle(r, (c, 0), (n * 4 - c, n * 4), 255, -1); cv2.rectangle(r, (0, c), (n * 4, n * 4 - c), 255, -1)
        for cx in (c, n * 4 - c - 1):
            for cy in (c, n * 4 - c - 1): cv2.circle(r, (cx, cy), c, 255, -1)
        F[..., 3] *= cv2.resize(r, (n, n), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        save(F, "frame_" + name, None, 88); print("    slice", C, "rail", I[0] - x0, I[1] - y0, "of", n)


# ---------- the stall ----------
BULBS = [   # colour, its box in c_menu, its outline (4x, from 560, 330)
    ("gold", [(190, 104), (222, 100), (250, 112), (252, 150), (246, 190), (256, 230), (252, 300), (215, 360), (150, 402), (125, 404), (95, 360), (76, 300), (86, 230), (130, 185), (160, 165), (165, 130)]),
    ("blue", [(545, 208), (580, 204), (612, 212), (616, 250), (622, 295), (640, 340), (642, 400), (610, 460), (560, 515), (532, 522), (505, 490), (470, 430), (465, 360), (490, 305), (520, 285), (522, 250)]),
    ("red", [(915, 248), (945, 238), (982, 246), (990, 280), (1003, 315), (1035, 370), (1042, 430), (1010, 505), (965, 566), (945, 566), (910, 510), (868, 430), (872, 365), (900, 318), (905, 285)]),
    ("green", [(1290, 195), (1325, 188), (1360, 198), (1372, 235), (1385, 265), (1425, 300), (1443, 370), (1430, 440), (1400, 490), (1372, 498), (1320, 465), (1275, 400), (1268, 330), (1282, 285), (1285, 240)]),
    ("white", [(1645, 90), (1678, 76), (1710, 84), (1725, 115), (1742, 150), (1785, 185), (1803, 250), (1795, 320), (1760, 378), (1742, 382), (1690, 350), (1645, 300), (1632, 240), (1640, 185), (1642, 130)]),
]


def bulbs():
    m = load("c_menu"); out = []
    for name, P in BULBS:
        pts = [(560 + x / 4, 330 + y / 4) for x, y in P]
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        out.append(trim(cut(m, (int(min(xs)) - 3, int(min(ys)) - 3, int(max(xs)) + 4, int(max(ys)) + 4), pts, .6), 1))
    return out


def string(st, x0, x1, y, sag, k, n, B, hooks=()):
    """a green wire in two or three swags across [x0, x1], n bulbs on it"""
    H, W = st.shape[:2]; swags = max(2, round((x1 - x0) / 620)); up = 3
    wire = np.zeros((H * up, W * up), np.uint8); hi = wire.copy()
    f = lambda x: y + sag * (1 - (2 * (((x - x0) / (x1 - x0) * swags) % 1) - 1) ** 2)
    P = np.array([(x * up, f(x) * up) for x in np.linspace(x0, x1 - .01, 400)], np.int32)
    cv2.polylines(wire, [P], False, 255, round(9 * k * up), cv2.LINE_AA); cv2.polylines(hi, [P], False, 255, round(4.2 * k * up), cv2.LINE_AA)
    for mk, col in ((wire, (16, 12, 14)), (hi, (62, 128, 74))):
        al = cv2.resize(mk, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)
        over(st, np.dstack([np.full((H, W, 3), col, np.float32), al]), 0, 0)
    for i in range(n):
        x = x0 + (x1 - x0) * (i + .5) / n
        for hk in hooks:   # never behind a poster's hook
            if abs(x / W - hk) < .031: x = (hk + (.031 if x / W >= hk else -.031)) * W
        b = B[i % len(B)]; h, w = b.shape[:2]
        pm = np.dstack([b[..., :3] * b[..., 3:] / 255, b[..., 3:]]); pm = cv2.resize(pm, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
        b2 = np.dstack([pm[..., :3] / np.maximum(pm[..., 3:] / 255, 1e-3), pm[..., 3:]])
        over(st, b2, x - b2.shape[1] / 2, f(x) - 8 * k)
    return st


def do_stall():
    B = bulbs()
    for name, src, target, w, k, n in (("stall_wide", "p_stall_wide", (2400, 1500), 1900, 1.12, 15), ("stall_low", "p_stall_wide", (2300, 1130), 1500, 1.12, 14), ("stall_tall", "p_stall_tall", (1024, 2000), 820, .74, 8)):
        a = trim(load(src, "RGBA"), 0); H, W = a.shape[:2]
        print("   ", src, W, H)
        if src == "p_stall_wide":
            for (kx0, ky0, kx1, ky1), dx in (((770, 380, 940, 432), -190), ((560, 690, 720, 736), 190)):   # knots inside the repeated run
                t = cv2.GaussianBlur(cv2.copyMakeBorder(np.ones((ky1 - ky0 - 12, kx1 - kx0 - 24), np.float32), 6, 6, 12, 12, cv2.BORDER_CONSTANT), (0, 0), 4)[..., None]
                a[ky0:ky1, kx0:kx1] = a[ky0:ky1, kx0:kx1] * (1 - t) + a[ky0:ky1, kx0 + dx:kx1 + dx] * t
            a = relength(a, target[0], 330, W - 330, 26, axis=1, runs=(180, 700))
            a = relength(a, target[1], 330, 850, 22, axis=0, runs=(100, 500))
            y = 238
        else:
            a = relength(a, target[1], 330, 1300, 22, axis=0, runs=(100, 700)); y = 246
        a = a.copy(); string(a, 70 if src == "p_stall_wide" else 62, a.shape[1] - (70 if src == "p_stall_wide" else 62), y, 26 * k, k, n, B, () if name == "stall_tall" else (.205, .478, .673, .868))
        save(a, name, w, 82)


def do_tag():
    t = trim(load("p_tag", "RGBA"), 0); H, W = t.shape[:2]
    save(t, "tag", 820, 82); save(np.rot90(t, 1).copy(), "tag_l", 1200, 82)   # and lying down, its eyelet at the left, for a low window
    # its loop of string by itself (the part above the card), for the price tags
    top = next(y for y in range(H) if (t[y, :, 3] > 128).sum() > W * .3)
    cx = [np.where(t[y, :, 3] > 128)[0] for y in range(10, top - 14)]; x0, x1 = min(c.min() for c in cx), max(c.max() for c in cx)
    save(trim(t[:top - 6, x0 - 4:x1 + 5].copy()), "loop", 74, 88)
    # the price tag, any length: a nine-slice picture in the big tag's own manner (ink, tan edge, thin inner line, cream)
    k = 4; w, h, L, R = 196, 108, 84, 40
    def pts(d):   # the card moved in by d
        c = 34 - d * .42
        return np.array([(d + c, d), (w - d, d), (w - d, h - d), (d + c, h - d), (d, h - d - (h - 2 * d) * .28), (d, d + (h - 2 * d) * .28)], float)
    def fill(poly_, r=0):
        m = np.zeros((h * k, w * k), np.uint8); q = np.round(poly_ * k).astype(np.int32); cv2.fillPoly(m, [q], 255)
        if r: m = (cv2.GaussianBlur(m, (0, 0), r * k * .5) > 127).astype(np.uint8) * 255
        return cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255
    ink, tan, cream = np.array([18, 11, 12.]), np.array([222, 188, 138.]), np.array([249, 234, 205.])
    a = np.zeros((h, w, 4), np.float32); outer = fill(pts(.5), 3); a[..., :3] = ink; a[..., 3:] = outer * 255
    for d, col, r in ((4.6, tan, 3), (11.2, ink, 2), (13.2, cream, 2)): m = fill(pts(d), r); a[..., :3] = a[..., :3] * (1 - m) + col * m
    a[..., :3] -= 9 * (fill(pts(13.2), 2) * np.clip((np.arange(h) - h * .62) / 6, 0, 1)[:, None, None])   # one flat step of shade along the foot
    def disc(cx, cy, r, col):
        m = np.zeros((h * k, w * k), np.uint8); cv2.circle(m, (round(cx * k), round(cy * k)), round(r * k), 255, -1, cv2.LINE_AA)
        m = cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255; a[..., :3] = a[..., :3] * (1 - m) + np.array(col, float) * m; return m
    disc(40, h / 2, 15, ink); disc(40, h / 2, 12.4, (201, 150, 48)); disc(38.8, h / 2 - 1.4, 9.4, (228, 184, 84)); disc(40, h / 2, 7.4, ink); hole = disc(40, h / 2, 5.4, (60, 40, 30))
    save(a, "price", None, 92); print("    price slices", L, R, "of", w, h)


def do_extras():
    # the poster paper's grain: a clean bit of the ledger's page, joined onto itself both ways
    c = np.asarray(Image.open(os.path.join(OUT, "book_wide.webp")).convert("RGB")).astype(np.float32)[330:330 + 280, 330:330 + 280]
    c = c - cv2.GaussianBlur(c, (0, 0), 22) + c.mean((0, 1))
    c = np.swapaxes(tile_run(np.swapaxes(tile_run(c, 24), 0, 1), 24), 0, 1); save(c, "paper", None, 80)
    # the stamp a confirmed poster gets: a ring and the cover's snowflake in red ink, worn as a stamp wears
    e = np.asarray(Image.open(os.path.join(OUT, "emblem.webp")).convert("RGBA")).astype(np.float32); gold = (e[..., 0] > 150) & (e[..., 3] > 128)
    n, lab, st, cen = cv2.connectedComponentsWithStats(gold.astype(np.uint8)); mid = min(range(1, n), key=lambda i: abs(cen[i][0] - e.shape[1] / 2) - st[i, 4] * .001)
    x, y, w, h = st[mid, :4]; fl = (lab[y:y + h, x:x + w] == mid).astype(np.float32); S = 360; kk = 210 / h
    fl = cv2.resize(fl, (round(w * kk), round(h * kk)), interpolation=cv2.INTER_AREA); m = np.zeros((S, S), np.float32); oy, ox = (S - fl.shape[0]) // 2, (S - fl.shape[1]) // 2; m[oy:oy + fl.shape[0], ox:ox + fl.shape[1]] = fl
    yy, xx = np.mgrid[0:S, 0:S]; r = np.hypot(xx - S / 2 + .5, yy - S / 2 + .5)
    band = lambda a, b: np.clip(r - a + .5, 0, 1) * np.clip(b - r + .5, 0, 1)
    m = np.maximum(m, np.maximum(band(150, 172), band(136, 142)))
    rng = np.random.default_rng(11); g = cv2.GaussianBlur(rng.normal(0, 1, (S, S)).astype(np.float32), (0, 0), 1.6); g /= g.std(); g2 = cv2.GaussianBlur(rng.normal(0, 1, (S, S)).astype(np.float32), (0, 0), 16); g2 /= g2.std()
    m = m * np.clip((g * .55 + g2 * .5 + 1.35) / .5, 0, 1)
    save(np.dstack([np.full((S, S, 3), (190, 26, 22), np.float32), m * 245]), "stamp", 300, 86)
    # lines of writing smeared sideways: what a page shows while it whips over
    rng = np.random.default_rng(5); T = np.zeros((560, 420), np.float32)
    for i, y in enumerate(range(26, 540, 21)):
        x = 20
        while x < 380:
            L = rng.integers(14, 60); T[y:y + 7, x:min(395, x + L)] = 1; x += L + rng.integers(7, 14)
    T = cv2.blur(T, (75, 3)); save(np.dstack([np.full((*T.shape, 3), (60, 36, 24), np.float32), T * 120]), "smear", 300, 70)


def do_rush():
    """the thrown book and the falling stall, smeared up and down as a camera would (laid over them while they are fast).
    The stall's is made from a picture of the stall with its posters on: qa/shots/panels/stall_full.png, a 1600 x 900 capture"""
    def smear(a, n, up):
        a = np.pad(a, ((up, up), (a.shape[1] // 50, a.shape[1] // 50), (0, 0))); al = a[..., 3:] / 255
        pm = np.dstack([a[..., :3] * al, a[..., 3:]])
        for _ in range(2): pm = cv2.blur(pm, (1, n))
        return np.dstack([pm[..., :3] / np.maximum(pm[..., 3:] / 255, 1e-3), pm[..., 3:]])
    rd = lambda n: np.asarray(Image.open(os.path.join(OUT, n + ".webp")).convert("RGBA")).astype(np.float32)
    c = rd("cover"); e = rd("emblem"); H, W = c.shape[:2]; k = W * .52 / e.shape[1]
    e = cv2.resize(e, (round(e.shape[1] * k), round(e.shape[0] * k)), interpolation=cv2.INTER_AREA); over(c, e, W * .52 - e.shape[1] / 2, H * .47 - e.shape[0] / 2)
    save(smear(c, 96, round(H * .09)), "cover_mb", 260, 62)
    p = os.path.join(ROOT, "qa", "shots", "panels", "stall_full.png")
    if os.path.exists(p):
        st = rd("stall_wide"); h = 900; w = round(900 * st.shape[1] / st.shape[0]); al = cv2.resize(st[..., 3], (w, h), interpolation=cv2.INTER_AREA)
        s = np.asarray(Image.open(p).convert("RGB")).astype(np.float32); x = (s.shape[1] - w) // 2
        save(smear(np.dstack([s[:, x:x + w], al]), 74, round(h * .07)), "stall_mb", 480, 58)


for n, fn in (("book", do_book), ("cover", do_cover), ("bits", do_bits), ("frames", do_frames), ("stall", do_stall), ("tag", do_tag), ("extras", do_extras), ("rush", do_rush)):
    if want(n): print(n); fn()
