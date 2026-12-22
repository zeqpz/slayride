"""The bonus title's two sheets of paper, drawn by one hand: the inked holly of the square sheet on both, smaller, and the game's
own ink line round the paper (the sheets came with none, a glossy holly on the wide one and a purple hair where the key had been).

  python tools/slayride/ink_papers.py          art/slayride/papers/{wide,square}_flat.webp -> frontend/assets/list/paper_{wide,square}.webp
Prints how far the lower leaf reaches, for the list's left edge (.bpad in index.html)."""
import os
import cv2, numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC, DST = os.path.join(ROOT, "art", "slayride", "papers"), os.path.join(ROOT, "frontend", "assets", "list")
INK = np.array([22, 14, 16], np.float32)
load = lambda n: np.asarray(Image.open(os.path.join(SRC, n + "_flat.webp")).convert("RGBA")).astype(np.float32)


def bare(a, w, h, f=60):
    """The holly's corner taken from the clean corner opposite, turned over, with a soft join."""
    r = a[:, ::-1]; x0 = np.argmax(a[a.shape[0] // 2, :, 3] > 128); x1 = np.argmax(r[a.shape[0] // 2, :, 3] > 128)
    r = np.roll(r, int(x0 - x1), 1); y, x = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    k = (np.clip((w - x) / f, 0, 1) * np.clip((h - y) / f, 0, 1))[..., None]; k = k * k * (3 - 2 * k)
    return a * (1 - k) + r * k


def holly():
    """What the pen did to the paper there: the drawing as a share of the paper's own colour, so it lies on any sheet."""
    c = load("square")[34:392, 24:362, :3]; paper = np.array([244, 232, 212], np.float32)
    d = c / paper; y, x = np.mgrid[0:c.shape[0], 0:c.shape[1]]
    e = np.minimum(np.minimum(x, y), np.minimum(c.shape[1] - 1 - x, c.shape[0] - 1 - y)) / 10.0
    k = np.clip((.93 - d.min(2)) / .12, 0, 1) * np.clip(e, 0, 1)
    return np.clip(d, 0, 1.02), k


def sheet(name, corner, at, s, w):
    a = bare(load(name), *corner); H, W = a.shape[:2]
    d, k = holly(); size = (int(d.shape[1] * s), int(d.shape[0] * s)); d = cv2.resize(d, size, interpolation=cv2.INTER_AREA); k = cv2.resize(k, size, interpolation=cv2.INTER_AREA)[..., None]
    x, y = at; p = a[y:y + size[1], x:x + size[0], :3]; p[:] = p * (1 - k) + np.array([244, 232, 212], np.float32) * d * k
    # the outline: a pen's, not a machine's - its weight wanders between .75 and 1.25 of w
    m = cv2.copyMakeBorder((a[..., 3] > 128).astype(np.uint8), 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m); m = (lab == 1 + int(np.argmax(st[1:, 4]))).astype(np.uint8)
    dist = cv2.distanceTransform(m, cv2.DIST_L2, 5)[1:-1, 1:-1]; rng = np.random.default_rng(7)
    wob = cv2.resize(rng.random((H // 70 + 2, W // 70 + 2)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    q = np.clip(w * (.75 + .5 * wob) + .5 - dist, 0, 1)[..., None]
    a[..., :3] = a[..., :3] * (1 - q) + INK * q; a[..., 3] = np.clip(dist, 0, 1) * 255
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(DST, f"paper_{name}.webp"), quality=88, method=6)
    leaf = np.where(k[int(size[1] * .55):, :, 0].max(0) > .8)[0].max() + x
    print(f"{name}: lower leaf to {leaf / W:.1%} across, {(y + size[1]) / H:.1%} down; {os.path.getsize(os.path.join(DST, f'paper_{name}.webp')) // 1024} KB")
    return leaf / W


def both():
    """Both sheets; how far each one's lower leaf reaches (install_win_art.py writes it into the stylesheet)."""
    return dict(wide=sheet("wide", (420, 360), (44, 34), .74, 7.5), square=sheet("square", (430, 460), (30, 34), .70, 7.0))


if __name__ == "__main__": both()
