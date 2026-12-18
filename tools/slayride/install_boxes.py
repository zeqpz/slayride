"""Two plates that were stretched to their boxes, redrawn and installed at their own shape (owner, 2026-12-17: "we
should never stretch the resolution of the image or sizing").

  total_bg.webp    the win total's burst (was peak_install.py's 1.79:1 drawing squeezed to 2.39:1: its baubles and
                   coins were ovals). Now art/slayride/raw/total_bg_wide.png (Gemini 3 Pro Image, 21:9, magenta),
                   keyed, trimmed and scaled evenly to 1400 wide; the page lays it with `contain` (never 100% 100%).
  banner_box.webp  the sign behind the banners and the spins counters (was a candy-cane sign stretched 95% wide). Now
                   art/slayride/raw/banner_wood.png (wood and snow and bulbs, to match the board's frame), scaled
                   evenly to 293 px tall and made long by REPEATING, never stretching: each horizontal band of the
                   sign (snow and top bulbs, the red face, the bottom bulbs) repeats a whole run of its own bulbs,
                   cut in the gaps between them, until the sign is as long as its box. The page cuts it in nine
                   (border-image) for the counters; the slices are printed here.

    .venv/Scripts/python.exe tools/slayride/install_boxes.py [--debug DIR]
"""
import argparse, os, sys
import numpy as np, cv2
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_wood_frames import key_alpha  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
A = os.path.join(ROOT, "frontend", "assets")
BANNER_H, BANNER_W = 293, 1440
FADE = 14            # px of cross-fade where two runs of a band meet (in a gap between bulbs)


def cutout(name):
    im = np.asarray(Image.open(os.path.join(RAW, name + ".png")).convert("RGB"))
    fg, al = key_alpha(im)
    ys, xs = np.where(al > .5)
    rgba = np.dstack([fg, al * 255]).astype(np.uint8)[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return Image.fromarray(rgba, "RGBA")


def even(im, w=None, h=None):
    k = (w / im.width) if w else (h / im.height)
    return im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)


def total():
    im = even(cutout("total_bg_wide"), w=1400)
    im.save(os.path.join(A, "total_bg.webp"), "WEBP", quality=88, method=6)
    print("total_bg", im.size, "aspect %.4f" % (im.width / im.height))


def bulbs_profile(a, y0, y1):
    """How much bulb each column of a band has: bright saturated colour (the glass), not the red face's flat paint."""
    hsv = cv2.cvtColor(np.ascontiguousarray(a[y0:y1, :, :3]), cv2.COLOR_RGB2HSV).astype(np.float32)
    s, v = hsv[..., 1] / 255, hsv[..., 2] / 255
    glass = ((s > .35) & (v > .62)) | ((s < .25) & (v > .85))          # coloured glass, or a white bulb
    return (glass & (a[y0:y1, :, 3] > 200)).mean(0)


def period(p, lo, hi):
    """The bulbs' spacing: the strongest repeat of the profile between lo and hi px."""
    q = p - p.mean()
    ac = np.array([(q[:-k] * q[k:]).sum() for k in range(lo, hi)])
    return lo + int(np.argmax(ac))


def gaps(p, per):
    """Columns between bulbs: the local minima of the (smoothed) bulb profile, about a period apart."""
    sm = np.convolve(p, np.ones(5) / 5, "same")
    out, x = [], 0
    while x < len(sm):
        seg = sm[x:x + per]
        out.append(x + int(np.argmin(seg))); x = out[-1] + per // 2
    return [g for i, g in enumerate(out) if i == 0 or g - out[i - 1] > per // 2]


def join(pieces, overlaps):
    out = pieces[0]
    for pc, o in zip(pieces[1:], overlaps):
        w = np.linspace(0, 1, o)[None, :, None]
        out = np.concatenate([out[:, :-o], out[:, -o:] * (1 - w) + pc[:, :o] * w, pc[:, o:]], 1)
    return out


def band_long(band, gs, unit_bulbs, width):
    """One band made `width` long without stretching: its own left part up to a gap gl, then a run of `unit_bulbs`
    whole bulbs (gap to gap) repeated m times, then its own right part from a gap gr. Each join is cross-faded; the
    joins' widths (6-26 px) take up what whole runs cannot, so the band comes out exactly `width` long."""
    W = band.shape[1]
    best = None
    for li in range(min(3, len(gs))):
        for ri in range(max(0, len(gs) - 3), len(gs)):
            if gs[ri] - gs[li] < 3 * (W // 20):
                continue
            for k in range(li, len(gs) - unit_bulbs):
                u = gs[k + unit_bulbs] - gs[k]
                if gs[k + unit_bulbs] > gs[ri]:
                    break
                for m in range(1, 12):
                    total = gs[li] + m * u + (W - gs[ri])
                    seams = m + 1
                    o = (total - width) / seams
                    if 6 <= o <= 26:
                        score = abs(o - 14)
                        if best is None or score < best[0]:
                            best = (score, li, ri, k, m, total)
    if best is None:
        raise SystemExit("no tiling fits")
    _, li, ri, k, m, total = best
    unit = band[:, gs[k]:gs[k + unit_bulbs]]
    pieces = [band[:, :gs[li]]] + [unit] * m + [band[:, gs[ri]:]]
    seams = m + 1
    tot_o = total - width
    ov = [tot_o // seams + (1 if i < tot_o % seams else 0) for i in range(seams)]
    out = join(pieces, ov)
    assert out.shape[1] == width, out.shape
    return out, dict(gl=gs[li], gr=gs[ri], unit=(gs[k], gs[k + unit_bulbs]), m=m, overlaps=ov)


def banner(dbg):
    """The sign made long by repeating one run of itself [s, s+L) - about five bulbs - m-1 more times after it. The
    run is chosen where its two ends look most alike (a cut in a gap, wire to wire), so each join, cross-faded over
    its overlap, is hard to see; the sign's own two ends and posts are kept as drawn."""
    im = even(cutout("banner_wood"), h=BANNER_H)
    a = np.asarray(im).astype(np.float32)
    H, W = a.shape[:2]
    width = BANNER_W
    best = None
    for m1 in range(2, 8):                                   # extra runs
        base = (width - W) / m1                               # L - o
        for o in range(8, 27):
            L = int(round(base + o))
            if L < 120 or L > W * .55:
                continue
            for st in range(int(W * .17), int(W * .83) - L):
                c = np.abs(a[:, st + L - o:st + L] - a[:, st:st + o]).mean()
                if best is None or c < best[0]:
                    best = (c, m1, L, o, st)
    c, m1, L, o, st = best
    # exact length: the overlaps share what rounding left over
    tot_o = W + m1 * L - width
    ov = [tot_o // m1 + (1 if i < tot_o % m1 else 0) for i in range(m1)]
    pieces = [a[:, :st + L]] + [a[:, st:st + L]] * m1
    out = join(pieces, ov)
    out = np.concatenate([out, a[:, st + L:]], 1)            # the sign's own right end, straight on
    assert out.shape[1] == width, out.shape
    res = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")
    res.save(os.path.join(A, "banner_box.webp"), "WEBP", quality=88, method=6)
    print("banner_box", res.size, "from a", (W, H), "drawing: run", (st, st + L), "x", m1, "more, overlaps", ov, "join cost %.1f" % c)
    if dbg:
        os.makedirs(dbg, exist_ok=True)
        bg = Image.new("RGBA", res.size, (40, 60, 110, 255)); bg.alpha_composite(res)
        bg.convert("RGB").save(os.path.join(dbg, "banner_box.png"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--debug")
    a = ap.parse_args()
    total()
    banner(a.debug)


if __name__ == "__main__":
    main()
