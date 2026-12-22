"""The four bonus worlds' board frames (docs/rework/BRIEF.md, stream Worlds): keyed, laid exactly over the base frame.

Each world's frame was drawn as an edit of the base frame (art/slayride/jobs/w1_frames_*.json: the base frame is image 1,
a crop of the locked concept image 2). A drawing never comes back on the very same pixels, so it is registered here: the
clear part of its opening is measured and one scale and one shift (never a stretch) put it over the base frame's glass.
Horns, padlocks and barrels may stand out past the base frame's box, so each picture has a box of its own, given as
fractions of the base picture ("box" in the json).

  python tools/slayride/install_world_frames.py [--only naughty] [--k wide|sq] [--debug DIR]

Writes frontend/assets/world/<world>/frame_<k>.webp and frame_<k>.json: box, the sacks' feet on this world's top beam, and
its lights (kind, place, size - marked in LIGHTS below, or found where the base frame's bulbs hang), and an unlit atlas
frame_<k>_off.webp for the lights whose glass is drawn lit (framelights.js draws them)."""
import json, os, sys
import cv2
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_wood_frames import GLASS, LEVELS, HIDE, fill_holes, pack

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW, A = os.path.join(ROOT, "art", "slayride", "raw"), os.path.join(ROOT, "frontend", "assets")
WORLDS = ("snowed", "naughty", "stash", "nog")
SRC = {"wide": {"snowed": "wf_snowed_wide_c.v2", "naughty": "wf_naughty_wide_a.v2", "stash": "wf_stash_wide_b.v2", "nog": "wf_nog_wide_b.v2"},
       "sq": {"snowed": "wf_snowed_sq_b", "naughty": "wf_naughty_sq_b.v2", "stash": "wf_stash_sq_b", "nog": "wf_nog_sq_b.v2"}}
QUALITY = {"wide": 86, "sq": 82}
SQ_W = 1400          # (a phone's board is at most ~1100 device px wide)


def key(a, small=.002):
    """Alpha from the distance to the picture's own key colour, read off its border; the key taken back out of the edges."""
    f = a.astype(np.float32)
    e = np.concatenate([f[:8].reshape(-1, 3), f[-8:].reshape(-1, 3), f[:, :8].reshape(-1, 3), f[:, -8:].reshape(-1, 3)])
    k = np.median(e, 0)
    # how magenta: red and blue over green. Violet wax and lilac snow are far less so than the key
    mg = np.minimum(f[..., 0], f[..., 2]) - f[..., 1]
    kmg = min(k[0], k[2]) - k[1]
    bal = np.clip(1 - np.abs((f[..., 0] - f[..., 2]) - (k[0] - k[2])) / 95, 0, 1)
    m = np.clip(mg / kmg, 0, 1) * bal
    al = np.clip(1 - (m - .10) / (.86 - .10), 0, 1)
    # only next to the key: inside the drawing a violet stays solid
    bg = m > .55          # (the wax and the lilac snow stay under .4; a small pocket of the key can come back a little weak)
    near = cv2.dilate(bg.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    al = np.where(near, al, 1.0)
    fg = (f - (1 - al[..., None]) * k) / np.maximum(al[..., None], .05)
    fg = np.clip(fg, 0, 255)
    # what is left of the key's cast on a half-clear edge: pulled to its own grey (every edge is black ink)
    half = (al < .97) & near
    cast = np.clip(np.minimum(fg[..., 0], fg[..., 2]) - fg[..., 1], 0, None)
    fg[..., 0] -= np.where(half, cast, 0); fg[..., 2] -= np.where(half, cast, 0)
    # specks
    n, lab, st, _ = cv2.connectedComponentsWithStats((al > .4).astype(np.uint8), 8)
    big = st[1:, 4].max()
    keep = np.isin(lab, [i for i in range(1, n) if st[i, 4] > big * small])
    al = np.where(cv2.dilate(keep.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0, al, 0)
    al[al < .02] = 0
    return np.clip(fg, 0, 255), al


def opening(solid):
    """The drawn opening's straight sides: along the middle of each side, the median first solid pixel from the centre."""
    H, W = solid.shape
    cy, cx = H // 2, W // 2
    n, lab, st, cen = cv2.connectedComponentsWithStats((~solid).astype(np.uint8), 4)
    c = [i for i in range(1, n) if st[i, 0] > 0 and st[i, 1] > 0 and st[i, 0] + st[i, 2] < W and st[i, 1] + st[i, 3] < H]
    i = max(c, key=lambda i: st[i, 4])
    x, y, w, h = st[i][:4]
    hole = lab == i
    rows, cols = range(y + h // 6, y + 5 * h // 6), range(x + w // 6, x + 5 * w // 6)
    L = np.array([np.argmax(hole[r]) for r in rows]); R = np.array([W - np.argmax(hole[r][::-1]) for r in rows])
    T = np.array([np.argmax(hole[:, c]) for c in cols]); B = np.array([H - np.argmax(hole[:, c][::-1]) for c in cols])
    return np.median(L), np.percentile(T, 20), np.median(R), np.percentile(B, 80)   # (icicles and drips hang below the beam's own edge)


def base(k):
    j = json.load(open(os.path.join(A, f"frame_{k}.json")))
    al = np.asarray(Image.open(os.path.join(A, f"frame_{k}.webp")))[..., 3] > 127
    return j, al


def install(w, k, dbg):
    j, bal = base(k)
    BH, BW = bal.shape
    bo = opening(bal)
    a = np.asarray(Image.open(os.path.join(RAW, SRC[k][w] + ".png")).convert("RGB"))
    fg, al = key(a)
    o = opening(al > .5)
    sx, sy = (o[2] - o[0]) / (bo[2] - bo[0]), (o[3] - o[1]) / (bo[3] - bo[1])     # source px per base px
    s = (sx + sy) / 2
    ox, oy = (o[0] + o[2]) / 2 - (bo[0] + bo[2]) / 2 * s, (o[1] + o[3]) / 2 - (bo[1] + bo[3]) / 2 * s   # base (0,0) in the source
    ys, xs = np.nonzero(al > .3)
    x0, y0, x1, y1 = xs.min() - 2, ys.min() - 2, xs.max() + 3, ys.max() + 3
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(a.shape[1], x1), min(a.shape[0], y1)
    f = min(1.0, (SQ_W / (BW * s)) if k == "sq" else 1.0)          # scaled DOWN only
    Wo, Ho = round((x1 - x0) * f), round((y1 - y0) * f)
    pm = np.dstack([fg * al[..., None], al * 255]).astype(np.float32)[y0:y1, x0:x1]
    pm = cv2.resize(pm, (Wo, Ho), interpolation=cv2.INTER_AREA) if f < 1 else pm
    q = np.clip(pm[..., 3:] / 255, 0, 1)
    out = np.dstack([np.clip(pm[..., :3] / np.maximum(q, 1e-3), 0, 255), pm[..., 3]]).astype(np.uint8)
    box = [float(v) for v in ((x0 - ox) / s / BW, (y0 - oy) / s / BH, (x1 - ox) / s / BW, (y1 - oy) / s / BH)]
    os.makedirs(os.path.join(A, "world", w), exist_ok=True)
    p = os.path.join(A, "world", w, f"frame_{k}")
    Image.fromarray(out, "RGBA").save(p + ".webp", "WEBP", quality=QUALITY[k], method=6)
    # the sacks' feet: this world's own top edge under each sack
    solid = al > .5
    sacks = {}
    for lv in LEVELS:
        b = j["sacks"][lv]
        cx, cell = b["x"] * BW * s + ox, b["w"] * BW * s
        cols = range(int(cx - cell * .3), int(cx + cell * .3))
        top = np.median([np.argmax(solid[:, c]) for c in cols])
        sacks[lv] = {"x": b["x"], "y": round(float(((top + cell * HIDE) - oy) / s / BH), 5), "w": b["w"]}
    J = {"size": [Wo, Ho], "box": [round(v, 5) for v in box], "sacks": sacks}
    old = json.load(open(p + ".json")) if os.path.exists(p + ".json") else {}
    for q_ in ("lights", "off", "lit"):
        if q_ in old: J[q_] = old[q_]
    json.dump(J, open(p + ".json", "w"))
    print(f"{w:8} {k}: {Wo}x{Ho}, scale {s:.4f} (x {sx:.4f}, y {sy:.4f}: {abs(sx / sy - 1) * 100:.1f} % off square), box {J['box']}, {os.path.getsize(p + '.webp') // 1024} KB")
    if dbg:
        b = Image.open(os.path.join(A, f"frame_{k}.webp")).convert("RGBA")
        pad = int(BW * .12); C = Image.new("RGBA", (BW + 2 * pad, BH + 2 * pad), (90, 90, 110, 255)); C.alpha_composite(b, (pad, pad))
        im = Image.fromarray(out, "RGBA").resize((round((box[2] - box[0]) * BW), round((box[3] - box[1]) * BH)), Image.LANCZOS)
        im.putalpha(im.getchannel("A").point(lambda v: v * 6 // 10)); C.alpha_composite(im, (pad + round(box[0] * BW), pad + round(box[1] * BH)))
        C.convert("RGB").resize((C.width // 2, C.height // 2)).save(os.path.join(dbg, f"reg_{w}_{k}.jpg"))


if __name__ == "__main__":
    av = sys.argv[1:]
    g = lambda n, d=None: av[av.index(n) + 1] if n in av else d
    for k in ([g("--k")] if g("--k") else ["wide", "sq"]):
        for w in ([g("--only")] if g("--only") else WORLDS):
            if w in SRC[k]: install(w, k, g("--debug"))
