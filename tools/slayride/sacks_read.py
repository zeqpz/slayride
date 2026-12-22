"""Santa's sacks, made to read at the size they are really shown (about 80 px across on a 1200x675 window).

  python tools/slayride/sacks_read.py SRC_DIR [--test OUT.jpg]     (SRC_DIR: the sheets cut_sacks.py wrote)

The drawing stays; what drowned it at that size goes: the stipple and fine hatching (which average to mud) are smoothed
inside each inked shape, the cloth's middle tones are lifted and its colour made fuller, the outer ink line is drawn heavier.
(Tried and thrown out: a pale edge outside the ink. It read best of all, and as a sticker.)
Also cuts the five name plates (assets/world/<w>/tag.webp) from art/slayride/raw/wx_tags_a.png."""
import os, sys
import cv2
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "frontend", "assets", "sacks")


def read(a, cw, ch):
    """One sheet of cells cw x ch (each cell on its own, so no edge runs into its neighbour)."""
    H, W = a.shape[:2]
    out = np.zeros_like(a, np.float32)
    for y in range(0, H, ch):
        for x in range(0, W, cw):
            c = a[y:y + ch, x:x + cw].astype(np.float32)
            al = c[..., 3] / 255
            solid = np.clip((al - .75) / .2, 0, 1)                 # (the soft shadow painted under the foot is not the sack)
            if solid.max() < .5: out[y:y + ch, x:x + cw] = c; continue
            rgb = c[..., :3]
            bg = np.where(al[..., None] > .02, rgb, 0).astype(np.uint8)
            sm = cv2.bilateralFilter(cv2.medianBlur(bg, 3), 7, 42, 4).astype(np.float32)
            lum = sm.mean(-1, keepdims=True) / 255
            ink = np.clip((.24 - lum) / .12, 0, 1)                 # the ink stays ink
            lab = sm / 255
            up = np.clip(lab, 0, 1) ** .72 * 1.06
            g = up.mean(-1, keepdims=True); up = np.clip(g + (up - g) * 1.22, 0, 1)
            col = up * (1 - ink) + lab * .8 * ink
            m = (solid > .5).astype(np.uint8)
            n, l, st, _ = cv2.connectedComponentsWithStats(m, 8)
            for i in range(1, n):
                if st[i, 4] < 90: m[l == i] = 0
            E = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
            sf = lambda k, r: cv2.GaussianBlur(cv2.dilate(k, E(r)).astype(np.float32) if r else k.astype(np.float32), (0, 0), .8)
            line = sf(m, 4)
            res = np.dstack([rgb / 255 * 0 + np.array([.04, .06, .16]), np.where(solid > .5, 0, al)])   # the contact shadow stays, in ink blue
            def over(res, colr, a_):
                a0 = res[..., 3]; o = a_ + a0 * (1 - a_)
                c_ = (colr * a_[..., None] + res[..., :3] * (a0 * (1 - a_))[..., None]) / np.maximum(o, 1e-4)[..., None]
                return np.dstack([c_, o])
            res = over(res, np.array([.05, .04, .07]), np.clip(line, 0, 1))
            res = over(res, col, solid)
            out[y:y + ch, x:x + cw] = np.clip(res, 0, 1) * 255
    return out.astype(np.uint8)


def tags():
    from install_world_frames import key
    from install_world_pieces import shrink, cutrun, save
    fg, al = key(np.asarray(Image.open(os.path.join(ROOT, "art", "slayride", "raw", "wx_tags_a.png")).convert("RGB")))
    a = np.dstack([fg, al * 255])
    n, lab, st, _ = cv2.connectedComponentsWithStats((al > .5).astype(np.uint8), 8)
    b = sorted([st[i] for i in range(1, n) if st[i, 4] > 50000], key=lambda s: s[1])
    assert len(b) == 5
    for w, (x, y, tw, th, _) in zip(("base", "snowed", "naughty", "stash", "nog"), b):
        t = a[y - 2:y + th + 2, x - 2:x + tw + 2]
        h = 84; t = shrink(t, round(t.shape[1] * h / t.shape[0]), h)
        t = cutrun(t, t.shape[1] - 226, 1)                          # shorter by its own middle, never squeezed
        save(t, os.path.join(ROOT, "frontend", "assets", "world", w, "tag.webp"), 88)


if __name__ == "__main__":
    src = sys.argv[1]
    test = sys.argv[sys.argv.index("--test") + 1] if "--test" in sys.argv else None
    rows = []
    for l in ("mini", "minor", "major", "max"):
        for suf, cw, ch in (("_s", 256, 256), ("", 256, 256), ("_b", 320, 368)):
            a = np.asarray(Image.open(os.path.join(src, l + suf + ".webp")).convert("RGBA"))
            o = read(a, cw, ch)
            if suf == "_s": rows.append((a[:256], o[:256]))
            if not test:
                p = os.path.join(OUT, l + suf + ".webp"); Image.fromarray(o, "RGBA").save(p, "WEBP", quality=86, method=6); print(p, os.path.getsize(p) // 1024, "KB")
    if test:
        S = Image.new("RGBA", (1700, 4 * 100 + 270), (52, 60, 98, 255))
        for i, (a, o) in enumerate(rows):
            for j, k in enumerate((a, o)):
                S.alpha_composite(Image.fromarray(k, "RGBA").resize((400, 80), Image.LANCZOS), (j * 420, i * 100 + 10))
            S.alpha_composite(Image.fromarray(o, "RGBA").resize((640, 128), Image.LANCZOS), (860 + (i % 2) * 0, i * 130))
        S.convert("RGB").save(test, quality=92)
    else: tags()
