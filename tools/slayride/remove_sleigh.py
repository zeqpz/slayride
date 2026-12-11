"""Slay Ride: the sleigh taken out of the scene behind Santa (owner, 2026-12-10: "make santa claus just standing on snow
not the sleigh because it doesn't look right").

The image model redrew the plate's bottom-right corner (x 2304.., y 1136.. of the 3840 x 2160 plate) without the sleigh
(art/slayride/raw/nosleigh_<plate>.png, jobs b5_nosleigh_*.json). The redraw is laid back over the plate by SIFT +
RANSAC (a similarity: the model redraws at its own scale and shift), its tone matched to the plate along the seams, and
blended in under a mask feathered across its left and top edges (its right and bottom edges are the plate's own).

    .venv/Scripts/python.exe tools/slayride/remove_sleigh.py back|zombie
"""
import os, sys
import cv2
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
A = os.path.join(ROOT, "frontend", "assets")
PLATES = {   # name: (plate file, its _m twin, the redraw, crop box in 3840 x 2160 plate px, extra copies)
    "back": ("scene/layers/back.webp", "scene/layers/back_m.webp", "nosleigh_back", (2304, 1136, 3840, 2160), ["bonus_wall.webp"]),
    "zombie": ("scene/plate_zombie.webp", "scene/plate_zombie_m.webp", "nosleigh_zombie", (2304, 1136, 3840, 2160), []),
}
FEATHER = 90   # px (plate scale) of blend across the crop's left and top edges


def main(name):
    src, srcm, raw, (x0, y0, x1, y1), copies = PLATES[name]
    plate = Image.open(os.path.join(A, src)).convert("RGB")
    k = plate.width / 3840
    box = tuple(round(v * k) for v in (x0, y0, x1, y1))
    crop = np.asarray(plate.crop(box))
    red = np.asarray(Image.open(os.path.join(ROOT, "art", "slayride", "raw", raw + ".png")).convert("RGB").resize((crop.shape[1], crop.shape[0]), Image.LANCZOS))
    # align the redraw to the plate on the parts both share (SIFT + RANSAC similarity)
    g0, g1 = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY), cv2.cvtColor(red, cv2.COLOR_RGB2GRAY)
    sift = cv2.SIFT_create(6000)
    k0, d0 = sift.detectAndCompute(g0, None); k1, d1 = sift.detectAndCompute(g1, None)
    m = cv2.BFMatcher().knnMatch(d1, d0, k=2)
    good = [a for a, b in m if a.distance < .7 * b.distance]
    M, inl = cv2.estimateAffinePartial2D(np.float32([k1[a.queryIdx].pt for a in good]), np.float32([k0[a.trainIdx].pt for a in good]),
                                         method=cv2.RANSAC, ransacReprojThreshold=3.0)
    s = float(np.hypot(M[0, 0], M[1, 0])); print(f"{name}: {int(inl.sum())}/{len(good)} matches, scale {s:.4f}, shift {M[0, 2]:.1f},{M[1, 2]:.1f}")
    red = cv2.warpAffine(red, M, (crop.shape[1], crop.shape[0]), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)
    # the mask: 1 inside, feathered to 0 at the crop's left and top edges
    h, w = crop.shape[:2]; f = max(8, round(FEATHER * k))
    yy, xx = np.mgrid[0:h, 0:w]
    a = np.clip(np.minimum(xx / f, yy / f), 0, 1)
    a = a * a * (3 - 2 * a)
    # tone: match the redraw's mean colour to the plate's in the band the blend crosses
    band = (a > 0) & (a < 1)
    gain = crop[band].reshape(-1, 3).mean(0) / np.maximum(1, red[band].reshape(-1, 3).mean(0))
    print("  tone gain", gain.round(3))
    red = np.clip(red * gain, 0, 255)
    out = crop * (1 - a[..., None]) + red * a[..., None]
    plate.paste(Image.fromarray(out.round().astype(np.uint8)), box[:2])
    q = 86
    plate.save(os.path.join(A, src), "WEBP", quality=q, method=6)
    for c in copies:
        plate.save(os.path.join(A, c), "WEBP", quality=q, method=6)
    pm = Image.open(os.path.join(A, srcm))
    small = plate.resize(pm.size, Image.LANCZOS)
    small.save(os.path.join(A, srcm), "WEBP", quality=82, method=6)
    for c in copies:
        small.save(os.path.join(A, c.replace(".webp", "_m.webp")), "WEBP", quality=82, method=6)
    print("  wrote", src, srcm, *copies, os.path.getsize(os.path.join(A, src)), os.path.getsize(os.path.join(A, srcm)))


if __name__ == "__main__":
    main(sys.argv[1])
