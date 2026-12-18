"""Santa's handful of coins (owner, 2026-12-17: "make a different hand art / animation when santa is tossing multiple
coins / you get the mystery box we want it a handfull of coins that he is tossing in the bag"): cut
art/slayride/raw/santa_handful.png (his forearm and fist gripping a handful of gold coins, with a fur cuff and red
sleeve at the bottom that the rig already has as its own layers) into a rig piece laid exactly over his raised forearm.

  .venv/Scripts/python.exe tools/slayride/chars/cut_handful.py

The drawing is fitted to the coin-flip hand (parts/fore_r_hold.png, cut_hands.py) by its gold watch band: the band's
middle onto the band's middle, its length onto its length, its slant onto its slant (the band's minimum-area box) - a
uniform scale and a turn, never a stretch - so the handful swaps with the forearm on any frame without a jump
(char_rig.py: the "handful" face of the clip toss_many). The forearm is cut where its own fur cuff begins (the cuff and
sleeve are left out: the rig's cuff_r shows there), feathered so it goes into the rig's fur.

Writes parts/fore_r_many.png (box in parts/parts.json, master px), prints the fit and the middle of the coins (the
"palm" point a handful leaves from: char_rig.py points), and qa/handful_check.png (the hold hand | the handful | both,
the watch outlines over each other).
"""
import json, math, os

import cv2
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PARTS = os.path.join(ROOT, "art", "slayride", "chars", "santa", "parts")
QA = os.path.join(ROOT, "art", "slayride", "chars", "santa", "qa")


def clean(im):
    a = np.asarray(im.getchannel("A")).astype(np.float32)
    im = im.copy()
    im.putalpha(Image.fromarray(np.clip((a - 60) * 255 / 160, 0, 255).astype(np.uint8)))
    return im


def gold_of(p):
    hsv = cv2.cvtColor(np.ascontiguousarray(p[..., :3]), cv2.COLOR_RGB2HSV).astype(np.int32)
    return (p[..., 3] > 200) & (hsv[..., 0] >= 16) & (hsv[..., 0] <= 34) & (hsv[..., 1] > 110) & (hsv[..., 2] > 150)


def band(p, rows):
    """The watch band in rows [rows] (fractions of the height): its gold and the cream dial, closed, the largest piece;
    its minimum-area box (middle, length, slant) and the dial's middle."""
    H, W = p.shape[:2]
    r, g, b = [p[..., i].astype(np.int32) for i in range(3)]
    mx, mn = np.maximum(np.maximum(r, g), b), np.minimum(np.minimum(r, g), b)
    cream = (p[..., 3] > 200) & (mn > 165) & (mx - mn < 70)
    roi = np.zeros((H, W), bool)
    roi[int(rows[0] * H):int(rows[1] * H)] = True
    k = max(3, W // 50)
    m = cv2.morphologyEx(((gold_of(p) | cream) & roi).astype(np.uint8), cv2.MORPH_CLOSE,
                         cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    comp = lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    ys, xs = np.nonzero(comp)
    (cx, cy), (w, h), ang = cv2.minAreaRect(np.stack([xs, ys], 1).astype(np.float32))
    if h > w:                                  # the long side is the band's length
        w, h, ang = h, w, ang + 90
    return dict(c=(float(cx), float(cy)), w=float(w), h=float(h), ang=float(ang), comp=comp)


def main():
    meta = json.load(open(os.path.join(PARTS, "parts.json")))
    hx, hy, hw, hh = meta["parts"]["fore_r_hold"]["box"]
    fx, fy, fw, fh = meta["parts"]["fore_r"]["box"]
    hold = np.asarray(Image.open(os.path.join(PARTS, "fore_r_hold.png")).convert("RGBA"))
    src = np.asarray(clean(Image.open(os.path.join(ROOT, "art", "slayride", "raw", "santa_handful.png")).convert("RGBA")))
    bh, bm = band(hold, (.4, .85)), band(src, (.42, .68))
    s = bh["w"] / bm["w"]
    turn = bh["ang"] - bm["ang"]
    # the source's band middle -> the hold's band middle in the master; scale s, turned by `turn` (image deg, y down)
    to = (hx + bh["c"][0], hy + bh["c"][1])
    th = math.radians(turn)
    c, si = math.cos(th) * s, math.sin(th) * s
    A = np.array([[c, -si, 0], [si, c, 0]], np.float64)
    A[:, 2] = np.array(to) - A[:, :2] @ np.array(bm["c"])
    # the forearm ends where its own fur cuff begins: the cuff is the big dark band under the watch (fur: dark, grey,
    # unsaturated); per column its top edge, smoothed; the forearm fades out over the last ~22 source px above it
    H, W = src.shape[:2]
    lu = src[..., :3].astype(np.float32).mean(-1)
    sat = src[..., :3].max(-1).astype(np.int32) - src[..., :3].min(-1)
    fur = (src[..., 3] > 128) & (lu < 95) & (sat < 60)
    fur[:int(bm["c"][1] + bm["h"])] = False
    fur = cv2.morphologyEx(fur.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))) > 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(fur.astype(np.uint8))
    cuff = lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    tops = np.full(W, np.nan)
    for x in range(W):
        col = np.nonzero(cuff[:, x])[0]
        if len(col):
            tops[x] = col.min()
    xs = np.nonzero(~np.isnan(tops))[0]
    tops = np.interp(np.arange(W), xs, tops[xs])
    tops = np.convolve(np.pad(tops, 25, mode="edge"), np.ones(51) / 51, "valid")
    yy = np.arange(H)[:, None].astype(np.float32)
    keep = np.clip((tops[None, :] + 6 - yy) / 22, 0, 1)
    pic = src.copy()
    pic[..., 3] = (pic[..., 3] * keep).astype(np.uint8)
    # into the master: one resample of the whole piece (area-averaged first: a 0.29x shrink)
    pre = cv2.resize(pic, None, fx=min(1.0, s * 1.6), fy=min(1.0, s * 1.6), interpolation=cv2.INTER_AREA)
    k0 = pre.shape[1] / W
    A2 = A.copy()
    A2[:, :2] /= k0
    Hm, Wm = meta["art"][1], meta["art"][0]
    prem = pre.astype(np.float32)
    prem[..., :3] *= prem[..., 3:4] / 255                      # premultiplied, so no dark fringe at the edge
    warped = cv2.warpAffine(prem, A2, (Wm, Hm), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    a = np.clip(warped[..., 3], 0, 255)
    rgb = np.where(a[..., None] > .5, warped[..., :3] * 255 / np.maximum(a[..., None], 1e-3), 0)
    full = np.dstack([np.clip(rgb, 0, 255), a]).astype(np.uint8)
    ys, xs = np.nonzero(full[..., 3] > 6)
    x0, y0, x1, y1 = xs.min() - 2, ys.min() - 2, xs.max() + 3, ys.max() + 3
    piece = full[y0:y1, x0:x1]
    Image.fromarray(piece).save(os.path.join(PARTS, "fore_r_many.png"))
    meta["parts"]["fore_r_many"] = {"box": [int(x0), int(y0), int(x1 - x0), int(y1 - y0)]}
    open(os.path.join(PARTS, "parts.json"), "w", newline="\n").write(json.dumps(meta, indent=1))
    # the coins' middle (the gold in the drawing's top 45%: coins and the top of the fist), in the master
    g = gold_of(src)
    g[int(.45 * H):] = False
    gy, gx = np.nonzero(g)
    coin = A @ np.array([gx.mean(), gy.mean(), 1.0])
    out = {"scale": round(s, 4), "turn_deg": round(turn, 2), "band_hold": [round(v, 1) for v in (to[0], to[1], bh["w"], bh["h"], bh["ang"])],
           "band_src": [round(v, 1) for v in (*bm["c"], bm["w"], bm["h"], bm["ang"])], "box": meta["parts"]["fore_r_many"]["box"],
           "coins": [round(float(coin[0]), 1), round(float(coin[1]), 1)],
           "forearm_end": [round(float(np.max(ys)), 1)], "hold_end": hy + hh}
    # QA: the hold hand, the handful, and the handful's watch band outline over the hold's
    crop = (700, 180, 1040, 680)
    base = np.zeros((Hm, Wm, 4), np.uint8); base[..., :3] = (60, 64, 80); base[..., 3] = 255
    def over(dst, im, x, y):
        h, w = im.shape[:2]
        a = im[..., 3:4].astype(np.float32) / 255
        dst[y:y + h, x:x + w, :3] = (im[..., :3] * a + dst[y:y + h, x:x + w, :3] * (1 - a)).astype(np.uint8)
    t1 = base.copy(); over(t1, hold, hx, hy)
    t2 = base.copy(); over(t2, piece, x0, y0)
    t3 = t1.copy()
    wy = hy + bh["c"][1]
    held = np.zeros((Hm, Wm, 4), np.uint8); held[hy:hy + hh, hx:hx + hw] = hold
    for im, colr in ((held, (255, 255, 0, 255)), (full, (0, 255, 0, 255))):
        sb = band(im, ((wy - 60) / Hm, (wy + 60) / Hm))
        cnt, _ = cv2.findContours(sb["comp"].astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(t3, cnt, -1, colr, 1)
        out.setdefault("band_check", []).append([round(v, 1) for v in (*sb["c"], sb["w"], sb["h"], sb["ang"])])
    cv2.circle(t3, (int(coin[0]), int(coin[1])), 4, (255, 0, 255, 255), -1)
    sheet = np.concatenate([t[crop[1]:crop[3], crop[0]:crop[2]] for t in (t1, t2, t3)], 1)
    os.makedirs(QA, exist_ok=True)
    Image.fromarray(sheet).convert("RGB").resize((sheet.shape[1] * 2, sheet.shape[0] * 2), Image.LANCZOS).save(
        os.path.join(QA, "handful_check.png"))
    print(json.dumps(out))


if __name__ == "__main__":
    main()
