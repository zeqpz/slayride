"""Pack named cut-outs into one WebP atlas + JSON for frontend/effects.js (FX.atlas).

{"size": [W, H], "f": {name: [sx, sy, w, h, ox, oy, fw, fh]}} - where the ink is in the sheet and where it sits in the
picture's own full box (the page positions the box, so frames of one clip never jump), plus any extra numbers given."""
import json, os
from PIL import Image
import keying as K

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT = os.path.join(ROOT, "frontend", "assets", "fx")


def pack(name, items, width=1024, extra=None, quality=86, gut=3):
    cut = {}
    for k, im in items.items():
        bb = im.getchannel("A").point(lambda v: 255 if v > 5 else 0).getbbox() or (0, 0, 1, 1)
        cut[k] = (im.crop(bb), bb[0], bb[1], im.width, im.height)
    x = y = gut; row = 0; pos = {}
    for k in sorted(cut, key=lambda k: -cut[k][0].height):
        im = cut[k][0]
        if im.width + 2 * gut > width: raise SystemExit(f"{k} is wider than the sheet")
        if x + im.width + gut > width: x, y, row = gut, y + row + gut, 0
        pos[k] = (x, y); x += im.width + gut; row = max(row, im.height)
    S = Image.new("RGBA", (width, y + row + gut), (0, 0, 0, 0))
    F = {}
    for k in items:
        im, ox, oy, fw, fh = cut[k]
        S.paste(im, pos[k]); F[k] = [*pos[k], im.width, im.height, ox, oy, fw, fh]
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name + ".webp"); t = p + ".tmp"
    K.defringe(S).save(t, "WEBP", quality=quality, method=6, exact=True); os.replace(t, p)
    json.dump(dict(size=S.size, f=F, **(extra or {})), open(os.path.join(OUT, name + ".json"), "w"), separators=(",", ":"), default=float)
    print(f"{name}: {len(F)} pictures, {S.width}x{S.height}, {os.path.getsize(p) // 1024} KB, GPU {S.width * S.height * 4 / 2 ** 20:.1f} MB")
