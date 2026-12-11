"""Cut the b10 art (art/slayride/jobs/b10_trans2_bong.json) into the game's assets.

    .venv/Scripts/python.exe tools/slayride/cut_b10.py

THE BONG (owner, 2026-12-10: "the bongs don't fit on the board correctly and the top and bottom is to small"):
bong_beaker_e.png is cut in three so it fills its column exactly on every screen - the mouthpiece and the beaker
keep their shape, the tube between them repeats:
    assets/bong/top.webp    the snow-capped flared mouthpiece and the start of the tube (art rows 0..418)
    assets/bong/tube.webp   one repeat of the tube - its candy stripe and lights come round every 192 rows
                            (measured by comparing rows), its last rows blended into the rows before its first so it
                            tiles without a seam
    assets/bong/base.webp   the holly, the collar and the beaker on its flat foot (art rows 802.., 802 = 418 + 2 x 192,
                            so the tube arrives at it in step; its first rows blended from the tile's)
THE TRANSITIONS (owner, 2026-12-10: "we want real rendered and well animated transitions like snow covering the
screen, a simple swipe left / right with some slight blur animations etc we want it a mix of css and generated art"):
    assets/trans/puffs.webp   six drawn clouds of wind-driven powder snow (a 3 x 2 sheet) - the blizzard's front
    assets/trans/flakes.webp  sixteen drawn flakes and snow clumps (a 4 x 4 sheet) - the blizzard's flying snow
    assets/trans/snow.webp    a drawn white-out of driven snow - what the blizzard buries the screen in
    assets/trans/cane.webp    a drawn candy-cane pole - the edge of every swipe
    assets/trans/list.webp    Santa's naughty list, the page of it - NAUGHTY LIST's swipe
    assets/trans/*_mb.webp    the swipe panels smeared sideways (a horizontal motion blur, half size): faded in over
                              the sharp panel while it moves fast - a CSS blur filter animated on a screen-sized layer
                              cost a 200-400 ms stall the first time (QA 2026-12-10, a real GPU through ANGLE/D3D11)
The candy-cane pole gets its shadow drawn into it here, for the same reason (no CSS filter on it).
It prints the sprite rectangles the script (Trans in index.html) draws from.
"""
import json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "art", "slayride", "raw")
OUT = os.path.join(ROOT, "frontend", "assets")


def save(im, rel, q=86):
    p = os.path.join(OUT, rel)
    im.save(p, "WEBP", quality=q, method=6)
    print(f"{rel}: {im.size[0]}x{im.size[1]} {os.path.getsize(p) // 1024} KB")


def bong():
    a = np.array(Image.open(os.path.join(RAW, "bong_beaker_e.png")).convert("RGBA")).astype(np.float32)
    A = a[..., 3]
    rows = np.where((A > 8).any(1))[0]
    y0, y1 = max(0, rows.min() - 2), min(a.shape[0], rows.max() + 3)
    x0, x1 = 2, 510
    P, T0 = 192, 418                 # the tube's repeat, and where the mouthpiece piece ends (rows that match a repeat on)
    B0 = T0 + 2 * P                  # where the beaker piece starts: in step with the repeat
    pre = a * np.concatenate([np.ones(3), [1]])[None, None, :]   # (straight alpha is fine for a blend of near-opaque rows)
    tile = a[T0:T0 + P].copy()
    k = 40                           # the tile's last rows lean into the rows before its first: it flows round
    for i in range(k):
        t = (i + 1) / k
        tile[P - k + i] = (1 - t) * tile[P - k + i] + t * pre[T0 - k + i]
    base = a[B0:y1].copy()
    k2 = 28                          # the beaker piece's first rows come in from the tile's first rows
    for i in range(k2):
        t = (i + 1) / k2
        base[i] = (1 - t) * a[T0 + i] + t * base[i]
    W = 300
    def out(arr, rel):
        im = Image.fromarray(np.clip(arr[:, x0:x1], 0, 255).astype(np.uint8), "RGBA")
        im = im.resize((W, round(im.size[1] * W / im.size[0])), Image.LANCZOS)
        save(im, rel, 90)
        return im.size
    st = out(a[y0:T0], "bong/top.webp")
    tt = out(tile, "bong/tube.webp")
    sb = out(base, "bong/base.webp")
    hb = y1 - B0
    geo = {
        "top": [st[0], st[1]], "tube": [tt[0], tt[1]], "base": [sb[0], sb[1]],
        # where things are, as fractions: x of the cropped width, y of its own piece
        "mouth": round((40 - y0) / (T0 - y0), 3),            # the rim the cloud is blown out of (top piece)
        "tubeTop": round((215 - y0) / (T0 - y0), 3),         # the inside of the tube starts below the flare (top piece)
        "tubeEnd": round((1060 - B0) / hb, 3),               # and ends at the collar (base piece)
        "tubeX": [round((180 - x0) / (x1 - x0), 3), round(150 / (x1 - x0), 3)],
        "ember": [round((256 - x0) / (x1 - x0), 3), round((1135 - B0) / hb, 3)],
        "water": {"top": round((1300 - B0) / hb, 3), "bot": round((1445 - B0) / hb, 3),
                  "topX": [round((85 - x0) / (x1 - x0), 3), round((425 - x0) / (x1 - x0), 3)],
                  "botX": [round((35 - x0) / (x1 - x0), 3), round((475 - x0) / (x1 - x0), 3)]},
    }
    print("BONG_GEO =", json.dumps(geo))


def grid(name, cols, rows, size, rel, q=82, pad=2, floor=0):
    im = Image.open(os.path.join(RAW, name)).convert("RGBA")
    if floor:   # the drawing came with a faint haze over its whole sheet (alpha 1-30): it would pile up into a grey box
        a = np.array(im).astype(np.float32)
        a[..., 3] = np.clip((a[..., 3] - floor) * 255 / (255 - floor), 0, 255)
        im = Image.fromarray(a.astype(np.uint8), "RGBA")
    im = im.resize(size, Image.LANCZOS)
    A = np.array(im)[..., 3]
    cw, ch = size[0] // cols, size[1] // rows
    rects = []
    for r in range(rows):
        for c in range(cols):
            sub = A[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            ys, xs = np.where(sub > 10)
            rects.append([int(c * cw + max(0, xs.min() - pad)), int(r * ch + max(0, ys.min() - pad)),
                          int(min(cw, xs.max() + pad + 1) - max(0, xs.min() - pad)), int(min(ch, ys.max() + pad + 1) - max(0, ys.min() - pad))])
    save(im, rel, q)
    return rects


def trim(name, rel, h, q=86, shadow=0):
    im = Image.open(os.path.join(RAW, name)).convert("RGBA")
    im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
    im = im.resize((round(im.size[0] * h / im.size[1]), h), Image.LANCZOS)
    if shadow:   # a soft dark halo drawn round it (its drop shadow, baked)
        from PIL import ImageFilter
        big = Image.new("RGBA", (im.size[0] + 2 * shadow, im.size[1] + 2 * shadow), (0, 0, 0, 0))
        a = Image.new("L", big.size, 0); a.paste(im.getchannel("A"), (shadow, shadow))
        a = a.filter(ImageFilter.GaussianBlur(shadow / 2.2)).point(lambda v: int(v * .6))
        big.putalpha(a)
        big.alpha_composite(im, (shadow, shadow))
        im = big
    save(im, rel, q)
    return im.size


def hbox(a, n):
    """a horizontal box blur n px long (edges held)"""
    pad = np.pad(a, ((0, 0), (n // 2, n - n // 2), (0, 0)), mode="edge")
    c = np.cumsum(pad, axis=1, dtype=np.float64)
    c = np.concatenate([np.zeros_like(c[:, :1]), c], axis=1)
    return (c[:, n:] - c[:, :-n])[:, :a.shape[1]] / n


def smear(src, rel, w=720, k=.075):
    im = Image.open(os.path.join(OUT, src)).convert("RGB")
    im = im.resize((w, round(w * im.size[1] / im.size[0])), Image.LANCZOS)
    a = np.array(im).astype(np.float64)
    n = max(3, int(w * k))
    a = hbox(hbox(a, n), n)   # (twice: a soft-ended streak, not a hard box)
    save(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB"), rel, 70)


if __name__ == "__main__":
    bong()
    print("PUFFS =", json.dumps(grid("tr_puffs.png", 3, 2, (1200, 800), "trans/puffs.webp", 80, floor=28)))
    print("FLAKES =", json.dumps(grid("tr_flakes.png", 4, 4, (512, 512), "trans/flakes.webp", 84, floor=12)))
    save(Image.open(os.path.join(RAW, "tr_snowfill.png")).convert("RGB").resize((1280, 720), Image.LANCZOS), "trans/snow.webp", 74)
    save(Image.open(os.path.join(RAW, "tr_list.png")).convert("RGB").resize((1440, 810), Image.LANCZOS), "trans/list.webp", 78)
    print("CANE =", trim("tr_cane.png", "trans/cane.webp", 720, shadow=14))
    smear("trans/wrap.webp", "trans/wrap_mb.webp")
    smear("trans/list.webp", "trans/list_mb.webp")
