"""The game's logo, HOLLY HAZE (2026-12-24, the new name): the generated lettering cut off its magenta, the wreath O lifted so it
reads as a letter on the sign's dark wood, trimmed tight and saved for the sign and the opening cards.
  python tools/slayride/install_logo.py [raw name, h1_line_a]     art/slayride/raw/<name>.png -> frontend/assets/logo.webp"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fx'))
import cv2, numpy as np, keying
from PIL import Image
from scipy import ndimage as ndi
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def lift(im):
    """The leaves: a clear holly green with light tips instead of near-black; the ink lines between them stay."""
    a = np.asarray(im).copy(); hsv = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV).astype(np.float32); h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    leaf = ((h > 35) & (h < 95) & (s > 60) & (v > 38) & (a[..., 3] > 0)).astype(np.float32)
    lab, n = ndi.label(ndi.binary_dilation(leaf > 0, iterations=6)); big = np.argmax(np.bincount(lab.ravel())[1:]) + 1       # (the wreath only)
    k = np.clip(ndi.gaussian_filter(leaf * (lab == big), 1.2), 0, 1)
    nv = np.clip((v - 34) * 2.15 + 46, 0, 235); nh = h * .55 + 52 * .45; ns = np.clip(s * 1.02, 0, 215)
    hsv = np.dstack([h + (nh - h) * k, s + (ns - s) * k, v + (nv - v) * k]); a[..., :3] = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB)
    return Image.fromarray(a, 'RGBA')


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else 'h1_line_a'
    im = lift(keying.solid(Image.open(os.path.join(ROOT, 'art', 'slayride', 'raw', name + '.png'))))
    im = im.crop(im.getchannel('A').point(lambda x: 255 if x > 12 else 0).getbbox()); im = im.resize((1200, round(im.height * 1200 / im.width)), Image.LANCZOS)
    im.save(os.path.join(ROOT, 'frontend', 'assets', 'logo.webp'), 'WEBP', quality=90, method=6); print(im.size)


if __name__ == '__main__': main()
