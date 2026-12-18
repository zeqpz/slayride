"""Take the long neon tube off the cabin's upper roof (owner, 2026-12-17: "get rid of the right led strip").

The base plate's cabin has two red neon tubes: one along the lower eave, and one running diagonally down the upper
roof's snowy edge toward the board - "the right" one. The roof round it (art/slayride/raw/roof_no_neon.png) was
repainted without it by Gemini 3 Pro Image through OpenRouter, from the plate's own crop (x 380-1170, y 640-1170, the
exact shape of its 2528 x 1696 answer, so it comes back down by one even scale). Only the tube's own pixels, their
glow on the snow and what the new snow edge needs round them are taken from it; the rest of the plate is untouched.
Then the light maps are cut again (scene_cut.py) so there is no lit tube to flicker where it was, and the
phones' plate (back_m.webp) is made again from the new plate, as scene_live.py makes it.

    .venv/Scripts/python.exe tools/slayride/roof_neon_off.py [--from THE_PLATE_WITH_THE_TUBE] [--to PLATE.webp] [--debug DIR]

--to writes another plate of the same picture (default: the layered scene's back.webp) and its 1600-wide _m twin:
frontend/assets/bonus_wall.webp is the static copy of the scene the phones and the loading screen show, clouds and all.
"""
import os, sys
import numpy as np
import cv2
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
L = os.path.join(ROOT, "frontend", "assets", "scene", "layers")
CROP = (380, 640, 1170, 1170)
# the tube's run (crop px): from the top edge down the roof to its end under the snow, clear of the dormer's own short
# tube and the lower eave's
RUN = np.array([[150, 0], [215, 0], [300, 95], [440, 175], [560, 245], [680, 330], [690, 385], [610, 380], [470, 300], [330, 215], [230, 130], [150, 40]], np.int32)
# the tube's start, where it curls out from under the dormer's snow at the peak, lay above CROP and stayed, with a
# straight seam in the snow where CROP began: a second repaint (art/slayride/raw/roof_no_neon_top.png, Gemini 3 Pro
# Image, from the plate's crop CROP2 after the first pass, 3:2 like its answer) is laid over the peak alone (PEAK, crop
# px), nudged by the ~0.85 px the model's redraw sits to the left
CROP2 = (300, 420, 900, 820)
PEAK = np.array([[165, 135], [300, 135], [350, 190], [350, 300], [300, 318], [250, 282], [205, 248], [165, 240]], np.int32)
SHIFT2 = (.85, .24)


def peak(plate):
    x0, y0, x1, y1 = CROP2
    old = plate[y0:y1, x0:x1].astype(np.float32)
    new = np.asarray(Image.open(os.path.join(ROOT, "art", "slayride", "raw", "roof_no_neon_top.png")).convert("RGB")
                     .resize((x1 - x0, y1 - y0), Image.LANCZOS)).astype(np.float32)
    new = cv2.warpAffine(new, np.float32([[1, 0, SHIFT2[0]], [0, 1, SHIFT2[1]]]), (x1 - x0, y1 - y0), borderMode=cv2.BORDER_REPLICATE)
    m = np.zeros(old.shape[:2], np.uint8); cv2.fillPoly(m, [PEAK], 1)
    w = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 5)[..., None]
    out = old * (1 - w) + new * w
    plate[y0:y1, x0:x1] = np.clip(out, 0, 255).astype(np.uint8)
    return old, out, w


def main():
    dbg = sys.argv[sys.argv.index("--debug") + 1] if "--debug" in sys.argv else None
    src = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else os.path.join(L, "back.webp")
    plate = np.asarray(Image.open(src).convert("RGB")).copy()
    x0, y0, x1, y1 = CROP
    old = plate[y0:y1, x0:x1].astype(np.float32)
    new = np.asarray(Image.open(os.path.join(ROOT, "art", "slayride", "raw", "roof_no_neon.png")).convert("RGB")
                     .resize((x1 - x0, y1 - y0), Image.LANCZOS)).astype(np.float32)
    r, g, b = old[..., 0], old[..., 1], old[..., 2]
    pink = (r > 190) & (g < 150) & (b < 170) & (b > g - 30)       # the tube and its glow (pink-red, not the sky's deep red)
    core = (r > 230) & (g > 180) & (b > 180) & (cv2.dilate(pink.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
    run = np.zeros(pink.shape, np.uint8); cv2.fillPoly(run, [RUN], 1)
    tube = (pink | core) & (run > 0)
    m = cv2.dilate(tube.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
    # and where the new snow edge differs from the old right beside it (its icicles reach a little further)
    diff = np.abs(new - old).mean(-1) > 40
    near = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41))) > 0
    m = ((m > 0) | (diff & near & (run > 0))).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    # the eave's tube stays exactly as drawn: its pieces are the pink runs low in the crop that aren't the roof's tube
    n, lab, st, _ = cv2.connectedComponentsWithStats((pink | core).astype(np.uint8), 8)
    roof = 1 + max(range(n - 1), key=lambda i: ((lab == i + 1) & tube).sum())     # the piece the roof's tube is
    ys = np.arange(pink.shape[0])[:, None]
    eave = (pink | core) & (lab != roof) & (ys >= 330)
    m = m * (cv2.dilate(eave.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) == 0)
    w = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 3.5)[..., None]
    out = old * (1 - w) + new * w
    plate[y0:y1, x0:x1] = np.clip(out, 0, 255).astype(np.uint8)
    old2, out2, w2 = peak(plate)
    dst = sys.argv[sys.argv.index("--to") + 1] if "--to" in sys.argv else os.path.join(L, "back.webp")
    Image.fromarray(plate).save(dst, "WEBP", quality=88, method=6)
    Image.fromarray(plate).resize((1600, 900), Image.LANCZOS).save(dst[:-5] + "_m.webp", "WEBP", quality=86, method=6)
    print("tube px", int(tube.sum()), "blended px", int((w[..., 0] > .5).sum()))
    if dbg:
        os.makedirs(dbg, exist_ok=True)
        vis = np.concatenate([old, out, np.repeat(w * 255, 3, -1)], 1)
        Image.fromarray(np.clip(vis, 0, 255).astype(np.uint8)).save(os.path.join(dbg, "roof_blend.jpg"), quality=85)
        vis = np.concatenate([old2, out2, np.repeat(w2 * 255, 3, -1)], 1)
        Image.fromarray(np.clip(vis, 0, 255).astype(np.uint8)).save(os.path.join(dbg, "roof_peak.jpg"), quality=88)


if __name__ == "__main__":
    main()
