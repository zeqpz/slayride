"""Slay Ride: every scene gets a normal sky (owner, 2026-12-17: "the spinning circles are weird and obnixious just make
the backgrounds all have a normal sky").

The skies were redrawn by Gemini 3 Pro Image (OpenRouter, 16:9 at 4K = 5504 x 3072) as edits of each plate: the rings
replaced by a dusk sky (base), a storm (SNOWED IN, whose painted snow streaks went too: the snow falls live now), a starry
midnight (NAUGHTY LIST), a sunset (NITRO) and a teal night (SANTA'S STASH) - art/slayride/raw/sky_<scene>.png.

  plates   each bonus plate is the whole new drawing, scaled evenly to cover 2560 x 1440 (the 4K picture's 1.792 is
           trimmed by 10 px a side, never squeezed), and its 1600 x 900 twin for phones
  base     the base plate keeps every pixel that is not sky - the chimney, the lights, the masks and the clouds are cut
           from it (scene_cut.py) - and takes the new sky: the drawing is lined up on the plate (ORB features on the
           foreground, a similarity: scale and shift only) and laid in where the plate's red rings were. The still
           wall (bonus_wall, phones and the menus) is the same plate with its own drawn clouds put back over the new sky.

  The drifting clouds (layers/cloud_l, cloud_r, cloud_w) and the wall's own clouds lose the old red sky's rim (dusk()).

  .venv/Scripts/python.exe tools/slayride/sky_normal.py plates|base|clouds [--from DIR_OF_ORIGINALS] [--debug DIR]
"""
import os, sys
import numpy as np
import cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
A = os.path.join(ROOT, "frontend", "assets")
PLATES = ("zombie", "midnight", "nitro", "stash")


def rgb(p):
    return np.asarray(Image.open(p).convert("RGB"))


def cover(a, W, H):
    """scaled evenly to cover W x H, centred, the overhang trimmed"""
    h, w = a.shape[:2]
    k = max(W / w, H / h)
    b = cv2.resize(a, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
    y0, x0 = (b.shape[0] - H) // 2, (b.shape[1] - W) // 2
    return b[y0:y0 + H, x0:x0 + W]


def save(a, path, q=90):
    import time
    tmp = path + ".tmp"
    Image.fromarray(a).save(tmp, "WEBP", quality=q, method=6)
    for i in range(20):   # (a file the local server is sending can refuse to be replaced for a moment)
        try:
            os.replace(tmp, path); break
        except OSError:
            time.sleep(.5)
    else:
        raise SystemExit("could not replace " + path)
    print("  ", os.path.relpath(path, ROOT), a.shape[1], "x", a.shape[0], os.path.getsize(path) // 1024, "KB")


def plates():
    for n in PLATES:
        g = rgb(os.path.join(RAW, f"sky_{n}.png"))
        save(cover(g, 2560, 1440), os.path.join(A, "scene", f"plate_{n}.webp"), 88)
        save(cover(g, 1600, 900), os.path.join(A, "scene", f"plate_{n}_m.webp"), 86)


def rings(a):
    """the base plate's sky: its red rings (a red of any depth), the part joined to the middle of the sky"""
    hsv = cv2.cvtColor(a, cv2.COLOR_RGB2HSV)
    h, s, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
    red = ((h < 12) | (h > 166)) & (s > 110) & (v > 45)
    red = cv2.morphologyEx(red.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab = cv2.connectedComponents(red)
    H, W = red.shape
    seeds = {lab[y, x] for y in range(int(H * .05), int(H * .3), 40) for x in range(int(W * .3), int(W * .7), 60)} - {0}
    m = np.isin(lab, list(seeds)).astype(np.uint8)
    # and the bits of ring seen between the pines' boughs (cut off from the rest): any red in the upper half away from
    # the cabin, which is the only red thing drawn up there
    n1, lab1, st1, cen1 = cv2.connectedComponentsWithStats(red)
    for i in range(1, n1):
        cx, cy = cen1[i]
        if cy < H * .5 and cx > W * .3 and st1[i, cv2.CC_STAT_AREA] >= 6:
            m[lab1 == i] = 1
    # fill the holes inside (a dark band's speck) but not the clouds' or the trees' (they touch the edge or the ground)
    inv = 1 - m
    n2, lab2, st, _ = cv2.connectedComponentsWithStats(inv)
    for i in range(1, n2):
        if st[i, cv2.CC_STAT_AREA] < 400:
            m[lab2 == i] = 1
    return m


def dusk(a, sel=None):
    """the old red sky's light taken off a cloud: its deep reds (the rim the red sky left round it) become the night's
    ink and its bright reds a soft rose - the brightness kept, so the drawing is unchanged"""
    rgb_ = a[..., :3].astype(np.float32)
    hsv = cv2.cvtColor(np.ascontiguousarray(a[..., :3]), cv2.COLOR_RGB2HSV).astype(int)
    red = ((hsv[..., 0] < 14) | (hsv[..., 0] > 164)) & (hsv[..., 1] > 90)
    if sel is not None:
        red &= sel
    L = rgb_ @ np.float32([.299, .587, .114])
    ink = np.stack([L * .62, L * .6, L * 1.05], -1)
    rose = np.stack([L * 1.08, L * .93, L * .98], -1)
    t = np.clip((hsv[..., 2] - 120) / 90, 0, 1)[..., None]          # dark -> ink, light -> rose
    new = ink * (1 - t) + rose * t
    out = a.copy()
    out[..., :3][red] = new[red].round().clip(0, 255).astype(np.uint8)
    return out


def clouds():
    """the drifting clouds layers.js lays over the base sky were cut from the red-sky picture: the same treatment"""
    for n in ("cloud_l", "cloud_r", "cloud_w"):
        p = os.path.join(A, "scene", "layers", n + ".webp")
        src = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else None
        a = np.asarray(Image.open(os.path.join(src, n + ".webp") if src else p).convert("RGBA"))
        b = dusk(a)
        tmp = p + ".tmp"
        Image.fromarray(b, "RGBA").save(tmp, "WEBP", quality=90, method=6)
        os.replace(tmp, p)
        print("  ", n, b.shape[1], "x", b.shape[0])


def register(orig, gen, keep):
    """the generated drawing lined up on the plate: evenly scaled first, then a similarity found from the foreground"""
    H, W = orig.shape[:2]
    g0 = cv2.resize(gen, (W, round(gen.shape[0] * W / gen.shape[1])), interpolation=cv2.INTER_AREA)
    k = 1920 / W
    a = cv2.cvtColor(cv2.resize(orig, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    b = cv2.cvtColor(cv2.resize(g0, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
    mk = cv2.resize(keep, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_NEAREST) * 255
    orb = cv2.ORB_create(6000)
    ka, da = orb.detectAndCompute(a, mk)
    kb, db = orb.detectAndCompute(b, None)
    mt = sorted(cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(da, db), key=lambda m: m.distance)[:1500]
    pa = np.float32([ka[m.queryIdx].pt for m in mt]) / k
    pb = np.float32([kb[m.trainIdx].pt for m in mt]) / k
    M, inl = cv2.estimateAffinePartial2D(pb, pa, method=cv2.RANSAC, ransacReprojThreshold=4, maxIters=5000)
    s = float(np.hypot(M[0, 0], M[1, 0]))
    print("   lined up: scale %.4f shift (%.1f, %.1f), %d of %d matches" % (s, M[0, 2], M[1, 2], int(inl.sum()), len(mt)))
    return cv2.warpAffine(g0, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def base(dbg):
    back_p = os.path.join(A, "scene", "layers", "back.webp")
    wall_p = os.path.join(A, "bonus_wall.webp")
    # read from the plates as they were before (--from DIR: back.webp, bonus_wall.webp), so a second run starts clean
    src = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else None
    orig = rgb(os.path.join(src, "back.webp") if src else back_p)
    wall = rgb(os.path.join(src, "bonus_wall.webp") if src else wall_p)
    gen = rgb(os.path.join(RAW, "sky_back.png"))
    sky = rings(orig)
    print("   sky: %.1f%% of the plate" % (100 * sky.mean()))
    al = register(orig, gen, (1 - cv2.dilate(sky, np.ones((31, 31), np.uint8))).astype(np.uint8))
    # laid in a little past the rings' edge (the reddish rim the old sky left on the pines' ink), feathered
    m = cv2.dilate(sky, np.ones((5, 5), np.uint8)).astype(np.float32)
    m = cv2.GaussianBlur(m, (0, 0), 1.6)[..., None]
    out = (orig * (1 - m) + al * m).round().clip(0, 255).astype(np.uint8)
    save(out, back_p, 90)
    save(cover(out, 1600, 900), back_p.replace(".webp", "_m.webp"), 86)
    # the still wall: the same, with the clouds it was drawn with put back (where it differs from the plate, in the sky)
    d = np.abs(wall.astype(int) - orig.astype(int)).mean(2)
    cl = ((d > 18) & (np.arange(d.shape[0])[:, None] < d.shape[0] * .45)).astype(np.uint8)
    cl = cv2.morphologyEx(cl, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(cl)
    big = np.zeros_like(cl)
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] > 3000:
            big[lab == i] = 1
    big = cv2.dilate(big, np.ones((3, 3), np.uint8)).astype(np.float32)
    big = cv2.GaussianBlur(big, (0, 0), 1.0)[..., None]
    wall = dusk(wall, big[..., 0] > .02)
    w2 = (out * (1 - big) + wall * big).round().clip(0, 255).astype(np.uint8)
    save(w2, wall_p, 90)
    save(cover(w2, 1600, 900), wall_p.replace(".webp", "_m.webp"), 86)
    if dbg:
        os.makedirs(dbg, exist_ok=True)
        Image.fromarray(out).resize((1920, 1080), Image.LANCZOS).save(os.path.join(dbg, "back.jpg"), quality=88)
        Image.fromarray(w2).resize((1920, 1080), Image.LANCZOS).save(os.path.join(dbg, "wall.jpg"), quality=88)
        Image.fromarray(out[300:1300, 0:1500]).save(os.path.join(dbg, "back_crop_l.jpg"), quality=92)
        Image.fromarray(out[100:1100, 2600:3840]).save(os.path.join(dbg, "back_crop_r.jpg"), quality=92)
        Image.fromarray((sky * 255).astype(np.uint8)).resize((960, 540)).save(os.path.join(dbg, "sky_mask.png"))


if __name__ == "__main__":
    dbg = sys.argv[sys.argv.index("--debug") + 1] if "--debug" in sys.argv else None
    {"base": lambda: base(dbg), "plates": plates, "clouds": clouds}[sys.argv[1]]()
